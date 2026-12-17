"""Opt-in real-model QA, using disposable media and separately licensed local fixtures.
OSS_VOICE_MODELS=/path/to/piper OSS_WHISPER_MODEL=/path/to/whisper python -m unittest discover -s tests -p real_ai_qa.py -v
Optional OSS_FACE_QA=1 requires scikit-image (QA-only, not distributed).
"""
import os
import tempfile
import unittest
import wave
from pathlib import Path
from shorts.voices import synthesize
from shorts.media import FFMPEG, run, probe, transcribe_local, sample_signals, find_highlights, export_clip
from shorts.reframe import face_path

@unittest.skipUnless(os.getenv("OSS_VOICE_MODELS") and os.getenv("OSS_WHISPER_MODEL"),"Explicit real-model fixtures required")
class RealAI(unittest.TestCase):
    def setUp(self):
        d=tempfile.TemporaryDirectory();self.addCleanup(d.cleanup);self.root=Path(d.name)
        self.voices=os.environ["OSS_VOICE_MODELS"];self.model=os.environ["OSS_WHISPER_MODEL"]
    def voice(self,name,words):
        wav=self.root/(name+".wav")
        synthesize(words,wav,"piper:"+name,model_dir=self.voices)
        with wave.open(str(wav)) as stream:
            self.assertGreater(stream.getnframes()/stream.getframerate(),1)
            self.assertEqual(stream.getframerate(),48000)
        return wav
    def test_neural_english_and_turkish(self):
        for name,language,phrase,expected in [
            ("en_US-lessac-medium","en","Why is the sky blue? Light scatters in the atmosphere.",["sky","blue","light"]),
            ("tr_TR-dfki-medium","tr","Bugün yeni bir hikaye anlatacağız. Hadi başlayalım.",["bugün","yeni","hikaye"])]:
            wav=self.voice(name,phrase);cues=transcribe_local(wav,self.model,language)
            words=" ".join(x["text"] for x in cues).lower()
            print(language, words, flush=True)
            self.assertGreaterEqual(sum(x in words for x in expected),2)
            self.assertTrue(any(c.get("words") for c in cues))
    def test_long_video_real_transcript(self):
        wav=self.voice("en_US-lessac-medium","Why is this important? Here is the secret. Practice makes a difficult task easier. Because small improvements build confidence over time. Remember to review what you have learned.")
        movie=self.root/"long.mp4"
        run([FFMPEG,"-y","-v","error","-f","lavfi","-i","testsrc2=size=320x180:rate=8","-i",wav,"-af","adelay=30000,apad","-t","85","-c:v","libx264","-preset","ultrafast","-threads","2","-pix_fmt","yuv420p","-c:a","aac",movie],timeout=120)
        info=probe(movie,uploaded=True);self.assertGreater(info["duration"],80)
        cues=transcribe_local(movie,self.model,"en");self.assertGreater(len(cues),2)
        self.assertTrue(any(29<=c["start"]<=50 for c in cues))
        changes,power=sample_signals(movie,info)
        cuts=find_highlights(info["duration"],changes,power,cues,length=30,limit=3,focus="practice confidence",strategy="speech")
        best=cuts[0];print("Real speech highlight:",best["start"],best["end"],best["score"],flush=True)
        self.assertGreater(min(50,best["end"])-max(30,best["start"]),7)
        out=self.root/"short.mp4";export_clip(movie,out,best["start"],best["end"],cues=cues,preview=True)
        result=probe(out);self.assertEqual((result["width"],result["height"]),(540,960))
    @unittest.skipUnless(os.getenv("OSS_FACE_QA")=="1","Optional QA-only image fixture")
    def test_face_detector_and_actual_export(self):
        import cv2
        from skimage import data
        img=self.root/"face.png";cv2.imwrite(str(img),cv2.cvtColor(data.astronaut(),cv2.COLOR_RGB2BGR))
        source=self.root/"face.mp4"
        run([FFMPEG,"-y","-v","error","-loop","1","-i",img,"-vf","scale=360:360,pad=720:360:0:0:black","-t","3","-r","12","-c:v","libx264","-threads","2","-pix_fmt","yuv420p",source])
        points,seen=face_path(source,0,3);self.assertGreater(seen,0)
        _,speaker_seen=face_path(source,0,3,speaker=True);self.assertGreater(speaker_seen,0)
        print("Actual detector samples:",seen,speaker_seen,flush=True)
        out=self.root/"tracked.mp4";export_clip(source,out,0,2,layout="face",captions=False)
        p=probe(out);self.assertEqual((p["width"],p["height"]),(1080,1920))
