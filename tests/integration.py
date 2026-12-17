"""Real FFmpeg and HTTP smoke test; creates temporary source and export."""
import json, os, tempfile, threading, time, unittest, zipfile, io, urllib.request, urllib.error
from pathlib import Path
from http.server import ThreadingHTTPServer
from shorts.media import FFMPEG, run, probe
import app
from PIL import Image
from unittest.mock import patch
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
                page=urllib.request.urlopen(base).read()
                self.assertIn(b"Open Shorts Studio",page)
                self.assertNotIn(b"Earth",page)
                self.assertNotIn(b"channel-specific example",page)
                self.assertNotIn("scripts",req("/api/status"))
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
                a=job("/api/analyze",dict(source=src["id"],subtitle=sub["id"],length=15,strategy="speech",focus="happening"))
                self.assertGreater(len(a["result"]["cuts"]),0)
                self.assertEqual(a["result"]["cue_count"],1)
                self.assertIn("Transcript",a["result"]["mode"])
                self.assertTrue(a["result"]["overview"])
                thumb=a["result"]["cuts"][0]["thumbnail"]
                with Image.open(io.BytesIO(urllib.request.urlopen(base+thumb).read())) as img:
                    self.assertEqual(img.size,(320,180))
                preview=job("/api/clip-preview",dict(analysis=a["id"],start=2,end=4,layout="fit",captions=True))
                preview_info=probe(app.DATA/"jobs"/preview["id"]/"short.mp4")
                self.assertEqual((preview_info["width"],preview_info["height"]),(540,960))
                batch=job("/api/batch-export",dict(analysis=a["id"],clips=[dict(start=2,end=4,layout="crop"),dict(start=5,end=7,layout="blur",caption_style="kinetic")]))
                self.assertEqual(len(batch["result"]["clips"]),2)
                with zipfile.ZipFile(io.BytesIO(urllib.request.urlopen(base+batch["result"]["zip"]).read())) as z:
                    self.assertEqual(set(z.namelist()),{"clip-01.mp4","clip-01.srt","clip-02.mp4","clip-02.srt","manifest.json"})
                    self.assertEqual(len(json.loads(z.read("manifest.json"))["clips"]),2)
                    self.assertIsNone(z.testzip())
                for clip in batch["result"]["clips"]:
                    info=probe(app.DATA/"jobs"/batch["id"]/clip["filename"])
                    self.assertEqual((info["width"],info["height"]),(1080,1920))
                e=job("/api/export",dict(analysis=a["id"],start=2,end=5,layout="blur",captions=True,caption_style="kinetic"))
                info=probe(app.DATA/"jobs"/e["id"]/"short.mp4")
                self.assertEqual((info["width"],info["height"]),(1080,1920))
                self.assertAlmostEqual(info["duration"],3,delta=.2)
                r=urllib.request.urlopen(urllib.request.Request(base+e["result"]["url"],headers={"Range":"bytes=0-99"}));self.assertEqual(r.status,206);self.assertEqual(len(r.read()),100)
                c=job("/api/create",dict(title="Test world",script="Imagine this beautiful world.",theme="slate",quality="720",voice="slt",captions=True))
                info=probe(app.DATA/"jobs"/c["id"]/"short.mp4")
                self.assertEqual((info["width"],info["height"]),(720,1280));self.assertTrue(info["audio"]);self.assertGreater(info["duration"],1)
                image=root/"solid-user-image.jpg"
                Image.new("RGB",(360,640),"#26745b").save(image)
                asset=req("/api/upload?kind=asset&name=scene.jpg",image.read_bytes(),True)
                voice=root/"voice.wav"
                run([FFMPEG,"-y","-v","error","-f","lavfi","-i","sine=frequency=220:duration=2",voice])
                track=req("/api/upload?kind=audio&name=voice.wav",voice.read_bytes(),True)
                custom=job("/api/create",dict(title="Custom scene",script="A custom scene and audio.",theme="slate",quality="720",voice="silent",assets=[asset["id"]],voiceover=track["id"],captions=False,music=track["id"],music_volume=.10,opening=False,brand="Test Studio"))
                meta=probe(app.DATA/"jobs"/custom["id"]/"short.mp4")
                self.assertAlmostEqual(meta["duration"],2,delta=.25)
                self.assertTrue(meta["audio"])
                saved=req("/api/projects/save",dict(name="Saved original project",snapshot=dict(fields=dict(topic="My content",script="A custom scene and audio.",captions=False),assets=[asset["id"]],scenes=[dict(text="A custom scene and audio.",asset=0,seconds=0,fit="crop",offset=0)],voiceover=track["id"],music=track["id"],source=src["id"],subtitle=sub["id"],analysis=a["id"],render=custom["id"],batch=batch["id"],selected=0,queue=[dict(index=0,start=2,end=4,layout="crop")],theme="black",tab="finder")))
                self.assertEqual(saved["revision"],1)
                loaded=req("/api/projects/"+saved["id"])
                self.assertEqual(loaded["snapshot"]["assets"],[asset["id"]])
                self.assertEqual(loaded["snapshot"]["batch"],batch["id"])
                self.assertEqual(req("/api/projects")[0]["id"],saved["id"])
                self.assertEqual(req("/api/uploads/"+asset["id"])["name"],"scene.jpg")
                self.assertEqual(urllib.request.urlopen(base+"/media/uploads/"+asset["id"]).status,200)
                updated=req("/api/projects/save",dict(id=saved["id"],name="Revised",revision=1,snapshot=loaded["snapshot"]))
                self.assertEqual(updated["revision"],2)
                with self.assertRaises(urllib.error.HTTPError) as conflict:
                    req("/api/projects/save",dict(id=saved["id"],name="Stale",revision=1,snapshot=loaded["snapshot"]))
                self.assertEqual(conflict.exception.code,409)
                timeline=job("/api/create",dict(title="Project",script="First scene. Second scene.",quality="720",voice="silent",assets=[asset["id"]],timeline=[dict(text="First scene.",asset=None,seconds=1,fit="crop",offset=0),dict(text="Second scene.",asset=0,seconds=2,fit="fit",offset=0)],captions=True,caption_style="kinetic",opening=False,mastering=False))
                self.assertAlmostEqual(timeline["result"]["duration"],3,delta=.2)
                self.assertEqual(timeline["result"]["scenes"],2)
                timeline_path=app.DATA/"jobs"/timeline["id"]/"short.mp4"
                run([FFMPEG,"-y","-v","error","-ss","0.5","-i",timeline_path,"-frames:v","1",root/"blank.png"])
                with Image.open(root/"blank.png") as blank:
                    self.assertTrue(all(abs(actual-expected)<8 for actual,expected in zip(blank.getpixel((20,20)),(23,28,36))))
                pkg=job("/api/publish-kit",dict(title="A title",script="A first sentence. A second sentence.",theme="slate",language="en"))
                self.assertEqual(pkg["result"]["titles"][0],"A title")
                with Image.open(app.DATA/"jobs"/pkg["id"]/"cover.jpg") as cover: self.assertEqual(cover.size,(1080,1920))
                self.assertEqual(urllib.request.urlopen(base+pkg["result"]["cover"]).status,200)
                pkg2=job("/api/publish-kit",dict(title="A title",script="A first sentence.",render=timeline["id"],at=1.1))
                with Image.open(app.DATA/"jobs"/pkg2["id"]/"cover.jpg") as cover: self.assertEqual(cover.size,(1080,1920))
                # Real moving crop encoding with controlled detector output.
                with patch("shorts.reframe.face_path",return_value=([(0,.25,.5),(1,.75,.5)],2)):
                    face=job("/api/export",dict(analysis=a["id"],start=2,end=4,layout="face",captions=False))
                    self.assertEqual(face["result"]["face_detections"],2)
                    self.assertEqual(probe(app.DATA/"jobs"/face["id"]/"short.mp4")["width"],1080)
                # Cancellation interrupts an actual long-running FFmpeg command and leaves no partial output.
                started=threading.Event()
                def slow_render(out,*a,**kw):
                    started.set()
                    run([FFMPEG,"-y","-v","error","-re","-f","lavfi","-i","testsrc2=size=320x180:rate=15:duration=30","-c:v","libx264","-threads","1",out])
                    return dict(duration=30,scenes=1)
                with patch("app.render_short",side_effect=slow_render):
                    rid=req("/api/create",dict(title="Cancel test",script="Original words.",voice="silent"))["id"]
                    self.assertTrue(started.wait(5))
                    time.sleep(.35)
                    queued=req("/api/create",dict(title="Queued test",script="Original words.",voice="silent"))["id"]
                    self.assertEqual(req("/api/jobs/"+queued+"/cancel",{})["status"],"cancelled")
                    signal=req("/api/jobs/"+rid+"/cancel",{})
                    self.assertEqual(signal["status"],"cancelling")
                    for _ in range(50):
                        state=req("/api/jobs/"+rid)
                        if state["status"]=="cancelled": break
                        time.sleep(.1)
                    self.assertEqual(state["status"],"cancelled")
                    self.assertFalse((app.DATA/"jobs"/rid/"short.mp4").exists())
                    self.assertEqual(req("/api/jobs/"+queued)["status"],"cancelled")
                    self.assertFalse((app.DATA/"jobs"/queued/"short.mp4").exists())
                print("Verified project persistence and stale-write protection, thumbnail, 540p preview, ZIP batch export, queued and running job cancellation, neutral canvas, timeline, word-highlight export, all five voices, imported media/audio, copy and covers, face-crop encoding with mocked detection, and local-only Host check.")
            finally:
                server.shutdown();server.server_close()
if __name__=="__main__": unittest.main()
