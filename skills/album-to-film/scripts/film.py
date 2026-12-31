#!/usr/bin/env python3
"""Album to Film command-line entrypoint."""
import argparse
import subprocess
import sys
from pathlib import Path

try:
    from album import board, collect, crop, load, plan
    from studio import ffmpeg, render, validate
except ImportError as exc:
    sys.exit(f"{exc}\nInstall dependencies: python -m pip install -r \"{Path(__file__).resolve().parent.parent/'requirements.txt'}\"")


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    subs=ap.add_subparsers(dest="command",required=True)
    def project(cmd,desc,input_folder=False):
        p=subs.add_parser(cmd,help=desc)
        if input_folder:p.add_argument("source",type=Path)
        p.add_argument("project",type=Path)
        return p
    def planning(p):
        p.add_argument("--seconds",type=float,default=60)
        p.add_argument("--aspect",choices=["16:9","9:16","1:1"],default="16:9")
        p.add_argument("--fps",type=int,choices=[24,25,30],default=30)
        p.add_argument("--brief",type=Path)
    def export(p,size):
        p.add_argument("--size",choices=["draft","hd","full"],default=size)
        p.add_argument("--font")
        p.add_argument("--mobile",action="store_true")
        p.add_argument("--out",default="export",help="new output subdirectory")
    subs.add_parser("doctor",help="Check the local encoder")
    project("collect","Create a local contact sheet from a folder, photo or ZIP",True)
    p=project("crop","Register a rectangular region of a collage as a new shot")
    p.add_argument("id")
    p.add_argument("box",type=float,nargs=4,metavar="EDGE")
    p=project("plan","Compile a JSON brief into a timed storyboard")
    planning(p)
    p.add_argument("--mode",choices=["art","print"],default="art")
    project("board","Refresh shot list and prompts after editing story.json")
    p=project("render","Encode and verify a storyboard")
    export(p,"full")
    p=project("quick","Offline print treatment of local images, with automatic rough cut",True)
    planning(p)
    export(p,"hd")
    p=project("demo","Create an original example and render it offline")
    p.add_argument("--lang",choices=["auto","zh","en"],default="auto")
    export(p,"hd")
    a=ap.parse_args()
    if a.command=="doctor":
        data=subprocess.check_output(ffmpeg()+["-encoders"],text=True)
        if "libx264 " not in data:raise RuntimeError("FFmpeg lacks libx264")
        print("Python",sys.version.split()[0],"· Pillow + NumPy + OpenCV · FFmpeg libx264 OK")
        return
    root=a.project.resolve()
    if a.command in ("collect","quick"):collect(a.source.expanduser(),root)
    if a.command=="crop":crop(root,a.id,a.box)
    if a.command in ("plan","quick"):
        plan(root,a.seconds,a.brief,a.aspect,"print" if a.command=="quick" else a.mode,a.fps)
    if a.command=="board":
        doc=load(root/"story.json")
        validate(doc)
        board(root,doc)
    if a.command=="demo":
        from example import demo
        demo(root,a.lang,a.font)
    if a.command in ("render","demo","quick"):
        render(root,a.size,a.font,a.mobile,a.out)


if __name__=="__main__":
    try:
        main()
    except (OSError,ValueError,TypeError,KeyError,RuntimeError,subprocess.CalledProcessError) as exc:
        sys.exit(f"album-to-film: {exc}")
