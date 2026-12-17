import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from shorts import speechpacks as sp
from install_windows import ai_setup

class SpeechModelTests(unittest.TestCase):
    def setUp(self):
        d=tempfile.TemporaryDirectory();self.addCleanup(d.cleanup);self.root=Path(d.name)
    def test_allowlist_consent_and_resolution(self):
        self.assertEqual([m["id"] for m in sp.catalog(self.root)],["tiny","base","small"])
        for consent in (False,None,"yes",1):
            with self.assertRaisesRegex(ValueError,"license"):sp.download_model("tiny",self.root,consent)
        with self.assertRaisesRegex(ValueError,"catalog"):sp.download_model("../escape",self.root,True)
        with self.assertRaises(ValueError):sp.resolve_model("managed:../escape",self.root)
        self.assertEqual(sp.resolve_model("/custom/model",self.root),"/custom/model")
    @patch("shorts.speechpacks.importlib.util.find_spec",return_value=True)
    @patch("shorts.speechpacks.require_space")
    @patch("shorts.speechpacks.files_for",return_value={"model.bin":3,"config.json":2})
    def test_publish_and_no_overwrite(self,*_):
        def run(args,**kwargs):
            if "snapshot_download" in args[2]:
                stage=Path(args[5]);(stage/"model.bin").write_bytes(b"abc");(stage/"config.json").write_bytes(b"{}")
        with patch("shorts.speechpacks.run",side_effect=run):
            r=sp.download_model("tiny",self.root,True)
            self.assertEqual(r["reference"],"managed:tiny");self.assertTrue(sp.ready(self.root,"tiny"))
            self.assertEqual(sp.resolve_model("managed:tiny",self.root),str((self.root/"tiny").resolve()))
            with self.assertRaisesRegex(ValueError,"already exists"):sp.download_model("tiny",self.root,True)
    @patch("shorts.speechpacks.importlib.util.find_spec",return_value=True)
    @patch("shorts.speechpacks.require_space")
    @patch("shorts.speechpacks.files_for",return_value={"model.bin":3})
    @patch("shorts.speechpacks.run",return_value=None)
    def test_partial_download_cleanup(self,*_):
        with self.assertRaisesRegex(ValueError,"incomplete"):sp.download_model("tiny",self.root,True)
        self.assertEqual(list(self.root.iterdir()),[])
    def test_ai_setup_isolated(self):
        s=ai_setup("0.9.0-12345678")
        self.assertIn(r'versions\0.9.0-12345678',s)
        self.assertIn(r'.venv\Scripts\python.exe',s)
        self.assertIn("app.py --check",s)
        with self.assertRaises(ValueError):ai_setup("../other")
