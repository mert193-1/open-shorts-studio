import tempfile, unittest
from pathlib import Path
from unittest.mock import patch
from shorts.voices import FLITE,catalog,choose_voice,sanitize_rate
from shorts.finish import write_ass,clean,music_level
class VoiceStudioTests(unittest.TestCase):
    def test_catalog_exact_voice(self):
        with tempfile.TemporaryDirectory() as tmp, patch("shorts.voices.flite_available",return_value=("slt","awb")), patch("shorts.voices.piper_command",return_value=None):
            voices=catalog(tmp)
            self.assertEqual(sum(v["engine"]=="Flite" for v in voices),5)
            self.assertEqual(choose_voice("awb",tmp)["id"],"awb")
            with self.assertRaises(ValueError): choose_voice("rms",tmp)
            with self.assertRaises(ValueError): choose_voice("unrecognized",tmp)
    def test_voice_model_pairs_and_symlinks(self):
        with tempfile.TemporaryDirectory() as tmp, patch("shorts.voices.piper_command",return_value=["piper"]):
            root=Path(tmp);(root/"tr_TR-demo-medium.onnx").write_bytes(b"placeholder")
            self.assertFalse(any(v["engine"]=="Piper" for v in catalog(root)))
            (root/"tr_TR-demo-medium.onnx.json").write_text('{"language":{"code":"tr_TR"},"audio":{"quality":"medium"}}')
            self.assertEqual(choose_voice("piper:tr_TR-demo-medium",root)["language"],"tr_TR")
    def test_speed_and_level_validation(self):
        self.assertEqual(sanitize_rate(1.05),1.05)
        self.assertEqual(music_level(0.12),0.12)
        for value in (-1,2,float("nan")):
            with self.assertRaises(ValueError): sanitize_rate(value)
            with self.assertRaises(ValueError): music_level(value)
    def test_editorial_ass_is_literal(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"style.ass"
            write_ass([{"start":0,"end":1.5,"text":r"{\pos(0,0)} story"}],path,title="What if Earth had rings?",brand="What If Orbit",caption_style="impact",total=4)
            text=path.read_text()
            self.assertIn("Style: Caption,DejaVu Sans,68",text)
            self.assertIn("Dialogue: 1,",text)
            self.assertIn("What If Orbit",text)
            self.assertNotIn(r"{\pos(0,0)}",text)
if __name__=="__main__": unittest.main()
