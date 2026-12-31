"""Still-plate compositor. Subpixel movement in the scene, fixed typography in screen space."""
import math
import os
from pathlib import Path

import cv2 as cv
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageOps

from album import require, asset

cv.setNumThreads(1)
RNG = np.random.default_rng(3207).random((120,5))


def ease(x):
    x=max(0.,min(1.,x))
    return x*x*(3-2*x)


def choose_font(text, user=None):
    if not text:
        return None
    cjk=any(0x3000<=ord(c)<=0x9fff or 0xf900<=ord(c)<=0xfaff for c in text)
    east=["/System/Library/Fonts/Supplemental/Songti.ttc","/System/Library/Fonts/STHeiti Light.ttc",
          "C:/Windows/Fonts/simkai.ttf","C:/Windows/Fonts/msyh.ttc",
          "/usr/share/fonts/opentype/noto/NotoSerifCJK-Regular.ttc",
          "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
          "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc"]
    latin=["/System/Library/Fonts/Supplemental/Georgia.ttf","C:/Windows/Fonts/georgia.ttf",
           "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf","/usr/share/fonts/truetype/liberation2/LiberationSerif-Regular.ttf"]
    user=user or os.getenv("FILM_FONT")
    for path in ([user] if user else (east if cjk else latin+east)):
        if not Path(path).is_file():
            continue
        f=ImageFont.truetype(str(path),32)
        if cjk and bytes(f.getmask("中"))==bytes(f.getmask("文")):
            continue
        return str(path)
    if not user and not cjk and text.isascii():
        return ""
    raise ValueError("Font unavailable. Pass --font /path/to/font.ttf (for Chinese, try Noto Sans CJK).")


def lines_for(s,font,width):
    # Keep a hanging stop on its own line from splitting off the previous word.
    lines=[]
    for line in s.splitlines():
        row=""
        for c in line:
            if row and font.getlength(row+c)>width and c not in "，。？！、」,.!?":
                gap=row.rfind(" ")
                if gap>len(row)//2 and c.isascii():
                    lines.append(row[:gap])
                    row=row[gap+1:]
                else:
                    lines.append(row.rstrip())
                    row=""
            row+=c
        lines.append(row.rstrip())
    return lines


