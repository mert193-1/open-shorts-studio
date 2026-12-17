import json,tempfile,unittest,zipfile
from pathlib import Path
from shorts.portable import build,restore
from shorts.projects import ProjectStore
from shorts.review import audio_metrics,caption_metrics

class ReviewTests(unittest.TestCase):
    def test_audio_nonfinite_and_trailing_pause(self):
        r=audio_metrics('[silencedetect] silence_start: 2.0\n{"input_i":"-inf","input_tp":"-inf"}',4)
        self.assertIsNone(r["lufs"]);self.assertIsNone(r["peak_dbtp"])
        self.assertEqual(r["silence"],[[2,4]])
    def test_captions(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"x.srt"
            p.write_text("1\n00:00:00,000 --> 00:00:01,000\nFirst\n\n2\n00:00:00,500 --> 00:00:01,500\n"+"x"*50+"\n")
            self.assertEqual(caption_metrics(p,1),dict(count=2,overlaps=1,outside=1,fast=1))

class PortableTests(unittest.TestCase):
    def test_roundtrip_and_corrupt_archive(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);store=ProjectStore(root/"projects");uid="a"*32
            path=root/"source.srt";path.write_text("caption")
            meta=dict(id=uid,kind="subtitle",name="source.srt",filename=path.name)
            p=store.put(dict(name="Original",snapshot=dict(subtitle=uid,fields={"topic":"Custom","timing-model":"/private/path"})),lambda _:meta,lambda _: {})
            archive=root/"project.zip"
            self.assertEqual(build(p,archive,lambda _:(path,meta)),1)
            imported=restore(archive,root/"uploads",store,lambda p,k:{})
            self.assertNotEqual(p["id"],imported["id"])
            new=imported["snapshot"]["subtitle"]
            self.assertNotEqual(new,uid);self.assertEqual((root/"uploads"/new/"source.srt").read_text(),"caption")
            self.assertNotIn("timing-model",imported["snapshot"]["fields"])
            with zipfile.ZipFile(archive) as z: manifest=z.read("manifest.json"); entry=json.loads(manifest)["media"][0]["entry"]
            broken=root/"bad.zip"
            with zipfile.ZipFile(broken,"w") as z: z.writestr("manifest.json",manifest);z.writestr(entry,"corrupt")
            before=list((root/"uploads").iterdir())
            with self.assertRaisesRegex(ValueError,"checksum"):restore(broken,root/"uploads",store,lambda p,k:{})
            self.assertEqual(before,list((root/"uploads").iterdir()))
            with zipfile.ZipFile(broken,"a") as z:z.writestr("../escape","bad")
            with self.assertRaises(ValueError):restore(broken,root/"uploads",store,lambda p,k:{})
            self.assertEqual(len(store.list()),2)
