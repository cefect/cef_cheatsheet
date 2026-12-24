"""Build the two self-contained graphics for the USFloods reference sheet."""
import argparse, base64, bisect, logging, math, subprocess, time, zipfile
from datetime import date
from html import escape
from pathlib import Path

import pyarrow.parquet as pq

# Mission partners, platforms and the 008 sensor palette.
MISSIONS = {
    "MODIS": ("NASA", "Terra|Aqua", "#F28E2B"),
    "VIIRS": ("NOAA|NASA", "Suomi|NPP", "#B07AA1"),
    "S2": ("EU / ESA", "Sentinel-2", "#59A14F"),
    "LS57": ("USGS|NASA", "Landsat|5 & 7", "#E15759"),
    "HLSL30": ("USGS|NASA", "Landsat|8 & 9", "#76B7B2"),
    "PS": ("Planet", "Planet|Scope", "#EDC948"),
    "S1": ("EU / ESA", "Sentinel-1", "#4C78A8"),
}
BAND_COLORS = ["#2568ad", "#267c52", "#be4044", "#a54486", "#6968aa", "#116b7d", "#93611c", "#854441"]

# Slide product names and documented nominal product pixel sizes.
PRODUCTS = {
    "MODIS": ("Daily SR|MOD09GA|MYD09GA|MOD09GQ|MYD09GQ", "250 m GQ|500 m GA"),
    "VIIRS": ("Daily SR|VNP09GA", "500 m (I)|1 km (M)"),
    "S2": ("Harm. SR|L2A", "10 / 20 /|60 m"),
    "LS57": ("Coll. 2|Level-2 SR|C2 L2 SR", "30 m"),
    "HLSL30": ("Harm. SR|HLSL30", "30 m"),
    "PS": ("4-band|Analytic SR|PSScene", "3 m"),
    "S1": ("Ground|Range|Detected|IW GRD", "10 m grid"),
}

# Nominal CONUS acquisition opportunities before quality filtering.
CONUS_REVISIT = {
    "MODIS": "Daily",
    "VIIRS": "Daily",
    "S2": "2–5 days",
    "LS57": "8–16 days",
    "HLSL30": "8–16 days",
    "PS": "Near daily",
    "S1": "6–12 days",
}

# Slide order, picture index, illustrative wave cadence and A_index query bounds.
STREAMS = [
    ("MODIS", "MODIS", 1, 1, "2000-02-24", None),
    ("VIIRS", "VIIRS", 2, 1, "2012-01-19", None),
    ("S2", "MSI", 4, 3, "2017-03-07", None),
    ("LS57", "TM|ETM+", 5, 8, "1982-01-01", "2024-01-19"),
    ("HLSL30", "OLI|OLI-2", 7, 8, "2013-04-11", None),
    ("PS", "Dove", 6, 1, "2014-07-01", None),
    ("S1", "C-SAR", 3, 12, "2015-01-01", None),
]


def main_build(deck, samples, logger=None):
    log = logger or logging.getLogger(__name__)
    start = time.perf_counter()
    log.info(f"Reading slide and calibration samples\n    {deck}\n    {samples}")
    curves = {}
    for row in pq.read_table(samples).to_pylist():
        key = tuple(row[k] for k in ("stream", "instrument", "source_band", "model_input_band"))
        curves.setdefault(key, []).append((row["wavelength_nm"], max(0, row["response"])))
    log.debug(f"Loaded {len(curves)} response curves")
    with zipfile.ZipFile(deck) as archive:
        for mono in (False, True):
            target = Path(__file__).with_name("streams-bw.svg" if mono else "streams.svg")
            log.debug(f"Writing\n    {target}")
            target.write_text(_sheet(archive, curves, mono), encoding="utf-8")
    log.info(f"Built two graphics in {time.perf_counter()-start:.1f} s\n    {target.parent}")


