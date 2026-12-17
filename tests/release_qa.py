"""Offline release acceptance checks: generated, disposable footage; no models or network.

Run: python -m unittest discover -s tests -p 'release_qa.py' -v
Fixtures test signal ranking against known intervals, not audience engagement.
"""
import hashlib
import json
import math
import tempfile
import time
import unittest
import wave
from pathlib import Path

from shorts.media import (
    FFMPEG, export_clip, find_highlights,
    probe, run, sample_signals, signal_overview, write_srt,
)
from shorts.review import inspect
from shorts.voices import catalog, synthesize



def generate(folder, name, segments, size="320x180", fps=12, audio=True):
    """Concatenate real encoded segments with known motion and audio activity."""
    paths = []
    for i, (duration, moving, loud) in enumerate(segments):
        path = folder / f"{name}-{i}.mp4"
        source = f"testsrc2=size={size}:rate={fps}" if moving else f"color=c=0x535c70:s={size}:r={fps}"
        args = [FFMPEG, "-y", "-v", "error", "-f", "lavfi", "-i", source]
        if audio:
            args += ["-f", "lavfi", "-i", "sine=frequency=435:sample_rate=16000" if loud else "anullsrc=r=16000:cl=mono"]
            args += ["-c:a", "aac", "-b:a", "48k", "-ar", "16000", "-ac", "1"]
        args += ["-t", str(duration), "-c:v", "libx264", "-preset", "ultrafast", "-threads", "2", "-pix_fmt", "yuv420p", path]
        run(args, timeout=90)
        paths.append(path)
    manifest = folder / f"{name}.txt"
    manifest.write_text("".join(f"file '{p.name}'\n" for p in paths), encoding="utf-8")
    out = folder / f"{name}.mp4"
    run([FFMPEG, "-y", "-v", "error", "-f", "concat", "-safe", "1", "-i", manifest, "-c", "copy", out], timeout=90)
    return out


