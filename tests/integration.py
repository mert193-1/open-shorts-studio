"""Real FFmpeg and HTTP smoke test; creates temporary source and export."""
import json, os, tempfile, threading, time, unittest, urllib.request, urllib.error
from pathlib import Path
from http.server import ThreadingHTTPServer
from shorts.media import FFMPEG, run, probe
import app
class Integration(unittest.TestCase):
    def test_http_workflow(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); app.DATA=root/"data"
            (app.DATA/"uploads").mkdir(parents=True); (app.DATA/"jobs").mkdir()
            source=root/"video.mp4"
            run([FFMPEG,"-y","-v","error","-f","lavfi","-i","testsrc2=size=320x180:rate=15:duration=22","-f","lavfi","-i","sine=frequency=440:duration=22","-c:v","libx264","-threads","2","-preset","ultrafast","-c:a","aac",source])
            server=ThreadingHTTPServer(("127.0.0.1",0),app.Handler); thread=threading.Thread(target=server.serve_forever,daemon=True); thread.start(); base=f"http://127.0.0.1:{server.server_port}"
            def req(path,body=None,raw=False):
                data=body if raw else (json.dumps(body).encode() if body is not None else None)
                return json.loads(urllib.request.urlopen(urllib.request.Request(base+path,data=data),timeout=30).read())
            def job(path,body):
                id=req(path,body)["id"]
                for _ in range(240):
                    j=req("/api/jobs/"+id)
                    if j["status"]=="done": return j
                    if j["status"]=="error": self.fail(j["message"])
                    time.sleep(.5)
                self.fail("job timed out")
            try:
                self.assertIn(b"Open Shorts Studio",urllib.request.urlopen(base).read())
                voices=req("/api/voices")
                flite=[v for v in voices if v["engine"]=="Flite" and v["available"]]
                self.assertEqual(len(flite),5)
                for selected in flite:
                    v=job("/api/voice-preview",dict(voice=selected["id"],rate=1.05,text="A new story in a new world."))
                    self.assertEqual(v["result"]["voice"],selected["name"])
                    self.assertTrue(probe(app.DATA/"jobs"/v["id"]/"voice-preview.wav")["audio"])
                # A local DNS-rebinding style Host must not access the interface.
                try:
                    urllib.request.urlopen(urllib.request.Request(base+"/api/status",headers={"Host":"evil.invalid"}))
                    self.fail("untrusted host accepted")
                except urllib.error.HTTPError as ex:
                    self.assertEqual(ex.code,403)
                src=req("/api/upload?kind=video&name=video.mp4",source.read_bytes(),True)
                sub=req("/api/upload?kind=subtitle&name=sub.srt",b"1\n00:00:02,000 --> 00:00:15,000\nWhy is this happening?\n",True)
                a=job("/api/analyze",dict(source=src["id"],subtitle=sub["id"],length=15))
                self.assertGreater(len(a["result"]["cuts"]),0)
                self.assertEqual(a["result"]["cue_count"],1)
                self.assertIn("Transcript",a["result"]["mode"])
                e=job("/api/export",dict(analysis=a["id"],start=2,end=5,layout="blur",captions=True))
                info=probe(app.DATA/"jobs"/e["id"]/"short.mp4")
                self.assertEqual((info["width"],info["height"]),(1080,1920))
                self.assertAlmostEqual(info["duration"],3,delta=.2)
                r=urllib.request.urlopen(urllib.request.Request(base+e["result"]["url"],headers={"Range":"bytes=0-99"}));self.assertEqual(r.status,206);self.assertEqual(len(r.read()),100)
                c=job("/api/create",dict(title="Test world",script="Imagine this beautiful world.",theme="cosmic",quality="720",voice="slt",captions=True))
                info=probe(app.DATA/"jobs"/c["id"]/"short.mp4")
                self.assertEqual((info["width"],info["height"]),(720,1280));self.assertTrue(info["audio"]);self.assertGreater(info["duration"],1)
                image=Path(__file__).resolve().parents[1]/"web/assets/arctic.jpg"
                asset=req("/api/upload?kind=asset&name=scene.jpg",image.read_bytes(),True)
                voice=root/"voice.wav"
                run([FFMPEG,"-y","-v","error","-f","lavfi","-i","sine=frequency=220:duration=2",voice])
                track=req("/api/upload?kind=audio&name=voice.wav",voice.read_bytes(),True)
                custom=job("/api/create",dict(title="Custom scene",script="A custom scene and audio.",theme="cosmic",quality="720",voice="silent",assets=[asset["id"]],voiceover=track["id"],captions=False,music=track["id"],music_volume=.10,opening=False,brand="Test Studio"))
                meta=probe(app.DATA/"jobs"/custom["id"]/"short.mp4")
                self.assertAlmostEqual(meta["duration"],2,delta=.25)
                self.assertTrue(meta["audio"])
                print("All 5 Flite previews, analysis, 1080p export, local-only Host check, narrated 720p and mixed custom audio verified.")
            finally:
                server.shutdown();server.server_close()
if __name__=="__main__": unittest.main()