def _sheet(archive, curves, mono):
    ink, shade, rule, accent = ("#000", "#e6e6e6", "#aaa", "#222") if mono else (
        "#132e42", "#e8f1f5", "#a4bdca", "#006d78")
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
           'width="1152" height="1364" viewBox="0 0 576 682" font-family="DejaVu Sans, sans-serif">']

    def label(x, y, value, bold=False, left=False):
        anchor = "start" if left else "middle"
        weight = "bold" if bold else "normal"
        lines = value.split("|")
        for i, line in enumerate(lines):
            baseline = y + 4 + 14 * (i - (len(lines)-1)/2)
            svg.append(f'<text x="{x}" y="{baseline}" text-anchor="{anchor}" font-size="12.1" '
                       f'font-weight="{weight}" fill="{ink}">{escape(line)}</text>')

    def path(d, color, width=0.6, fill="none"):
        svg.append(f'<path d="{d}" stroke="{color}" stroke-width="{width}" fill="{fill}"/>')

    # Shared row and axis geometry keeps every plot under its sensor.
    for y, h in [(56, 36), (126, 34), (236, 35), (295, 24), (349, 20), (514, 22)]:
        svg.append(f'<rect y="{y}" width="576" height="{h}" fill="{shade}"/>')
    for y, title in [(74, "Sensor"), (109, "Platform"), (143, "Manager"),
                     (198, "Typical SR|Product⁴"), (253, "Resolution⁴"), (283, "CONUS|revisit³"),
                     (307, "Data start¹"), (331, "Data end¹"),
                     (359, "Spectral response²   /   Wavelength (nm)"),
                     (525, "Coverage³   /   Nominal revisit frequency, 2000–2025")]:
        label(3, y, title, True, True)
    for nm in [350, 500, 750, 1000, 1250, 1500, 1750, 2000, 2250, 2500]:
        y = 376 + (nm-350)*.06
        label(44, y - 3 if nm == 350 else y + 2 if nm == 500 else y, str(nm))
        path(f"M86 {y}H506", rule, .45)
    for year in range(2000, 2026, 5):
        y = 546 + (year-2000)*5
        label(44, y, str(year))
        path(f"M86 {y}H576", rule, .45)

    for i, (stream, name, pic, days, begin, end) in enumerate(STREAMS):
        x = 121 + 70*i
        path(f"M{x-35} 56V343 M{x-35} 376V505 M{x-35} 546V671", rule)
        # Preserve the original slide artwork and use a grayscale print copy.
        source = next(n for n in archive.namelist() if n.startswith(f"ppt/media/image{pic}."))
        image = archive.read(source)
        mime = "png" if source.endswith("png") else "jpeg"
        if mono:
            image = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", "-", "-vf",
                                    "format=gray", "-f", "image2pipe", "-vcodec", "png", "-"],
                                   input=image, stdout=subprocess.PIPE, check=True).stdout
            mime = "png"
        data = base64.b64encode(image).decode()
        svg.append(f'<image x="{x-31}" y="3" width="62" height="49" xlink:href="data:image/{mime};base64,{data}"/>')
        manager, platform, color = MISSIONS[stream]
        if not mono:
            path(f"M{x-34} 56h68", color, 3)
        label(x, 74, name, True)
        label(x, 109, platform)
        label(x, 143, manager)
        product, resolution = PRODUCTS[stream]
        label(x, 198, product)
        label(x, 253, resolution)
        label(x, 283, CONUS_REVISIT[stream])
        label(x, 307, begin[:7])
        label(x, 331, end[:7] if end else "Open")

        # Plot 003 bandpasses sideways, with one peak-normalized scale per band.
        if stream == "S1":
            label(x, 440, "C-band|radar||VV + VH")
        else:
            path(f"M{x-28} 376V505", rule)
            for (sensor, _, _, used), samples in sorted(curves.items(), key=lambda item: bool(item[0][-1])):
                if sensor != stream:
                    continue
                samples.sort()
                peak = max(r for _, r in samples)
                points = [(x-28+56*r/peak, 376+(nm-350)*.06) for nm, r in samples if 350 <= nm <= 2500]
                if not points:
                    continue
                # Match 003 using the response-weighted wavelength of each input.
                if used and not mono:
                    area = moment = 0
                    for (a, u), (b, v) in zip(samples, samples[1:]):
                        area += (b-a)*(u+v)
                        moment += (b-a)*(a*u+b*v)
                    accent = BAND_COLORS[bisect.bisect_left([515, 595, 690, 795, 1050, 1450, 1900], moment/area)]
                d = f"M{x-28} {points[0][1]:.2f}" + "".join(f"L{a:.2f} {b:.2f}" for a,b in points)
                path(d + f"L{x-28} {points[-1][1]:.2f}", accent if used else rule,
                     .48, accent if used else "none")

        # Halve the 008 cycle count for legibility on Letter while retaining cadence ratios.
        def offset(value):
            return (date.fromisoformat(value)-date(2000, 1, 1)).days / 365.25

        lo, hi = max(0, offset(begin)), offset(end) if end else 25
        wave = []
        for j in range(1001):
            t = lo + j*(hi-lo)/1000
            dx = 25*math.sin(2*math.pi*(t-5)*16/(20*days))
            wave.append(f"{x+dx:.2f} {546+5*t:.2f}")
        path("M" + "L".join(wave), accent if mono else color, 1.25)
    return "\n".join(svg + ["</svg>"])


def _parse_arguments():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("deck", type=Path)
    parser.add_argument("samples", type=Path)
    return parser.parse_args()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    main_build(**vars(_parse_arguments()))