class ReleaseAcceptance(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="oss-release-")
        self.addCleanup(self.tmp.cleanup)
        self.folder = Path(self.tmp.name)

    def analyze(self, source, expected_duration, *, cues=None, focus="", strategy="balanced", target=None):
        info = probe(source, uploaded=True)
        self.assertAlmostEqual(info["duration"], expected_duration, delta=.6)
        t = time.monotonic()
        changes, power = sample_signals(source, info)
        cuts = find_highlights(info["duration"], changes, power, cues, length=30, limit=5, focus=focus, strategy=strategy)
        elapsed = time.monotonic() - t
        self.assertEqual(len(changes), math.ceil(info["duration"]))
        self.assertEqual(len(power), len(changes))
        self.assertLessEqual(len(signal_overview(changes, power)), 100)
        self.assertTrue(cuts)
        self.assertEqual([c["score"] for c in cuts], sorted([c["score"] for c in cuts], reverse=True))
        for i, cut in enumerate(cuts):
            self.assertTrue(0 <= cut["start"] < cut["end"] <= info["duration"]+.01)
            self.assertTrue(0 <= cut["score"] <= 100)
            self.assertTrue(cut["reasons"])
            for earlier in cuts[:i]:
                overlap = max(0, min(earlier["end"], cut["end"]) - max(earlier["start"], cut["start"]))
                self.assertLessEqual(overlap, .2*min(earlier["end"]-earlier["start"], cut["end"]-cut["start"])+.02)
        if target:
            best = cuts[0]
            overlap = max(0, min(best["end"], target[1]) - max(best["start"], target[0]))
            self.assertGreaterEqual(overlap / (best["end"]-best["start"]), .8, cuts)
        print(json.dumps({"input":source.name, "seconds":round(info["duration"], 2), "analysis_seconds":round(elapsed, 2), "top":{k:cuts[0][k] for k in ("start","end","score")}, "candidate_count":len(cuts), "target":target}), flush=True)
        return cuts

    def test_transcript_highlight_and_full_export(self):
        # A synthetic transcript and audio pulses are a controlled proxy for
        # a long conversation; real speech recognition is a separate test.
        video = generate(self.folder, "dialogue-proxy", [(75,False,False),(45,False,True),(120,False,False)])
        cues = [{"start":75+i*5, "end":80+i*5, "text":t} for i,t in enumerate([
            "Why does a useful technique work?", "A good first step is preparation.",
            "Choose a practical method.", "Check your result carefully.",
            "Make a clean finish.", "That is the main lesson.",
            "Try the method again.", "Measure the change.", "Now you can practice."
        ])]
        cuts = self.analyze(video,240,cues=cues,focus="technique preparation practical method",strategy="speech",target=(75,120))
        best = cuts[0]; out = self.folder/"short.mp4"; srt = self.folder/"short.srt"
        t=time.monotonic()
        export_clip(video,out,best["start"],best["end"],layout="fit",cues=cues)
        write_srt(cues,srt,best["start"],best["end"])
        report=inspect(out,srt)
        v=report["video"]
        self.assertEqual((v["width"],v["height"],v["fps"],v["codec"],v["pixel_format"],v["audio_codec"]), (1080,1920,30,"h264","yuv420p","aac"))
        self.assertAlmostEqual(v["duration"],best["end"]-best["start"],delta=.2)
        self.assertGreater(report["captions"]["count"],0)
        self.assertEqual(report["captions"]["outside"],0)
        self.assertEqual(report["captions"]["overlaps"],0)
        print(json.dumps({"output":v, "export_and_review_seconds":round(time.monotonic()-t,2), "captions":report["captions"],"lufs":report["audio"]["lufs"]}),flush=True)

    def test_silent_visual_highlight_portrait(self):
        video=generate(self.folder,"silent-portrait",[(90,False,False),(45,True,False),(45,False,False)],size="180x320",audio=False)
        self.analyze(video,180,strategy="visual",target=(90,135))

    def test_fifteen_minute_mixed_highlight(self):
        video=generate(self.folder,"long-mixed",[(420,False,False),(45,True,True),(435,False,False)],size="160x90",fps=8)
        self.analyze(video,900,target=(420,465))

    def test_no_evidence_video(self):
        video=generate(self.folder,"static-silent",[(120,False,False)],audio=False)
        cuts=self.analyze(video,120)
        self.assertTrue(all(c["score"]==0 and "Candidate needs manual review" in c["reasons"] for c in cuts))

    def test_classic_voice_outputs(self):
        voices=[v for v in catalog(self.folder) if v["available"] and v["engine"] in ("Flite","eSpeak","System.Speech")]
        if not voices:self.skipTest("No classic speech engine installed")
        hashes=set()
        for v in voices:
            with self.subTest(voice=v["id"]):
                path=self.folder/(v["id"]+".wav")
                phrase="Bu bir seslendirme denemesidir." if v["language"]=="tr" else "A clear voice makes a good introduction."
                info=synthesize(phrase,path,v["id"],model_dir=self.folder)
                with wave.open(str(path),"rb") as w:
                    self.assertEqual((w.getnchannels(),w.getframerate(),w.getsampwidth()),(1,48000,2))
                    pcm=w.readframes(w.getnframes())
                self.assertGreater(info["duration"],.5)
                self.assertTrue(any(pcm))
                hashes.add(hashlib.sha256(pcm).hexdigest())
        self.assertEqual(len(hashes),len(voices))
        print(json.dumps({"distinct_real_classic_voices":len(hashes),"voices":[v["id"] for v in voices]}),flush=True)

    def test_corrupt_and_non_media(self):
        for name, data in [("empty.mp4",b""),("broken.mov",b"not a movie"),("fake.mp4",b"#EXTM3U\n#EXTINF:1,\nhttps://example.invalid/not-media.ts\n")]:
            p=self.folder/name;p.write_bytes(data)
            with self.subTest(name=name),self.assertRaises((RuntimeError,ValueError)):
                probe(p,uploaded=True)


if __name__=="__main__":
    unittest.main()
