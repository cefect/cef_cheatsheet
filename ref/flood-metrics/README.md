# 1. Flood segmentation graphic
Source and generated SVGs for the [Quarto reference sheet](../flood-metrics.qmd).

- `build.py` generates both SVGs using Python 3 and its standard library.
- `flood.svg` supplies the color graphic for HTML.
- `flood-bw.svg` supplies the grayscale graphic for Typst.

From the project root, regenerate the graphics and render the sheet in the existing Quarto environment.

```bash
python3 ref/flood-metrics/build.py
quarto render ref/flood-metrics.qmd
```
