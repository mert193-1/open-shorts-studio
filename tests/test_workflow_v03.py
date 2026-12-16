import unittest,tempfile,sys,types
from pathlib import Path
from unittest.mock import patch
from shorts.creator import art
from shorts.finish import write_ass
from shorts.media import find_highlights,transcribe_local
from shorts.reframe import motion_expression,crop_filter
from shorts.publish import publishing_copy,cover_image
from PIL import Image

class GeneralWorkflowTests(unittest.TestCase):
    def test_plain_background(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"canvas.jpg"
            art(p,"slate")
            with Image.open(p) as image:
                self.assertEqual(image.getpixel((0,0)),image.getpixel((400,600)))
    def test_keyword_ranking(self):
        cues=[dict(start=0,end=15,text="An introduction to the topic."),dict(start=15,end=30,text="Important gardening tip. Tomato soil and watering.") ]
        picked=find_highlights(30,[0.02]*30,[.1]*30,cues,length=15,limit=1,focus="tomato gardening",strategy="speech")
        self.assertGreaterEqual(picked[0]["start"],12)
        self.assertIn("Matches your topic keywords",picked[0]["reasons"])
    def test_word_animations(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"captions.ass"
            write_ass([dict(start=0,end=2,text="One two",words=[dict(start=0,end=.7,text="One"),dict(start=.7,end=2,text="two")])],p,caption_style="kinetic",opening=False)
            text=p.read_text()
            self.assertEqual(text.count("Dialogue:"),2)
            self.assertIn(r"{\c&H58D9FF&}One",text)
            self.assertIn("0:00:00.70",text)
    def test_word_time_adapter(self):
        words=[types.SimpleNamespace(start=.1,end=.7,word=" Hello"),types.SimpleNamespace(start=.7,end=1.2,word=" world")]
        segment=types.SimpleNamespace(start=.1,end=1.2,text=" Hello world",words=words)
        class Model:
            def __init__(self,*a,**k): assert k["local_files_only"]
            def transcribe(self,*a,**k):
                assert k["word_timestamps"]
                return iter([segment]),None
        with tempfile.TemporaryDirectory() as d,patch.dict(sys.modules,{"faster_whisper":types.SimpleNamespace(WhisperModel=Model)}):
            cues=transcribe_local("file.wav",d,"en")
            self.assertEqual(cues[0]["words"][1]["start"],.7)
    def test_crop_expression(self):
        s=motion_expression([(0,.2,.5),(1,.8,.4)],1)
        self.assertIn("clip((t-0.0000)/1.0000,0,1)",s)
        self.assertIn("crop=1080:1920",crop_filter([]))
    def test_publishing(self):
        out=publishing_copy("My own project","My own original script.","tr")
        self.assertEqual(out["titles"][0],"My own project")
        self.assertIn("#Shorts",out["description"])
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"cover.jpg";cover_image(path,"My own project","paper")
            with Image.open(path) as image: self.assertEqual(image.size,(1080,1920))
if __name__=="__main__":unittest.main()
