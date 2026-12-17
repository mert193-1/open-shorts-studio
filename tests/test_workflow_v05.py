import io,json,tempfile,unittest,zipfile
from pathlib import Path
from unittest.mock import patch
from shorts.caption_edit import parse_revision
from shorts.finish import write_ass,readable_pages
from shorts.media import find_highlights,run
from shorts.reframe import choose_subject
from shorts.voicepacks import import_pack,curated_catalog,download_pack

CFG={"audio":{"sample_rate":22050},"phoneme_id_map":{"a":[1]},"num_speakers":1,"language":{"code":"tr_TR"}}
def pack(path,files):
    with zipfile.ZipFile(path,"w") as z:
        for name,data in files.items():z.writestr(name,data)
    return path
class WorkflowV05(unittest.TestCase):
    def test_strict_caption_timing(self):
        cue=parse_revision("1\n00:00:00,000 --> 00:00:01,500\nOriginal caption\n",2)
        self.assertEqual(cue,[dict(start=0,end=1.5,text="Original caption")])
        for bad in ["bad text","00:00:00,000 --> 00:00:03,000\nToo late",
                    "1\n00:00:00,000 --> 00:00:01,500\nOne\n\n2\n00:00:01,000 --> 00:00:02,000\nTwo"]:
            with self.assertRaises(ValueError):parse_revision(bad,2)
        self.assertEqual(parse_revision("",2),[])
    def test_caption_placement_scale(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/"sub.ass"
            write_ass([dict(start=0,end=1,text="A cue")],p,caption_position="middle",caption_size="large")
            self.assertIn("DejaVu Sans,64,",p.read_text())
            self.assertIn("2,105,155,820,1",p.read_text())
            with self.assertRaises(ValueError):write_ass([],p,caption_position="invalid")
    def test_readable_pages_preserve_words(self):
        text=" ".join(["original"]*35)
        pages=readable_pages(text,20)
        self.assertGreater(len(pages),2)
        self.assertTrue(all(page.count(r"\N")<=1 for page in pages))
        self.assertEqual(" ".join(p.replace(r"\N"," ") for p in pages),text)
    def test_local_process_input(self):
        import sys
        self.assertEqual(run([sys.executable,"-c","import sys; sys.stdout.buffer.write(sys.stdin.buffer.read())"],input_data=b"shared test",timeout=3),b"shared test")
    def test_pack_import_and_protection(self):
        with tempfile.TemporaryDirectory() as t:
            t=Path(t);root=t/"voices"
            z=pack(t/"v.zip",{"tr_TR-local-medium.onnx":b"not a real model: import fixture only","tr_TR-local-medium.onnx.json":json.dumps(CFG)})
            self.assertEqual(import_pack(z,root),["tr_TR-local-medium"])
            self.assertTrue((root/"tr_TR-local-medium.onnx").is_file())
            with self.assertRaises(ValueError):import_pack(z,root)
            for i,contents in enumerate([{"../escape.onnx":b"x","../escape.onnx.json":b"{}"},{"missing.onnx":b"x"},{"invalid.onnx":b"x","invalid.onnx.json":b"{}"},{"voice.onnx":b"x","voice.onnx.json":json.dumps(CFG),"run.exe":b"x"}]):
                with self.assertRaises(ValueError):import_pack(pack(t/f"bad{i}.zip",contents),root)
            self.assertFalse((t/"escape.onnx").exists())
            self.assertEqual(len(list(root.iterdir())),2)
    def test_curated_download_is_explicit_and_allowlisted(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t)/"voices";choices=curated_catalog(root)
            self.assertGreaterEqual(len(choices),6)
            self.assertTrue(all(c["license_url"].endswith("/MODEL_CARD") for c in choices))
            with self.assertRaises(ValueError):download_pack(choices[0]["id"],root,False)
            with self.assertRaises(ValueError):download_pack("../../invalid",root,True)
            def local_download(args,**kwargs):
                d=Path(args[args.index("--data-dir")+1]);name=args[-1]
                (d/(name+".onnx")).write_bytes(b"fixture")
                (d/(name+".onnx.json")).write_text(json.dumps(CFG))
            with patch("importlib.util.find_spec",return_value=object()),patch("shorts.media.run",side_effect=local_download):
                self.assertEqual(download_pack(choices[0]["id"],root,True),[choices[0]["id"]])
            self.assertTrue(curated_catalog(root)[0]["installed"])
    def test_subject_motion_bias(self):
        # No actual face data or biometric identity: pure ranking test.
        still=(.3,.5,.04,0);moving=(.7,.5,.04,.85)
        self.assertEqual(choose_subject([still,moving],(.3,.5),True),moving)
        self.assertEqual(choose_subject([still,(.7,.5,.04,.05)],(.3,.5),True),still)
        self.assertIsNone(choose_subject([]))
    def test_context_review(self):
        cuts=find_highlights(45,[.05]*45,[.2]*45,[dict(start=0,end=4,text="And then we continued."),dict(start=13,end=15,text="We stopped."),dict(start=30,end=45,text="A complete thought with its own context.")],length=15,limit=3)
        self.assertTrue(any("standalone" in c["signals"] for c in cuts))
        self.assertTrue(any(c["signals"].get("flow") is not None for c in cuts))
        self.assertTrue(any("preceding context" in " ".join(c["reasons"]) or "Long transcript gap" in " ".join(c["reasons"]) for c in cuts))
