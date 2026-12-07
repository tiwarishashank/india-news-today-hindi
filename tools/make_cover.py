#!/usr/bin/env python3
"""Render cover-navy.jpg (3000x3000) for India News Today Hindi: same navy/white/gold style as the English cover."""
import math, random, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
OUT=Path(__file__).resolve().parent.parent/"cover-navy.jpg"
W=H=3000
NAVY=(0,20,53); WHITE=(255,255,255); GOLD=(222,176,76)
DEV="/usr/share/fonts/truetype/sand-box/google/Noto Sans Devanagari/NotoSansDevanagari-VariableFont_wdth,wght.ttf"
LAT="/usr/share/fonts/truetype/sand-box/google/Noto Sans/NotoSans-VariableFont_wdth,wght.ttf"
def font(path,size,weight):
    f=ImageFont.truetype(path,size,layout_engine=ImageFont.Layout.RAQM)
    axes=[a["name"] for a in f.get_variation_axes()]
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
# top label
f_lab=font(LAT,150,700)
tw=centered("HINDI  EDITION",360,f_lab,GOLD,tracking=36)
lx=(W-tw)/2
d.line([(lx-420,450),(lx-120,450)],fill=GOLD,width=8); d.line([(lx+tw+120,450),(lx+tw+420,450)],fill=GOLD,width=8)
# Devanagari title, three lines, positioned by real glyph bounds
f_big=font(DEV,470,800)
lines=("इंडिया","न्यूज़","टुडे"); GAP=70; TOP=640; BOTTOM=2230
boxes=[d.textbbox((0,0),l,font=f_big,anchor="la") for l in lines]
total=sum(b[3]-b[1] for b in boxes)+GAP*(len(lines)-1)
y=TOP+(BOTTOM-TOP-total)/2
for l,b in zip(lines,boxes):
    w=b[2]-b[0]; d.text(((W-w)/2-b[0],y-b[1]),l,font=f_big,fill=WHITE); y+=(b[3]-b[1])+GAP
# waveform
random.seed(7); cy=2470; n=118; span=2300; x0=(W-span)/2
for i in range(n):
    t=i/(n-1); env=math.sin(math.pi*t)**1.3
    h=(18+random.random()*150*env+ (60*env if i%7==0 else 0))
    x=x0+t*span
    d.line([(x,cy-h),(x,cy+h)],fill=GOLD,width=11)
d.line([(220,cy),(x0-40,cy)],fill=GOLD,width=6); d.line([(x0+span+40,cy),(W-220,cy)],fill=GOLD,width=6)
# with Nisha
f_sub=font(LAT,120,700)
tw=centered("WITH NISHA",2700,f_sub,GOLD,tracking=34)
lx=(W-tw)/2
d.line([(560,2770),(lx-90,2770)],fill=GOLD,width=6); d.line([(lx+tw+90,2770),(W-560,2770)],fill=GOLD,width=6)
img.save(OUT,"JPEG",quality=92,subsampling=0,optimize=True)
print("wrote",OUT,img.size)
