"""Self-contained, original cut-paper scenery. The demo never needs network access."""
import math
import random
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageColor

from album import collect, dump, plan
from painting import choose_font

W,H=1920,1080


def wash(stops):
    a=np.arange(H)
    rgb=np.array([ImageColor.getrgb(c) for _,c in stops])
    y=[row for row,c in stops]
    row=np.stack([np.interp(a,y,c) for c in rgb.T],1)
    return Image.fromarray(np.repeat(row[:,None,:].astype("uint8"),W,axis=1))


def grain(a,seed):
    rng=np.random.default_rng(seed)
    p=np.asarray(a).astype("f")
    noise=rng.normal(0,3.6,(H,W,1)).astype("f")
    paper=rng.normal(128,11,(180,320)).astype("uint8")
    noise+=(np.asarray(Image.fromarray(paper).resize((W,H)),dtype="f")-128)[:,:,None]*.32
    p[:,:,:3]+=noise
    return Image.fromarray(np.clip(p,0,255).astype("uint8"))


def glow(img,x,y,r,col,opacity):
    halo=Image.new("RGBA",img.size)
    pen=ImageDraw.Draw(halo)
    pen.ellipse((x-r,y-r,x+r,y+r),fill=(*ImageColor.getrgb(col),opacity))
    img.paste(halo.filter(ImageFilter.GaussianBlur(r*.66)),mask=halo.getchannel("A").filter(ImageFilter.GaussianBlur(r*.66)))


def pinetree(d,x,y,height,color,rng):
    d.line((x,y,x,y-height),color,max(1,int(height*.024)))
    for i in range(12):
        v=.1+i*.073
        top=y-height+v*height
        wid=height*(v*.22+.03)*rng.uniform(.72,1.03)
        d.polygon([(x,top-height*.12),(x+wid,top+height*.135),(x,top+.075*height),
                   (x-wid*.92,top+.131*height)],fill=color)


def ridge(d,y,amp,col,rng,pines=False):
    pts=[]
    phase=rng.random()*9
    for x in range(-4,W+6,5):
        wave=math.cos(x*.005+phase)+.42*math.sin(x*.009+phase)+.13*math.cos(x*.027)
        top=y+amp*wave+rng.uniform(-2,2)
        pts.append((x,top))
        if pines and rng.random()<.34:
            pinetree(d,x,top+11,10+rng.random()*43,col,rng)
    d.polygon(pts+[(W+5,H),(-5,H)],fill=col)


def clouds(d,rng,col):
    for i in range(15):
        x=rng.randint(0,W)
        y=rng.randint(85,454)
        length=rng.randint(102,472)
        shape=[(x,y),(x+.16*length,y-9),(x+.32*length,y-7),(x+.5*length,y-24),
               (x+.53*length,y-23),(x+.61*length,y-14),(x+.84*length,y-10),(x+length,y)]
        d.polygon(shape,fill=col)


def ledge(d,x,y,rng,col):
    for _ in range(6):
        px=x+rng.randint(-240,170)
        py=y+rng.randint(-148,71)
        pinetree(d,px,py+226,rng.randint(260,576),col,rng)


def river(folder):
    rng=random.Random(291)
    sky=wash([(0,"#345578"),(207,"#ba7f85"),(448,"#ffac69"),(640,"#ffda91"),(H,"#ed7248")])
    d=ImageDraw.Draw(sky,"RGBA")
    clouds(d,rng,(255,208,153,70))
    glow(sky,1268,398,165,"#ffb349",127)
    d.ellipse((1170,300,1366,496),fill="#fff3b9")
    ridge(d,538,91,"#a36669",rng)
    ridge(d,604,58,"#4d4e69",rng,True)
    sky.paste(wash([(0,"#fec376"),(150,"#cd7970"),(315,"#5b5770"),(442,"#243d54")]),(0,638))
    d=ImageDraw.Draw(sky,"RGBA")
    for j in range(1350):
        y=rng.randint(639,H); x=rng.randint(0,W)
        d.line((x,y,x+rng.randint(14,175),y),fill=rng.choice([(255,218,172,37),(59,50,84,47)]),width=rng.randint(1,4))
    for j in range(160):
        y=rng.randint(639,H)
        x=rng.gauss(1253,(y-640)*.20+29)
        d.line((x,y,x+rng.randint(39,102),y),fill=(255,228,131,rng.randint(60,175)),width=rng.randint(1,6))
    for x,y,b in [(413,231,40),(529,195,51),(612,282,26),(327,313,21)]:
        for side in [-1,1]:
            d.line([(x,y),(x+side*b*.6,y-b*.29),(x+side*b,y-b*.24)],fill="#3c4058",width=4)
    grain(sky,1).save(folder/"1.png")


def bough(dest):
    rng=random.Random(721)
    layer=Image.new("RGBA",(W,H))
    d=ImageDraw.Draw(layer)
    d.polygon([(0,703),(264,796),(477,946),(722,H),(0,H)],fill="#122b3d")
    for i in range(57):
        x=rng.randint(0,602)
        pinetree(d,x,761+x*.55,rng.randint(125,648)*max(.32,1-x/760),"#122b3d",rng)
    d.polygon([(1393,H),(1730,967),(1920,840),(1920,H)],fill="#142c40")
    ledge(d,1880,935,rng,"#142c40")
    grain(layer,4).save(dest)


