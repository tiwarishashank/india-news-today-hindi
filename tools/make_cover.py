#!/usr/bin/env python3
"""Render cover-hindi-v2.jpg (3000x3000) for India News Today Hindi, mirroring the English India News Today cover.

Layout (identical positions to the English cover /workspace/india-news-now/cover-hindi-v2.jpg):
  - nothing above the title
  - three-line title, centred: इंडिया (smaller) / न्यूज़ (large) / टुडे (smaller), ink band y 800..1784
  - the English gold waveform, y 1809..2056
  - "HINDI EDITION" in gold between the two gold side lines, cap band y 2120..2200 (where English says DAILY BULLETIN)

tools/cover-base.png is the English cover with its white title and the "DAILY BULLETIN" letters removed,
so the navy background, waveform and the two bottom side lines are pixel-identical to the English cover.
The Devanagari title keeps the relative sizes of the previous Hindi cover (font sizes 290 / 620 / 270,
Noto Sans Devanagari ExtraBold), scaled uniformly (x0.768) so the stack fits the English title band.
"HINDI EDITION" is Archivo SemiBold (wght 600) with 18 px letter spacing, matching the English label.
"""
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE=Path(__file__).resolve().parent
OUT=HERE.parent/"cover-hindi-v2.jpg"
BASE=HERE/"cover-base.png"
W=H=3000
S=4  # supersampling for crisp text
WHITE=(255,255,255); GOLD=(222,178,80)
DEV="/usr/share/fonts/truetype/sand-box/google/Noto Sans Devanagari/NotoSansDevanagari-VariableFont_wdth,wght.ttf"
ARCH="/usr/share/fonts/truetype/sand-box/google/Archivo/Archivo-VariableFont_wdth,wght.ttf"

def vfont(path,size,weight):
    f=ImageFont.truetype(path,int(round(size)),layout_engine=ImageFont.Layout.RAQM)
    vals=[]
    for a in f.get_variation_axes():
        n=a["name"]; n=n.decode() if isinstance(n,bytes) else n
        vals.append(weight if n=="Weight" else a["maximum"])
    f.set_variation_by_axes(vals); return f

def ink_box(text,f,tracking=0):
    """Ink box of text relative to the 'ls' (left baseline) anchor, in the font's own pixels.
    Whole string is shaped at once (needed for Devanagari conjuncts, matras and the nukta)."""
    tmp=Image.new("L",(16000,4000),0); dd=ImageDraw.Draw(tmp)
    dd.text((2000,2500),text,font=f,fill=255,anchor="ls")
    a=np.array(tmp)>127; ys,xs=np.where(a)
    extra=tracking*(len(text)-1)
    return xs.min()-2000, ys.min()-2500, xs.max()-2000+extra, ys.max()-2500

def draw_ink(d,text,f,cx,ink_top,fill,tracking=0):
    """Draw text horizontally centred on cx with its ink top at ink_top (big-canvas px)."""
    x0,y0,x1,y1=ink_box(text,f,tracking)
    ax=cx-(x0+x1+1)/2; ay=ink_top-y0
    if not tracking:
        d.text((ax,ay),text,font=f,fill=fill,anchor="ls"); return
    # Latin only: per-character placement for letter spacing (anchor 'ls' ignores kerning)
    x=ax-x0
    for c in text:
        d.text((x,ay),c,font=f,fill=fill,anchor="ls"); x+=d.textlength(c,font=f)+tracking

base=Image.open(BASE).convert("RGB")
big=base.resize((W*S,H*S),Image.NEAREST)
d=ImageDraw.Draw(big)

# Devanagari title
lines=("इंडिया","न्यूज़","टुडे")
rel=(290,620,270)          # relative sizes from the previous Hindi cover
SCALE=0.7678               # uniform scale so the stack fills the English title band
GAP=38                     # gap between title lines (English gaps are 40 and 36)
y=800
for l,r in zip(lines,rel):
    f=vfont(DEV,r*SCALE*S,800)
    b=ink_box(l,f)
    draw_ink(d,l,f,1500*S,y*S,WHITE)
    y+=(b[3]-b[1]+1)/S+GAP

# HINDI EDITION label
LABEL="HINDI EDITION"; TR=18; CAP_TOP=2120; CAP_H=81
probe=vfont(ARCH,400*S,600); pb=ink_box("HINDI",probe)
size=400*S*CAP_H/(pb[3]-pb[1]+1)
fl=vfont(ARCH,size*S,600)   # size is in final px; big canvas is S times larger
draw_ink(d,LABEL,fl,1500*S,CAP_TOP*S,GOLD,tracking=TR*S)

img=big.resize((W,H),Image.LANCZOS)
img.save(OUT,"JPEG",quality=90,subsampling=0,optimize=True)
print("wrote",OUT,img.size,OUT.stat().st_size,"bytes")
