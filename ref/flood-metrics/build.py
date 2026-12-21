from html import escape
from pathlib import Path

# Row-major pixel indices, starting at zero.
truth = {2,5,6,8,9,12}
maps = [truth, {5,6,8,9}, truth | {1,10,13}, {0,3,5,7,9,14}]
centers = [120,304,488,672]

def rect(x,y,w,h,color,stroke="none"):
    svg.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" '
               f'fill="{color}" stroke="{stroke}" stroke-width="0.8"/>')


def label(x,y,s,size,font="r",color=None,left=False):
    anchor = "start" if left else "middle"
    weight = "bold" if font == "b" else "normal"
    svg.append(f'<text x="{x}" y="{y}" font-size="{size}" fill="{color or ink}" '
               f'text-anchor="{anchor}" font-weight="{weight}">{escape(s)}</text>')


def tile(x,y,d,k):
    rect(x,y,d,d,[white,blue,miss,extra][k],stroke=edge)
    if k in [2,3]:
        # Minus and plus distinguish errors even on monochrome printers.
        rect(x+d*.23,y+d*.45,d*.54,d*.1,ink)
        if k==3:
            rect(x+d*.45,y+d*.23,d*.1,d*.54,ink)

def grid(cx,y,pred,difference=False):
    for i in range(16):
        k = int(i in pred)
        if difference and (i in truth)!=(i in pred):
            k = 3 if i in pred else 2
        tile(cx-48+24*(i%4),y+24*(i//4),24,k)

def mask_pixel(x,y,in_num,in_den):
    tile(x,y,11,int(in_num))
    if in_den and not in_num:
        # Draw the three diagonals inside the cell border.
        for a,b in [(1,6),(1,12),(5,12)]:
            svg.append(f'<line x1="{x+a}" y1="{y+b}" x2="{x+b}" y2="{y+a}" '
                       f'stroke="{ink}" stroke-width="1.1"/>')


for mono in [False,True]:
    ink,blue,sub,edge,pale,miss,extra = (
        ["#151515","#343434","#454545","#888888","#EEEEEE","#DDDDDD","#FFFFFF"] if mono else
        ["#102B40","#145782","#405968","#859CAD","#EAF3F8","#F5BA68","#A3DFD2"])
    white="#FFFFFF"
    filename = "flood-bw.svg" if mono else "flood.svg"
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" width="756" height="576" '
           'viewBox="18 18 756 576" font-family="DejaVu Sans" xml:space="preserve">',
           '<title>Flood segmentation | CSI, precision and recall</title>']
    label(28,43,"Flood segmentation",28,"b",left=True)
    label(29,67,"From conservative to aggressive, precision falls and recall rises. CSI stays at 67%.",12,left=True)
    label(699,40,"4 × 4  /  16 PIXELS",12,"b",blue)
    tile(631,56,11,1)
    label(648,66,"Flooded",12,left=True)
    tile(710,56,11,0)
    label(727,66,"Dry",12,left=True)
    rect(28,81,736,1.5,ink)
    for j,(cx,pred,name) in enumerate(zip(centers,maps,["Ground truth","Conservative","Aggressive","Random noise"])):
        label(cx,105,name,15,"b")
        grid(cx,117,pred)
        label(cx,231,f"{len(pred)} flooded pixels" if not j else f"{len(pred)} predicted flooded",12,"r",sub)
        if j:
            grid(cx,254,pred,True)
            tp,fn,fp = len(pred & truth),len(truth-pred),len(pred-truth)
            label(cx,368,f"TP {tp}  ·  FN {fn}  ·  FP {fp}",12,"b")
    rect(28,242,736,.65,edge)
    label(38,264,"Difference maps",14,"b",left=True)
    for j,(k,s) in enumerate([(1,"Hit (TP)"),(2,"Missed flood (FN)"),(3,"False alarm (FP)"),(0,"Correctly dry (TN)")]):
        tile(39,276+23*j,16,k)
        label(63,288+23*j,s,12,left=True)
    # Show how to read the smaller masks before the first score.
    rect(28,377,736,.65,edge)
    label(38,395,"Pixels in each score",12,"b",left=True)
    mask_pixel(213,385,True,True)
    label(231,395,"Numerator and denominator",12,left=True)
    mask_pixel(422,385,False,True)
    label(440,395,"Denominator only",12,left=True)
    mask_pixel(610,385,False,False)
    label(628,395,"Excluded",12,left=True)

    # Calculate each ratio from the same sets used to draw its mask.
    for row,(name,formula,meaning) in enumerate([
        ("CSI (IoU)","TP / (TP + FP + FN)","Overlap ÷ union"),
        ("Precision","TP / (TP + FP)","How much mapped flood is real?"),
        ("Recall","TP / (TP + FN)","How much real flood did I map?")]):
        y=404+57*row
        if row==0:
            rect(28,y,736,57,pale)
        rect(28,y,736,.65,edge)
        label(38,y+18,name,13,"b",left=True)
        if row == 0:
            label(38,y+34,formula,12,"b",blue,True)
        else:
            label(115,y+18,formula,12,"b",blue,True)
            cue = "P for Predicted pixels" if row == 1 else "R for Real flooded pixels"
            label(38,y+34,cue,12,"b",blue,True)
        label(38,y+48,meaning,12,"r",sub,True)
        for cx,pred in zip(centers[1:],maps[1:]):
            hits = pred & truth
            included = [pred | truth,pred,truth][row]
            assert hits <= included
            for i in range(16):
                mask_pixel(cx-58+11*(i%4),y+6.5+11*(i//4),i in hits,i in included)
            n,den = len(hits),len(included)
            label(cx+26,y+29,f"{n/den:.0%}",21,"b",blue)
            label(cx+26,y+46,f"{n} / {den}",12,"r",sub)
    rect(28,575,736,1.4,ink)
    label(396,590,"CSI = critical success index     •     IoU = intersection over union",12,"r",sub)
    svg.append("</svg>")
    Path(__file__).with_name(filename).write_text("\n".join(svg) + "\n", encoding="utf-8")