def caption(text,sz,font_path,title=False):
    w,h=sz
    pts=min(w*(.067 if title else .052),h*(.075 if title else .053))
    # Layout the entire text once; typed lines reveal glyphs without re-centering.
    while True:
        f=ImageFont.truetype(font_path,round(pts*2)) if font_path else ImageFont.load_default(size=round(pts*2))
        rows=lines_for(text,f,1.64*w)
        if len(rows)<=(4 if title else 2):
            break
        pts*=.9
        require(pts>=min(w,h)*.033,"Shorten the caption or split it across two shots: "+text[:18])
    lh=round(pts*1.46)
    canvas=Image.new("RGBA",(2*w,(len(rows)+1)*lh*2))
    pen=ImageDraw.Draw(canvas)
    ends=[]
    for i,row in enumerate(rows):
        x=round(w-f.getlength(row)/2)
        y=round((i+1)*2*lh)
        pen.text((x,y),row,fill="#fff6df",anchor="lm",font=f,stroke_width=0 if title else max(1,round(pts*.045)),stroke_fill="#142036ad")
        for j in range(1,len(row)+1):
            ends.append((i,min(w,round((x+f.getlength(row[:j]))/2))))
    layer=canvas.resize((w,canvas.height//2),Image.Resampling.LANCZOS)
    rgb=np.asarray(layer)
    return rgb[:,:,:3].copy(),rgb[:,:,3].astype(np.float32)/255,ends,lh


def add_text(frame,ink,opacity,title=False,count=None):
    if opacity<=0 or ink is None:
        return
    h,w=frame.shape[:2]
    fg,alpha,ends,lh=ink
    if count is not None and count<len(ends):
        if count<=0:return
        row,x=ends[count-1]
        alpha=alpha.copy()
        split=round((row+1.5)*lh)
        alpha[split:]=0
        alpha[max(0,split-lh):split,x:]=0
    y=round((.51 if title else .84)*h-alpha.shape[0]*.5)
    part=frame[y:y+len(alpha)]
    m=alpha*opacity
    cv.blendLinear(fg,part,m,1-m,dst=part)


def glow(frame,x,y,r,col,aspect=1.):
    h,w=frame.shape[:2]
    x0=max(0,int(x-r)); x1=min(w,int(x+r)+1)
    y0=max(0,int(y-r*aspect)); y1=min(h,int(y+r*aspect)+1)
    if x0>=x1 or y0>=y1:return
    u=(np.arange(x0,x1,dtype="f")-x)/r
    v=(np.arange(y0,y1,dtype="f")-y)/(r*aspect)
    m=np.exp(-5*u*u)[None,:]*np.exp(-5*v*v)[:,None]
    a=frame[y0:y1,x0:x1]
    cv.add(a,(m[:,:,None]*np.array(col,"f")).clip(0,255).astype("uint8"),dst=a)


def card(sz):
    w,h=sz
    y,x=np.mgrid[:h,:w].astype("f")
    tone=np.exp(-((x/w-.61)**2+(y/h-.25)**2)*3)
    noise=np.random.default_rng(589).normal(0,1.7,tone.shape).astype("f")
    return np.stack([9+tone*11+noise,22+tone*21+noise,38+tone*29+noise],2).clip(0,255).astype("uint8")


def print_ink(img):
    # A deterministic local relief-print treatment. It retains subject details.
    smooth=cv.bilateralFilter(img,7,46,5)
    value=cv.cvtColor(smooth,cv.COLOR_RGB2GRAY)
    edges=cv.adaptiveThreshold(cv.medianBlur(value,5),255,cv.ADAPTIVE_THRESH_GAUSSIAN_C,cv.THRESH_BINARY,9,6)
    noise=np.random.default_rng(41).normal(0,2.9,edges.shape).astype("f")
    lut=np.arange(256,dtype="f")
    lut=np.round(lut/30)*27+14
    ink=cv.LUT(smooth,lut.clip(0,255).astype("uint8"))
    factor=(.6+.4*cv.GaussianBlur(edges,(3,3),.73)/255).astype("f")
    for i,(k,c) in enumerate([(1.02,7),(.988,4),(.91,9)]):
        ink[:,:,i]=(ink[:,:,i]*factor*k+noise+c).clip(0,255).astype("uint8")
    return ink


def load_plate(path,sz,rgba=False):
    with Image.open(path) as file:
        img=ImageOps.exif_transpose(file)
        if rgba:
            require("A" in img.getbands(),"Foreground must be an RGBA image")
        img=img.convert("RGBA" if rgba else "RGB")
        img.thumbnail(tuple(round(n*1.5) for n in sz),Image.Resampling.LANCZOS)
        return np.array(img)


def geometry(src,sz,shot,t,depth=1):
    h,w=src.shape[:2]
    W,H=sz
    cam=shot.get("camera","locked")
    u=ease(t)
    zoom={"push":1+.111*u,"pull":1.111-.111*u,"pan":1.145,"locked":1.0}[cam]
    scale=max(W/w,H/h)*(1+(zoom-1)*depth)
    x,y=shot.get("focus",[.5,.5])
    shift=(u-.5)*.115*depth if cam=="pan" else 0
    tx=min(0,max(W-w*scale,W*.5-(x+shift)*w*scale))
    ty=min(0,max(H-h*scale,H*.5-y*h*scale))
    return np.array([[scale,0.,tx],[0.,scale,ty]],dtype="d")


def blend(prev,new,p,kind):
    if kind=="cut" or p>=1:return new
    if kind=="fade":return cv.addWeighted(prev,1-p,new,p,0)
    h,w=new.shape[:2]
    if kind=="open":
        m=np.clip(.5+(h*.5*p-np.abs(np.arange(h,dtype="f")-h*.5))/max(2,h*.014),0,1)[:,None]
        z=cv.resize(m,(w,h))
        out=cv.blendLinear(prev,new,1-z,z)
        for y in (h*.5*(1-p),h*.5*(1+p)):
            glow(out,w*.5,y,w*.54,(34,21,7),.024)
        return out
    u,v=np.meshgrid(np.linspace(0,1,200,dtype="f"),np.linspace(0,.042,110,dtype="f"))
    z=cv.resize(np.clip((p*1.14-u-v)*11,0,1),(w,h))
    return cv.blendLinear(prev,new,1-z,z)


def effect(frame,name,pos,t):
    h,w=frame.shape[:2]
    x,y=pos[0]*w,pos[1]*h
    unit=min(w,h)
    if name=="water":
        line=int(y)
        rows=h-line
        if rows<3:return
        # Dispersion at the horizon, fresnel glints on the reflection axis.
        v,u=np.mgrid[:97,:190].astype("f")
        u/=189
        v/=96
        d=np.sqrt(v+.02)*109
        m=(v**.63)*unit*.005
        dx=m*(np.sin(d+u*12-2.1*t)+.47*np.sin(1.53*d+2*u-t*2.87))
        dy=m*(np.sin(d*.7-u*8-1.57*t)+.51*np.cos(d*1.6+u*17-t*2.68))*.61
        xx=cv.resize(dx,(w,rows))+np.arange(w,dtype="f")
        yy=cv.resize(dy,(w,rows))+np.arange(rows,dtype="f")[:,None]
        frame[line:]=cv.remap(frame[line:],xx,yy,cv.INTER_LINEAR,borderMode=cv.BORDER_REFLECT)
        for a,b,c,s,g in RNG:
            k=max(0,math.sin(a*19+b*21+t*(2+g*3))-.44)
            if k>0:glow(frame,x+(a-.5)*w*(.09+.25*b),y+rows*b,unit*(.009+.051*s),(130*k,96*k,52*k),.1)
    if name=="steam":
        smoke=np.zeros((160,round(160*w/h)),np.uint8)
        for j,(a,b,c,d,e) in enumerate(RNG[:43]):
            v=(a+.37*t)%1
            xx=x+unit*((b-.5)*.14+.036*math.sin(8*v+.66*t+2*b)*v)
            yy=y-unit*.32*v
            cv.circle(smoke,(round(xx*160/h),round(yy*160/h)),round(1+v*4),round(43*math.sin(math.pi*v)), -1)
        m=cv.resize(cv.GaussianBlur(smoke,(0,0),2.31),(w,h))
        cv.add(frame,cv.cvtColor(m,cv.COLOR_GRAY2RGB),dst=frame)
    if name=="light":
        q=.85+.10*math.sin(t*2.6)+.05*math.cos(t*5.9)
        glow(frame,x,y,unit*.33,(72*q,37*q,13*q))
        glow(frame,x,y,unit*.129,(87*q,65*q,28*q))
    if name in ("stars","petals"):
        for a,b,c,s,g in RNG[:50]:
            if name=="stars":
                q=(.49+.48*math.sin(g*3+t*(1+c)+b*19))**2
                glow(frame,w*a,h*b,unit*(.003+.009*c),(140*q,111*q,66*q))
            else:
                u=((t*(.07+.07*c)+b)%1)
                X=w*((a+.24*u+.016*math.sin(t*2+c*12))%1)
                Y=h*(u*1.14-.07)
                r=unit*(.003+.01*s*s)
                cv.ellipse(frame,(round(X*8),round(Y*8)),(round(8*r),max(5,round(4*r*abs(math.cos(t+g*7))))),
                           90*t+a*180,0,360,(251,212+26*s,209+32*s),-1,cv.LINE_AA,3)


def sign(shot,font_path,sz):
    # The label is typeset only once. It stays still even while foliage moves.
    w,h=sz
    size=round(min(w,h)*shot.get("label_size",.052)*3)
    f=ImageFont.truetype(font_path,size) if font_path else ImageFont.load_default(size=size)
    value=shot["label"]
    box=f.getbbox(value)
    layer=Image.new("RGBA",(box[2]-box[0]+size,box[3]-box[1]+size))
    draw=ImageDraw.Draw(layer)
    draw.text((size//2-box[0],size//2-box[1]),value,font=f,fill="#fffbeb",
              stroke_width=max(1,size//30),stroke_fill="#122540cd")
    layer=layer.rotate(shot.get("angle",0),expand=True,resample=Image.Resampling.BICUBIC)
    layer=layer.resize((layer.width//3,layer.height//3),Image.Resampling.LANCZOS)
    cx,cy=shot.get("label_at",[.5,.36])
    x,y=round(cx*w-layer.width/2),round(cy*h-layer.height/2)
    require(0<=x<=w-layer.width and 0<=y<=h-layer.height,
            "Label clipped. Choose an inset label_at or reduce label_size.")
    b=np.asarray(layer)
    return x,y,b[:,:,:3].copy(),b[:,:,3].astype("f")/255


class Plate:
    def __init__(self,root,doc,s,sz,font):
        self.sz,self.s,self.fps=sz,s,doc["fps"]
        self.is_card=s["kind"]=="card"
        self.fg=None
        self.label=sign(s,font,sz) if s.get("label") else None
        self.ink=caption(s["caption"],sz,font,self.is_card) if s.get("caption") else None
        if self.is_card:
            self.img=card(sz)
        else:
            tag=s["id"]
            if doc["mode"]=="art":
                self.img=load_plate(asset(root,"art/"+tag+".png","art"),sz)
            else:
                self.img=print_ink(load_plate(asset(root,"refs/"+tag+".jpg","refs"),sz))
            if s.get("foreground"):
                self.fg=load_plate(asset(root,s["foreground"],"art"),sz,True)
                require(abs(self.fg.shape[1]/self.img.shape[1]*self.img.shape[0]/self.fg.shape[0]-1)<.018,
                        "Use full-canvas, matching aspect ratio for foreground")
        self.dim=np.linspace(0,1,sz[1],dtype="f")
        self.dim=1-.457*np.exp(-((self.dim-.86)/.142)**2)

    def image(self,j):
        w,h=self.sz
        sec=j/self.fps
        p=j/max(1,self.s["frames"]-1)
        if self.is_card:
            a=self.img.copy()
            effect(a,"stars",(.5,.5),sec)
            for i in range(3):
                b=.62+.36*math.sin(4*sec-.9*i)
                glow(a,w*.5+(i-1)*min(w,h)*.042,h*.277,min(w,h)*.022,(241*b,211*b,155*b))
            return a
        M=geometry(self.img,self.sz,self.s,p)
        a=cv.warpAffine(self.img,M,self.sz,flags=cv.INTER_CUBIC,borderMode=cv.BORDER_REPLICATE)
        effect(a,self.s.get("fx","still"),self.s.get("at",[.5,.6]),sec)
        if self.label:
            x,y,ink,mask=self.label
            roi=a[y:y+mask.shape[0],x:x+mask.shape[1]]
            cv.blendLinear(roi,ink,1-mask,mask,dst=roi)
        if self.fg is not None:
            M=geometry(self.fg,self.sz,self.s,p,1.8)
            M[0,2]+=w*.011*math.sin(sec*1.57)
            b=cv.warpAffine(self.fg,M,self.sz,flags=cv.INTER_LINEAR,borderMode=cv.BORDER_REPLICATE)
            mask=b[:,:,3].astype("f")/255
            cv.blendLinear(a,b[:,:,:3].copy(),1-mask,mask,dst=a)
        return a

    def text(self,a,j,cue):
        if not self.ink:return
        start,stop,beats=cue
        if j<start or j>=stop:return
        alpha=ease((stop-j)/(.22*self.fps))
        if self.is_card:
            add_text(a,self.ink,alpha,True,sum(i<=j for i in beats))
        else:
            alpha*=ease((1+j-start)/(.22*self.fps))
            dim=1-(1-self.dim)*alpha
            cv.multiply(a,cv.cvtColor(np.tile(dim[:,None],(1,self.sz[0])),cv.COLOR_GRAY2RGB),dst=a,dtype=cv.CV_8U)
            add_text(a,self.ink,alpha)
