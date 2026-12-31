"""Compile an editable storyboard into a fixed-frame-rate movie and check its decode."""
import math
import os
import re
import subprocess
import tempfile
from pathlib import Path

import cv2 as cv
import imageio_ffmpeg
import numpy as np
from PIL import Image, ImageOps

from album import asset, board, dump, load, require, tc
from painting import Plate, blend, choose_font, ease, card

RATE=48000


def ffmpeg():
    return [imageio_ffmpeg.get_ffmpeg_exe(),"-nostdin","-v","error","-xerror"]


def cue_for(s,fps,index):
    n=s["frames"]
    title=s["kind"]=="card"
    trans=0 if s.get("enter","fade")=="cut" else min(round(fps*.62),n//4)
    start=trans+round(.10*fps)
    stop=n-round(.08*fps)
    times=[]
    if title and s.get("caption"):
        chars=s["caption"].replace("\n","")
        weights=[1.65 if c in "，、。…！,.?!？" else 1+.11*math.sin(j*7.84) for j,c in enumerate(chars)]
        span=min(round(.151*fps*len(chars)),round((stop-start)*.69))
        times=[start+round(span*sum(weights[:j])/sum(weights)) for j in range(len(chars))]
    return trans,(start,stop,times)


def validate(doc):
    require(doc.get("version")==1,"Unsupported story format")
    require(doc.get("fps") in (24,25,30) and isinstance(doc["fps"],int),"fps must be 24, 25 or 30")
    require(doc.get("aspect") in ("16:9","9:16","1:1"),"Unknown aspect")
    require(doc.get("mode") in ("art","print"),"Choose art or print")
    require(isinstance(doc.get("shots"),list) and doc["shots"],"No shots")
    for j,s in enumerate(doc["shots"],1):
        require(isinstance(s,dict) and s.get("kind") in ("scene","card"),f"Invalid shot {j}")
        require(isinstance(s.get("frames"),int) and s["frames"]>=doc["fps"],f"Check duration of shot {j}")
        require(isinstance(s.get("caption",""),str) and len(s.get("caption",""))<=240,f"Invalid caption {j}")
        if s["kind"]=="scene":
            require(re.fullmatch("P[0-9]{3,5}",s["id"]),f"Invalid ID on shot {j}")
        require(s.get("fx","still") in ("still","stars","steam","light","water","petals"),f"Unknown effect {j}")
        require(s.get("camera","locked") in ("locked","push","pull","pan"),f"Unknown camera {j}")
        require(s.get("enter","fade") in ("fade","open","wipe","cut"),f"Unknown transition {j}")
        if "label" in s:
            require(s.get("kind")=="scene" and s.get("camera","locked")=="locked" and
                    isinstance(s["label"],str) and 0<len(s["label"])<=40 and "\n" not in s["label"],
                    "An anchored label needs a locked scene and a short, single line")
            require(.018<=s.get("label_size",.052)<=.16 and -45<=s.get("angle",0)<=45,
                    "Check label size and angle")
        for k in ("focus","at","label_at"):
            if k in s:
                require(len(s[k])==2 and all(0<=v<=1 for v in s[k]),f"Use normalised {k} on shot {j}")
    require(sum(s["frames"] for s in doc["shots"])<=doc["fps"]*900,"Max duration is 900 seconds")
    if "cover" in doc:
        require(isinstance(doc["cover"],int) and 1<=doc["cover"]<=len(doc["shots"]),"cover is 1-based shot number")


def read_audio(root,name,seconds):
    path=asset(root,name,"audio")
    require(path.suffix.lower() in {".wav",".mp3",".flac",".m4a",".ogg"},"Unsupported audio file")
    raw=subprocess.check_output(ffmpeg()+["-protocol_whitelist","file","-format_whitelist","wav,mp3,flac,mov,ogg",
                              "-i",str(path),"-t",str(seconds),"-vn","-ac","2","-ar",str(RATE),"-f","f32le","-"])
    out=np.frombuffer(raw,dtype="<f4").reshape(-1,2)
    require(len(out)>0 and np.isfinite(out).all(),"Invalid audio")
    return out


def sound(root,doc,frames,keys):
    fps=doc["fps"]
    if not (doc.get("score") or doc.get("key") or doc.get("sounds")):
        return None
    n=frames*(RATE//fps)
    mix=np.zeros((n,2),np.float32)
    def put(a,index,gain,fade=.015):
        require(0<=gain<=4 and 0<=index<n,"Check audio gain and placement")
        data=a[:n-index].copy()
        ramp=min(len(data)//2,round(fade*RATE))
        if ramp:
            head=min(ramp,round(.3*RATE))
            data[:head]*=np.linspace(0,1,head)[:,None]
            data[-ramp:]*=np.linspace(1,0,ramp)[:,None]
        mix[index:index+len(data)]+=data*gain
    if doc.get("score"):
        track=read_audio(root,doc["score"],n/RATE)
        if len(track)<n-RATE//2:print("Music ends before the film. Tail will use remaining sound or silence.")
        put(track,0,float(doc.get("volume",.52)),1.2)
    if doc.get("key") and keys:
        key=read_audio(root,doc["key"],.26)
        peak=int(np.argmax(np.abs(key).max(axis=1)))
        for j,frame in enumerate(sorted(set(keys))):
            pos=frame*(RATE//fps)-peak
            put(key[max(0,-pos):],max(0,pos),(.068+.02*math.sin(j*1.68))/max(.04,float(np.abs(key).max())),.004)
    for s in doc.get("sounds",[]):
        pos=round(float(s["time"])*RATE)
        put(read_audio(root,s["file"],min(120,n/RATE)),pos,float(s.get("gain",.56)))
    mix*=min(1,.91/max(.01,float(np.max(np.abs(mix)))))
    return mix


def dimensions(aspect,size):
    w,h={"draft":(640,360),"hd":(1280,720),"full":(1920,1080)}[size]
    return {"16:9":(w,h),"9:16":(h,w),"1:1":(h,h)}[aspect]


def probe(path,frames):
    cmd=ffmpeg()+["-i",str(path),"-map","0:v:0","-map","0:a?","-progress","pipe:1","-nostats","-f","null","-"]
    status=subprocess.check_output(cmd,text=True)
    matches=re.findall(r"^frame=\s*(\d+)",status,flags=re.MULTILINE)
    require(matches and int(matches[-1])==frames and "progress=end" in status,"Incomplete video decode")


def encode(path,sz,fps,out,images,frames):
    w,h=sz
    cmd=ffmpeg()+["-f","rawvideo","-pixel_format","rgb24","-video_size",f"{w}x{h}",
                  "-framerate",str(fps),"-i","pipe:0"]
    if out is not None:
        cmd+=["-f","f32le","-ar",str(RATE),"-ac","2","-i",str(out),"-c:a","aac","-b:a","192k"]
    cmd+=["-vf","scale=out_color_matrix=bt709","-colorspace","bt709","-color_primaries","bt709","-color_trc","bt709",
          "-c:v","libx264","-preset","veryfast","-threads","4","-crf","17","-pix_fmt","yuv420p",
          "-movflags","+faststart","-n",str(path)]
    with subprocess.Popen(cmd,stdin=subprocess.PIPE) as proc:
        try:
            for a in images:
                proc.stdin.write(a.tobytes())
        finally:
            proc.stdin.close()
        if proc.wait():
            raise RuntimeError("FFmpeg encode failed")
    probe(path,frames)


def render(root,size,font,mobile,folder):
    require(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,64}",folder),"Pick an export folder name such as v2")
    out=root/folder
    require(not out.exists() and not out.is_symlink(),"Export already exists. Use --out v2 or another new name.")
    doc=load(root/"story.json")
    validate(doc)
    fps,shots=doc["fps"],doc["shots"]
    sz=dimensions(doc["aspect"],size)
    board(root,doc)
    ft=choose_font("".join(s.get("caption","")+s.get("label","") for s in shots),font)
    cover=doc.get("cover",next((i for i,s in enumerate(shots,1) if s["kind"]=="scene"),1))
    cues=[]; subtitles=[]; keys=[]; offset=0
    for i,s in enumerate(shots):
        if doc["mode"]=="art" and s["kind"]=="scene":
            asset(root,"art/"+s["id"]+".png","art")
        if s.get("foreground"):asset(root,s["foreground"],"art")
        trans,cue=cue_for(s,fps,i)
        cues.append((trans,cue))
        start,end,beats=cue
        keys.extend(offset+b for b in beats)
        if s.get("caption"):
            if len(s["caption"])*fps/(end-start)>8.5:
                print(f"Check reading time in shot {i+1}")
            subtitles.append(f'{len(subtitles)+1}\n{tc(offset+start,fps)} --> {tc(offset+end,fps)}\n{s["caption"]}\n')
        offset+=s["frames"]
    mix=sound(root,doc,offset,keys)
    with tempfile.TemporaryDirectory(prefix=".building-",dir=root) as tmp:
        job=Path(tmp)
        audio=None
        if mix is not None:
            audio=job/"mix.raw"
            mix.astype("<f4",copy=False).tofile(audio)
            del mix
        def images():
            prev=card(sz) if cues[0][0] else None
            cols=4 if doc["aspect"]!="9:16" else 6
            thumb=(260,156) if cols==4 else (152,270)
            if doc["aspect"]=="1:1":thumb=(208,208)
            sheet=None
            for i,s in enumerate(shots):
                plate=Plate(root,doc,s,sz,ft)
                trans,cue=cues[i]
                print(f'Shot {i+1}/{len(shots)}',s.get("id","card"),flush=True)
                n=s["frames"]
                for j in range(n):
                    a=plate.image(j)
                    if prev is not None and j<trans:
                        a=blend(prev,a,ease((j+1)/trans),s.get("enter","fade"))
                    if j==n-1:prev=a.copy()
                    if cover==i+1 and j==n//2 and s["kind"]=="scene":
                        Image.fromarray(a).save(job/"cover.jpg",quality=96)
                    plate.text(a,j,cue)
                    if j==min(n-1,round(n*.78)):
                        if cover==i+1 and s["kind"]=="card":Image.fromarray(a).save(job/"cover.jpg",quality=96)
                        k=i%(4*cols)
                        if k==0:
                            rows=min(4,math.ceil((len(shots)-i)/cols))
                            sheet=Image.new("RGB",(thumb[0]*cols,thumb[1]*rows),"#142131")
                        photo=ImageOps.pad(Image.fromarray(a),thumb,color="#142131")
                        sheet.paste(photo,(k%cols*thumb[0],k//cols*thumb[1]))
                        if k==4*cols-1 or i==len(shots)-1:
                            sheet.save(job/f"review-{1+i//(4*cols):02}.jpg",quality=91)
                    yield a
        target=job/"film.mp4"
        encode(target,sz,fps,audio,images(),offset)
        if audio:audio.unlink()
        if mobile:
            small=job/"mobile.mp4"
            factor=min(1.,1280/max(sz),720/min(sz))
            w,h=[2*round(v*factor/2) for v in sz]
            subprocess.run(ffmpeg()+["-i",str(target),"-vf",f"scale={w}:{h}:flags=lanczos","-c:v","libx264",
                           "-preset","fast","-crf","21","-maxrate","4M","-bufsize","8M","-pix_fmt","yuv420p",
                           "-c:a","copy","-movflags","+faststart",str(small)],check=True)
            probe(small,offset)
        if subtitles:(job/"captions.srt").write_text("\n".join(subtitles),encoding="utf-8")
        dump(job/"report.json",{"width":sz[0],"height":sz[1],"fps":fps,"frames":offset,"seconds":offset/fps,
             "captions":len(subtitles),"audio":bool(audio),"mobile":mobile,"mode":doc["mode"],"full_decode":True})
        require(not out.exists(),"Export folder already exists")
        os.rename(job,out)
    print("Verified",out/"film.mp4")
