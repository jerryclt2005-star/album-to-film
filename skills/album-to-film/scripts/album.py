"""Local intake. Never unpack arbitrary ZIP paths or send files to a service."""
import json
import io
import math
import stat
import warnings
import zipfile
from pathlib import Path, PurePosixPath

import numpy as np
from PIL import Image, ImageOps, ImageDraw, ImageFont, features

try:
    from pillow_heif import register_heif_opener
    register_heif_opener()
except ImportError:
    pass

TYPES = {".jpg", ".jpeg", ".png", ".webp", ".heic", ".heif", ".tif", ".tiff", ".avif", ".bmp"}
MAX_FILE = 64 << 20
MAX_SUM = 2 << 30
MAX_COUNT = 800
Image.MAX_IMAGE_PIXELS = 70_000_000


def require(ok, message):
    if not ok:
        raise ValueError(message)


def dump(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def load(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def asset(root, name, folder):
    # Project manifests may only refer to local media in the nominated directory.
    require(isinstance(name, str) and name and ":" not in name and "\\" not in name, "Invalid asset name")
    path = Path(name)
    require(not path.is_absolute() and ".." not in path.parts and len(path.parts) == 2
            and path.parts[0] == folder, f"Use {folder}/filename for {name}")
    p = root / path
    require(not p.parent.is_symlink() and not p.is_symlink() and p.is_file(), f"Missing or unsafe file: {name}")
    require(p.stat().st_size <= 512 << 20, f"Large file: {name}")
    return p


def init_project(root):
    root.mkdir(parents=True, exist_ok=False)
    for name in ("refs", "art", "audio", "sheets"):
        (root / name).mkdir()
    (root / ".gitignore").write_text("*\n", encoding="ascii")


def entries(source):
    if source.is_dir():
        for f in sorted(source.rglob("*"), key=lambda p: str(p).casefold()):
            if not f.is_file() or f.is_symlink() or f.suffix.lower() not in TYPES:
                continue
            if any(part.startswith(".") or part=="__MACOSX" for part in f.relative_to(source).parts):
                continue
            if source.resolve() not in f.resolve().parents:
                continue
            yield f.suffix.lower(), f.stat().st_size, f.read_bytes
    elif source.suffix.lower()==".zip":
        with zipfile.ZipFile(source) as z:
            for item in sorted(z.infolist(), key=lambda i: i.filename.casefold()):
                name = PurePosixPath(item.filename.replace("\\", "/"))
                if item.is_dir() or name.is_absolute() or ":" in str(name) or name.suffix.lower() not in TYPES:
                    continue
                if any(part.startswith(".") or part=="__MACOSX" for part in name.parts):
                    continue
                if stat.S_ISLNK(item.external_attr >> 16):
                    continue
                yield name.suffix.lower(), item.file_size, lambda item=item: z.read(item)
    elif source.is_file() and source.suffix.lower() in TYPES:
        yield source.suffix.lower(), source.stat().st_size, source.read_bytes
    else:
        raise ValueError("Expected a folder, a supported image or a ZIP")


def add_ref(im, root, rows, parent=None, region=None):
    im = ImageOps.exif_transpose(im).convert("RGB")
    im.thumbnail((3200, 3200), Image.Resampling.LANCZOS)
    im.info.clear()
    tag = f"P{len(rows)+1:03d}"
    im.save(root/"refs"/(tag+".jpg"), quality=95, subsampling=0)
    g = np.asarray(im.convert("L").resize((9,8), Image.Resampling.BILINEAR))
    sig = int.from_bytes(np.packbits(g[:,1:]>g[:,:-1]).tobytes(), "big")
    avg = list(im.resize((1,1)).getpixel((0,0)))
    row = {"id":tag,"size":list(im.size),"hash":f"{sig:016x}","rgb":avg}
    if parent:
        row.update(parent=parent, crop=region)
    for prev in rows:
        if parent == prev["id"]:
            continue
        dist = bin(int(prev["hash"],16)^sig).count("1")
        if dist<=5 and sum(abs(a-b) for a,b in zip(avg,prev["rgb"])) < 54:
            row["similar_to"] = prev["id"]
            break
    rows.append(row)


def contact(root, catalog):
    dump(root/"catalog.json",catalog)
    font = ImageFont.load_default(size=18)
    rows = catalog["images"]
    for start in range(0,len(rows),20):
        page = rows[start:start+20]
        sheet = Image.new("RGB",(1120,math.ceil(len(page)/4)*210),"#142331")
        pen = ImageDraw.Draw(sheet)
        for k,row in enumerate(page):
            x, y = k%4*280, k//4*210
            im = Image.open(root/"refs"/(row["id"]+".jpg"))
            im.thumbnail((264,164))
            sheet.paste(im,(x+(280-im.width)//2,y+6+(164-im.height)//2))
            label=row["id"]
            if "similar_to" in row:
                label+="  ~ "+row["similar_to"]
            if "parent" in row:
                label+="  / "+row["parent"]
            pen.text((x+12,y+174),label,font=font,fill="#fcd58f")
        sheet.save(root/"sheets"/f"{1+start//20:02}.jpg",quality=89)


def collect(source,root):
    require(source.exists(),"Source does not exist")
    if source.is_dir():
        require(source.resolve() not in root.resolve().parents,"Keep the project outside the input folder")
    init_project(root)
    rows,skipped=[],[]
    total=0
    for number,(ext,n,read) in enumerate(entries(source),1):
        require(number<=MAX_COUNT and total+n<=MAX_SUM,"Input limit reached. Use a smaller batch and a new directory.")
        total+=n
        if n>MAX_FILE:
            skipped.append([number,ext,"over 64 MiB"])
            continue
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("error",Image.DecompressionBombWarning)
                with Image.open(io.BytesIO(read())) as im:
                    add_ref(im,root,rows)
        except (OSError,ValueError,RuntimeError,NotImplementedError,Image.DecompressionBombWarning,
                Image.DecompressionBombError,zipfile.BadZipFile) as e:
            skipped.append([number,ext,type(e).__name__])
    contact(root,{"images":rows,"skipped":skipped})
    print(f"{len(rows)} images / {len(skipped)} skipped. Inspect sheets/ and catalog.json. HEIC may need pillow-heif.")
    require(rows,"No usable images. Check catalog.json and use a new project folder.")


def crop(root,tag,rect):
    catalog=load(root/"catalog.json")
    rows=catalog["images"]
    require(tag in {i["id"] for i in rows},"Unknown image ID")
    x,y,r,b=rect
    require(0<=x<r<=1 and 0<=y<b<=1,"Use left top right bottom in 0..1")
    with Image.open(asset(root,"refs/"+tag+".jpg","refs")) as src:
        box=tuple(round(v*n) for v,n in zip(rect,src.size*2))
        require(box[2]>box[0] and box[3]>box[1],"Empty crop")
        add_ref(src.crop(box),root,rows,tag,rect)
    contact(root,catalog)
    print("Created",rows[-1]["id"],"from",tag)


def plan(root,seconds,brief,aspect,mode,fps):
    catalog=load(root/"catalog.json")["images"]
    rows={q["id"]:q for q in catalog}
    data=load(brief) if brief else {}
    require(isinstance(data,dict),"Brief must be a JSON object")
    require(6<=seconds<=900,"Choose 6–900 seconds")
    shots=data.get("shots")
    if shots is None:
        pool=[row["id"] for row in catalog if not row.get("similar_to") and "parent" not in row]
        count=min(len(pool),max(1,round(seconds/4.5)))
        shots=[{"id":pool[i]} for i in np.linspace(0,len(pool)-1,count,dtype=int)]
    require(isinstance(shots,list) and shots and all(isinstance(s,dict) and s.get("id") in rows for s in shots),
            "Give each shot a valid catalog ID")
    sequence=[]
    if data.get("title"):
        sequence.append(dict(kind="card",caption=data["title"],weight=.80,enter="cut",beat="开场"))
    for i,shot in enumerate(shots):
        tag=shot["id"]
        h={"caption":"","camera":["push","locked","pull","pan"][i%4],"fx":"still",
           "weight":1,"enter":("open" if sequence else "cut") if i==0 else "fade","beat":"画面"}
        h.update(shot)
        h.update(kind="scene",id=tag)
        sequence.append(h)
    if data.get("ending"):
        sequence.append(dict(kind="card",caption=data["ending"],weight=.91,enter="fade",beat="回信"))
    n=round(fps*seconds)
    weights=[float(q.pop("weight")) for q in sequence]
    require(all(math.isfinite(v) and 0<v<=100 for v in weights),"Invalid weights")
    edges=[0]+[round(n*sum(weights[:i])/sum(weights)) for i in range(1,len(weights)+1)]
    for i,shot in enumerate(sequence):
        shot["frames"]=edges[i+1]-edges[i]
        require(shot["frames"]>=fps,"Too many shots for duration. Allow at least one second per shot.")
    doc={"version":1,"aspect":aspect,"fps":fps,"mode":mode,"style":data.get("style","手绘水彩，暖色纸纹，自然光"),
         "shots":sequence}
    for key in ("score","key","sounds","volume","cover"):
        if key in data:
            doc[key]=data[key]
    require(not (root/"story.json").exists(),"story.json exists. Edit it directly or rename it before replanning.")
    dump(root/"story.json",doc)
    board(root,doc)


def tc(f,fps):
    ms=round(f*1000/fps)
    return f"{ms//3600000:02d}:{ms//60000%60:02d}:{ms//1000%60:02d},{ms%1000:03d}"


def board(root,doc):
    fps=doc["fps"]
    lines=["# 分镜表","",f'{doc["aspect"]} · {fps} fps · {doc["mode"]}',"",
           "| 时间 | 镜头 | 素材 | 意图 | 屏幕文字 | 动作 | 转场 | 声音 |",
           "|---|---|---|---|---|---|---|---|"]
    prompts=[]
    current=0
    for i,s in enumerate(doc["shots"],1):
        end=current+s["frames"]
        clip=tc(current,fps)[3:].replace(",",".")+" – "+tc(end,fps)[3:].replace(",",".")
        tag=s.get("id","—")
        part=[clip,str(i),tag,s.get("beat",""),s.get("caption","")+(" / 牌面「"+s["label"]+"」" if s.get("label") else ""),(s.get("camera","locked")+" / "+s.get("fx","still")) if tag!="—" else "逐字显现",
              s.get("enter","fade"),s.get("sound","")]
        lines.append("| "+" | ".join(str(k).replace("|","／").replace("\n"," / ") for k in part)+" |")
        if s.get("kind")=="scene":
            prompts.append({"shot":i,"reference":"refs/"+tag+".jpg","output":"art/"+tag+".png",
                 "instruction":("留出纯色无字牌面供后期排字。" if s.get("label") else "")+f'{doc["aspect"]}。{doc["style"]}。以参考为准，重新绘制。'+
                 '保留主体相对位置、光线和关键形态。除非另有说明，移除私人标识、可辨认面孔与多余文字。'+
                 '底部留出字幕空间，不画字幕。'+s.get("art_note","")})
        current=end
    lines+=["",f"全片 {current} 帧，约 {current/fps:.2f} 秒。"]
    (root/"storyboard.md").write_text("\n".join(lines)+"\n",encoding="utf-8")
    dump(root/"prompts.json",prompts)
    print(f"{len(doc['shots'])} shots · {current/fps:.2f}s · storyboard.md / story.json / prompts.json")