def town(folder):
    rng=random.Random(692)
    img=wash([(0,"#122940"),(321,"#315075"),(631,"#af6e7d"),(805,"#ffac6a"),(H,"#ffa95d")])
    d=ImageDraw.Draw(img,"RGBA")
    for _ in range(130):
        x=rng.randrange(W);y=rng.randint(0,455)
        d.ellipse((x,y,x+3,y+3),fill=(255,222,188,rng.randint(46,190)))
    clouds(d,rng,(234,162,131,40))
    for j,col in enumerate(["#45465d","#26364b","#122237"]):
        x=-12
        while x<W:
            w=rng.randint(90,216);y=rng.randrange(586+j*120,746+j*108)
            d.rectangle((x,y,x+w,H),fill=col)
            d.polygon([(x-9,y),(x+.45*w,y-rng.randint(29,102)),(x+w+9,y)],fill=col)
            d.rectangle((x+20,y-57,x+40,y),fill=col)
            for a in range(x+13,x+w-17,39):
                for b in range(y+21,H,58):
                    d.rectangle((a,b,a+18,b+27),fill=rng.choice(["#fda759","#ffcf7a",col,col,"#37445d"]))
            x+=w
    for k in [0,38,96]:
        d.line([(x,47+k+121*math.sin((x+170)*.002)) for x in range(-7,W+10,7)],fill="#1a273a",width=4)
    d.line((1540,H,1540,353),fill="#122337",width=32)
    d.arc((1250,194,1556,519),180,293,fill="#122337",width=19)
    d.line((1260,342,1260,366),fill="#142436",width=19)
    glow(img,1267,400,126,"#ffae52",197)
    d.ellipse((1194,323,1342,483),fill="#ffe694")
    d.polygon([(1160,362),(1238,312),(1297,312),(1377,362)],fill="#17283d")
    d.polygon([(1245,483),(1293,483),(1302,468),(1235,468)],fill="#2a2431")
    d.line((1192,365,1344,365),fill="#ffbe58",width=8)
    grain(img,5).save(folder/"2.png")


def tea(folder):
    rng=random.Random(55)
    img=wash([(0,"#13263d"),(580,"#3b5372"),(H,"#b6686f")])
    d=ImageDraw.Draw(img,"RGBA")
    for i in range(162):
        x=rng.randrange(W);y=rng.randrange(823)
        r=rng.randint(4,28)
        d.ellipse((x-r,y-r,x+r,y+r),fill=(255,rng.randrange(115,209),80,rng.randrange(19,151)))
    img=img.filter(ImageFilter.GaussianBlur(14))
    d=ImageDraw.Draw(img)
    for x in (100,469,1447,1790):
        d.rectangle((x,0,x+35,749),fill="#131f30")
    d.rectangle((0,685,W,763),fill="#1a2536")
    d.rectangle((0,763,W,H),fill="#a05135")
    for j in range(47):
        y=rng.randrange(765,H)
        x=rng.randrange(-100,W)
        d.line((x,y,x+rng.randrange(92,613),y-1),fill=rng.choice(["#8b422d","#b2613e"]),width=3)
    glow(img,748,654,462,"#f7873e",107)
    d.ellipse((483,803,1631,967),fill="#63352e")
    d.ellipse((536,776,1392,937),fill="#ebac6a")
    d.ellipse((551,780,1370,915),fill="#ffdc99")
    d.ellipse((1060,526,1364,784),fill="#ffcd83")
    d.ellipse((1101,574,1317,732),fill="#564854")
    d.rounded_rectangle((650,513,1210,865),radius=153,fill="#ef9553")
    d.rounded_rectangle((650,514,1118,855),radius=155,fill="#ffd685")
    d.rectangle((651,513,1209,662),fill="#ffd685")
    d.ellipse((649,437,1210,604),fill="#ffe6aa")
    d.ellipse((672,459,1187,584),fill="#a64825")
    d.ellipse((686,488,1173,578),fill="#522e2a")
    d.arc((751,506,1133,565),2,132,fill="#faa551",width=6)
    d.arc((653,543,1202,729),10,169,fill="#ab4e31",width=14)
    for x in range(743,1155,47):
        y=712-38*((x-929)/211)**2
        d.ellipse((x-7,y+29,x+7,y+43),fill="#ab4e31")
    grain(img,6).save(folder/"3.png")


def demo(root,lang,font):
    if lang=="auto":
        try:
            choose_font("山海",font)
            lang="zh"
        except ValueError:
            lang="en"
    with tempfile.TemporaryDirectory() as tmp:
        src=Path(tmp)
        river(src);town(src);tea(src)
        collect(src,root)
        for i in range(1,4):
            (root/"art"/f"P{i:03}.png").write_bytes((src/f"{i}.png").read_bytes())
    bough(root/"art"/"pines.png")
    doc=Path(__file__).resolve().parent.parent/"references"/"brief.json"
    import json
    brief=json.loads(doc.read_text(encoding="utf-8"))
    if lang=="en":
        brief.update(title="Where does daylight go?",ending="I saved a little for you.")
        for item,text in zip(brief["shots"],["Across the water.","Into the streetlights.","And into my cup."]):
            item["caption"]=text
    dump(root/"brief.json",brief)
    plan(root,16,root/"brief.json","16:9","art",30)
