"""Small offline integration checks using only temporary, synthetic inputs."""
import io
import json
import subprocess
import sys
import tempfile
import unittest
import wave
import zipfile
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

SCRIPTS = Path(__file__).resolve().parents[1]/"skills"/"album-to-film"/"scripts"
sys.path.insert(0, str(SCRIPTS))
from album import asset, collect, crop, dump, load, plan
from painting import Plate, choose_font
from studio import cue_for, ffmpeg, render, sound


class Workflow(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.parent = Path(tmp.name)
        self.p = self.parent / "试片 project"
        im = Image.new("RGB",(400,200),"#187685")
        ImageDraw.Draw(im).rectangle((200,0,400,200),fill="#ffc17b")
        buffer = io.BytesIO()
        exif=Image.Exif()
        exif[270]="Private location"
        im.save(buffer,format="JPEG",exif=exif)
        with zipfile.ZipFile(self.parent/"input.zip","w") as z:
            for name in ("../ignore.jpg","a.jpg","b.jpg","__MACOSX/c.jpg"):
                z.writestr(name,buffer.getvalue())
            z.writestr("bad.png",b"bad")
        collect(self.parent/"input.zip",self.p)

    def test_intake(self):
        catalog=load(self.p/"catalog.json")
        self.assertEqual(len(catalog["images"]),2)
        self.assertEqual(catalog["images"][1]["similar_to"],"P001")
        self.assertEqual(len(catalog["skipped"]),1)
        self.assertFalse((self.parent/"ignore.jpg").exists())
        with Image.open(self.p/"refs/P001.jpg") as im:
            self.assertFalse(im.getexif())
        crop(self.p,"P001",[.5,0,1,1])
        with Image.open(self.p/"refs/P003.jpg") as im:
            self.assertEqual(im.size,(200,200))
            self.assertGreater(im.getpixel((51,42))[0],220)
        with self.assertRaises(ValueError):
            asset(self.p,"art/../refs/P001.jpg","art")

    def test_no_raw_fallback(self):
        plan(self.p,8,None,"16:9","art",30)
        with self.assertRaises(ValueError):
            render(self.p,"draft",None,False,"release")
        self.assertFalse((self.p/"release").exists())

    def test_portrait_and_sync(self):
        crop(self.p,"P001",[0,0,.5,1])
        sample=np.zeros(4800,dtype="<i2")
        sample[500:506]=6500
        with wave.open(str(self.p/"audio"/"tap.wav"),"wb") as f:
            f.setparams((1,2,48000,0,"NONE",""))
            f.writeframes(sample.tobytes())
        brief=self.p/"brief.json"
        dump(brief,{"key":"audio/tap.wav","ending":"See you.",
                    "shots":[{"id":"P003","caption":"The sea","enter":"open","camera":"locked",
                              "fx":"water","label":"North","label_at":[.5,.24]},
                             {"id":"P001","caption":"The shore","fx":"light","enter":"wipe"}]})
        plan(self.p,7.5,brief,"9:16","print",24)
        doc=load(self.p/"story.json")
        self.assertEqual(sum(s["frames"] for s in doc["shots"]),180)
        plate=Plate(self.p,doc,doc["shots"][0],(360,640),choose_font("North"))
        np.testing.assert_array_equal(plate.image(1)[:170],plate.image(30)[:170])
        trans,cue=cue_for(doc["shots"][0],24,0)
        self.assertGreater(trans,0)
        mix=sound(self.p,doc,180,[24])
        self.assertEqual(int(np.argmax(abs(mix[:,0]))),48000)
        render(self.p,"draft",None,True,"out")
        out=self.p/"out"
        self.assertEqual(load(out/"report.json")["frames"],180)
        self.assertEqual((out/"captions.srt").read_text(encoding="utf-8").count("-->"),3)
        samples=subprocess.check_output(ffmpeg()+["-i",str(out/"film.mp4"),"-map","0:a","-f","s16le","-"])
        self.assertGreater(len(samples),7*48000*4)
        self.assertGreater(np.abs(np.frombuffer(samples,dtype="<i2")).max(),100)
        with self.assertRaises(ValueError):
            render(self.p,"draft",None,True,"out")


if __name__=="__main__":
    unittest.main()
