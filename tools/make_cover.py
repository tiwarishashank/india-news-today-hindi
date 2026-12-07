#!/usr/bin/env python3
"""Render cover-navy.jpg (3000x3000) for India News Today Hindi: same navy/white/gold style as the English cover.

Title size hierarchy mirrors the English cover (smaller INDIA / large NEWS / smaller TODAY):
इंडिया and टुडे are relatively smaller, न्यूज़ is much larger. Devanagari is not letter-spaced
(that would break the shirorekha). Layout uses real glyph ink boxes so matras and the nukta sit correctly.
"""
import math, random
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
OUT=Path(__file__).resolve().parent.parent/"cover-navy.jpg"
W=H=3000
NAVY=(0,20,53); WHITE=(255,255,255); GOLD=(222,176,76)
DEV="/usr/share/fonts/truetype/sand-box/google/Noto Sans Devanagari/NotoSansDevanagari-VariableFont_wdth,wght.ttf"
LAT="/usr/share/fonts/truetype/sand-box/google/Noto Sans/NotoSans-VariableFont_wdth,wght.ttf"
def font(path,size,weight):
    f=ImageFont.truetype(path,size,layout_engine=ImageFont.Layout.RAQM)
    vals=[]
    for a in f.get_variation_axes():
        n=a["name"]; n=n.decode() if isinstance(n,bytes) else n
        vals.append(weight if n=="Weight" else a["maximum"])
    f.set_variation_by_axes(vals); return f
img=Image.new("RGB",(W,H),NAVY); d=ImageDraw.Draw(img)
def centered(text,y,f,fill,tracking=0):
    if tracking:
        widths=[d.textlength(c,font=f) for c in text]; total=sum(widths)+tracking*(len(text)-1)
        x=(W-total)/2
        for c,w in zip(text,widths): d.text((x,y),c,font=f,fill=fill); x+=w+tracking
        return total
    w=d.textlength(text,font=f); d.text(((W-w)/2,y),text,font=f,fill=fill); return w
# top label (kept; English cover has no equivalent, so this sits in the upper margin)
f_lab=font(LAT,150,700)
tw=centered("HINDI  EDITION",340,f_lab,GOLD,tracking=36)
lx=(W-tw)/2
d.line([(lx-420,430),(lx-120,430)],fill=GOLD,width=8); d.line([(lx+tw+120,430),(lx+tw+420,430)],fill=GOLD,width=8)
# Devanagari title: size hierarchy matches English INDIA / NEWS / TODAY (~1.8x mid-word height)
# Sizes chosen so ink-box height ratios are close to the English cover (248 / 431 / 230).
lines=("इंडिया","न्यूज़","टुडे")
sizes=(290, 620, 270)
fonts=[font(DEV,sz,800) for sz in sizes]
boxes=[d.textbbox((0,0),l,font=f,anchor="la") for l,f in zip(lines,fonts)]
GAP=48  # English gaps between title words are ~40px; a touch more for Devanagari descenders
title_h=sum(b[3]-b[1] for b in boxes)+GAP*(len(lines)-1)
# Place the title stack so it occupies a similar mid-canvas band as the English cover (ink ~800-1784).
# Leave room under HINDI EDITION and above the waveform / WITH NISHA.
TOP=780
y=TOP
for l,f,b in zip(lines,fonts,boxes):
    w=b[2]-b[0]; d.text(((W-w)/2-b[0],y-b[1]),l,font=f,fill=WHITE)
    y+=(b[3]-b[1])+GAP
title_bottom=y-GAP
# waveform, immediately under टुडे like the English cover
random.seed(7)
wave_h=200
cy=int(title_bottom+40+wave_h/2)
n=118; span=2300; x0=(W-span)/2
for i in range(n):
    t=i/(n-1); env=math.sin(math.pi*t)**1.3
    h=(18+random.random()*150*env+ (60*env if i%7==0 else 0))
    x=x0+t*span
    d.line([(x,cy-h),(x,cy+h)],fill=GOLD,width=11)
d.line([(220,cy),(x0-40,cy)],fill=GOLD,width=6); d.line([(x0+span+40,cy),(W-220,cy)],fill=GOLD,width=6)
# with Nisha, close under the waveform like English "DAILY BULLETIN"
f_sub=font(LAT,120,700)
sub_y=cy+wave_h/2+70
tw=centered("WITH NISHA",sub_y,f_sub,GOLD,tracking=34)
lx=(W-tw)/2
line_y=sub_y+70
d.line([(560,line_y),(lx-90,line_y)],fill=GOLD,width=6); d.line([(lx+tw+90,line_y),(W-560,line_y)],fill=GOLD,width=6)
img.save(OUT,"JPEG",quality=92,subsampling=0,optimize=True)
print("wrote",OUT,img.size)
print("title ink start", TOP, "title_bottom", title_bottom, "waveform cy", cy, "nisha y", sub_y)
for l,b in zip(lines,boxes):
    print(l, "h", b[3]-b[1], "w", b[2]-b[0])
