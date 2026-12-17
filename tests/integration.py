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
                # Import a structurally valid mock model pair without pretending to execute neural inference.
                model_zip=io.BytesIO()
                with zipfile.ZipFile(model_zip,"w") as z:
                    z.writestr("tr_TR-fixture-medium.onnx",b"structural test fixture, not an ONNX model")
                    z.writestr("tr_TR-fixture-medium.onnx.json",json.dumps({"language":{"code":"tr_TR"},"audio":{"sample_rate":22050},"phoneme_id_map":{"a":[1]},"num_speakers":1}))
                imported=req("/api/voices/import",model_zip.getvalue(),True)
                self.assertEqual(imported["models"],["tr_TR-fixture-medium"])
                self.assertTrue(any(v["id"]=="piper:tr_TR-fixture-medium" for v in req("/api/voices")))
                self.assertGreaterEqual(len(req("/api/voices/catalog")["models"]),6)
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
                range_srt=req("/api/analysis/"+a["id"]+"/captions?start=2&end=4")["srt"]
                self.assertIn("00:00:00,000 --> 00:00:02,000",range_srt)
                override="1\n00:00:00,100 --> 00:00:01,500\nEdited clip subtitle\n"
                batch=job("/api/batch-export",dict(analysis=a["id"],clips=[dict(start=2,end=4,layout="crop",caption_override=override),dict(start=5,end=7,layout="blur",caption_style="kinetic")]))
                self.assertEqual(len(batch["result"]["clips"]),2)
                with zipfile.ZipFile(io.BytesIO(urllib.request.urlopen(base+batch["result"]["zip"]).read())) as z:
                    self.assertEqual(set(z.namelist()),{"clip-01.mp4","clip-01.srt","clip-02.mp4","clip-02.srt","manifest.json"})
                    self.assertEqual(len(json.loads(z.read("manifest.json"))["clips"]),2)
                    self.assertIsNone(z.testzip())
                    self.assertIn("Edited clip subtitle",z.read("clip-01.srt").decode())
                    self.assertTrue(json.loads(z.read("manifest.json"))["clips"][0]["caption_revised"])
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
                saved=req("/api/projects/save",dict(name="Saved original project",snapshot=dict(fields=dict(topic="My content",script="A custom scene and audio.",captions=False),assets=[asset["id"]],scenes=[dict(text="A custom scene and audio.",asset=0,seconds=0,fit="crop",offset=0)],voiceover=track["id"],music=track["id"],source=src["id"],subtitle=sub["id"],analysis=a["id"],render=custom["id"],batch=batch["id"],selected=0,queue=[dict(index=0,start=2,end=4,layout="crop",caption_override=override)],clip_drafts=[dict(index=0,start=2,end=4,text=override)],theme="black",tab="finder")))
                self.assertEqual(saved["revision"],1)
                loaded=req("/api/projects/"+saved["id"])
                self.assertEqual(loaded["snapshot"]["assets"],[asset["id"]])
                self.assertEqual(loaded["snapshot"]["batch"],batch["id"])
                self.assertEqual(loaded["snapshot"]["clip_drafts"][0]["text"],override)
                self.assertEqual(loaded["snapshot"]["queue"][0]["caption_override"],override)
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
                # Actual dip transition with constant-duration scenes, then a caption-only revision.
                transition=job("/api/create",dict(title="Cut review",script="First section. Second section.",quality="720",voice="silent",assets=[asset["id"]],timeline=[dict(text="First section.",asset=0,seconds=1.2),dict(text="Second section.",asset=0,seconds=1.2)],transition="dip",captions=False,mastering=False))
                tr_folder=app.DATA/"jobs"/transition["id"]; self.assertTrue((tr_folder/"clean-master.mp4").is_file())
                self.assertAlmostEqual(transition["result"]["duration"],2.4,delta=.2)
                for at,filename in [(.45,"before.png"),(1.17,"dip.png")]:
                    run([FFMPEG,"-y","-v","error","-ss",str(at),"-i",tr_folder/"short.mp4","-frames:v","1",root/filename])
                with Image.open(root/"before.png") as before,Image.open(root/"dip.png") as dip:
                    self.assertGreater(sum(before.getpixel((20,20))),sum(dip.getpixel((20,20)))+70)
                revised=job("/api/caption-revise",dict(render=transition["id"],srt="1\n00:00:00,200 --> 00:00:01,700\nCorrected wording\n",caption_style="impact",caption_position="middle",caption_size="large"))
                revised_folder=app.DATA/"jobs"/revised["id"]
                self.assertEqual(revised["result"]["master_id"],transition["id"])
                self.assertIn("Corrected wording",(revised_folder/"short.srt").read_text())
                self.assertAlmostEqual(revised["result"]["duration"],transition["result"]["duration"],delta=.1)
                # Encoded audio packets must be identical after subtitle-only revision.
                def ahash(p):
                    return run([FFMPEG,"-v","error","-i",p,"-map","0:a:0","-c","copy","-f","hash","-"])
                self.assertEqual(ahash(tr_folder/"clean-master.mp4"),ahash(revised_folder/"short.mp4"))
                revised_project=req("/api/projects/save",dict(name="Caption project",snapshot=dict(render=revised["id"],fields={"caption-draft":"1\n00:00:00,200 --> 00:00:01,700\nCorrected wording"})))
                self.assertEqual(revised_project["snapshot"]["render"],revised["id"])
                pkg=job("/api/publish-kit",dict(title="A title",script="A first sentence. A second sentence.",theme="slate",language="en"))
                self.assertEqual(pkg["result"]["titles"][0],"A title")
                with Image.open(app.DATA/"jobs"/pkg["id"]/"cover.jpg") as cover: self.assertEqual(cover.size,(1080,1920))
                self.assertEqual(urllib.request.urlopen(base+pkg["result"]["cover"]).status,200)
                pkg2=job("/api/publish-kit",dict(title="A title",script="A first sentence.",render=timeline["id"],at=1.1))
                with Image.open(app.DATA/"jobs"/pkg2["id"]/"cover.jpg") as cover: self.assertEqual(cover.size,(1080,1920))
                # A real output QC audit and delivery, plus editable project round trip.
                review=job("/api/review",dict(job=batch["id"],index=1))
                report=review["result"]["report"]
                self.assertEqual((report["video"]["width"],report["video"]["height"]),(1080,1920))
                self.assertEqual(report["captions"]["count"],1)
                self.assertIsInstance(report["audio"]["lufs"],(float,int))
                self.assertEqual(report["video"]["codec"],"h264")
                with zipfile.ZipFile(io.BytesIO(urllib.request.urlopen(base+review["result"]["zip"]).read())) as z:
                    self.assertEqual(set(z.namelist()),{"short.mp4","short.srt","review.json"})
                    self.assertEqual(z.read("short.mp4"),(app.DATA/"jobs"/batch["id"]/"clip-01.mp4").read_bytes())
                    self.assertEqual(json.loads(z.read("review.json")),report)
                package=job("/api/project-package",dict(project=saved["id"]))
                self.assertEqual(package["result"]["media_count"],4)
                package_bytes=urllib.request.urlopen(base+package["result"]["zip"]).read()
                restored=req("/api/projects/import",package_bytes,True)
                self.assertNotEqual(restored["id"],saved["id"])
                self.assertEqual(restored["snapshot"]["fields"]["topic"],"My content")
                self.assertIsNone(restored["snapshot"]["analysis"])
                self.assertEqual(restored["snapshot"]["queue"],[])
                self.assertEqual(restored["snapshot"]["voiceover"],restored["snapshot"]["music"])
                self.assertNotEqual(restored["snapshot"]["source"],src["id"])
                self.assertEqual(urllib.request.urlopen(base+"/media/uploads/"+restored["snapshot"]["source"]).read(),source.read_bytes())
                self.assertEqual(req("/api/projects/"+saved["id"])["revision"],2)
                # Real moving crop encoding with controlled detector output.
                with patch("shorts.reframe.face_path",return_value=([(0,.25,.5),(1,.75,.5)],2)):
                    face=job("/api/export",dict(analysis=a["id"],start=2,end=4,layout="face",captions=False))
                    self.assertEqual(face["result"]["face_detections"],2)
                    self.assertEqual(probe(app.DATA/"jobs"/face["id"]/"short.mp4")["width"],1080)
                    speaker=job("/api/clip-preview",dict(analysis=a["id"],start=2,end=4,layout="speaker",captions=False))
                    self.assertEqual(speaker["result"]["face_detections"],2)
                    self.assertEqual(speaker["result"]["layout"],"speaker")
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
                print("Verified project persistence, caption-draft restoration, corrected clip captions in batch ZIP, safe structural voice-pack import, real transitions, caption-only revisions with identical audio packets, 540p preview, job cancellation, all five classic voices, media/audio imports, covers, mocked face/subject crop encoding and local Host checks.")
            finally:
                server.shutdown();server.server_close()
if __name__=="__main__": unittest.main()
