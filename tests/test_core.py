import unittest, tempfile
from pathlib import Path
from shorts.media import parse_subtitles, find_highlights, write_srt
from shorts.creator import split_script
class CoreTests(unittest.TestCase):
    def test_parse_srt(self):
        cues=parse_subtitles("1\n00:00:01,000 --> 00:00:03,500\n<b>Why?</b>\n\n2\ninvalid\n")
        self.assertEqual(cues,[{"start":1.0,"end":3.5,"text":"Why?"}])
    def test_rank_speech_and_diversity(self):
        scores=find_highlights(90,[.01]*90,[0]*15+[.1]*30+[0]*15+[.05]*30,[dict(start=15,end=30,text="Why does this happen?"),dict(start=30,end=45,text="Because this matters.")],length=15,limit=4)
        self.assertGreaterEqual(scores[0]['score'],scores[-1]['score'])
        self.assertTrue(12<=scores[0]['start']<=30)
        for i,a in enumerate(scores):
            for b in scores[:i]:
                self.assertLessEqual(max(0,min(a['end'],b['end'])-max(a['start'],b['start'])),.2*min(a['end']-a['start'],b['end']-b['start'])+.01)
    def test_short_source(self):
        a=find_highlights(6,[0]*6,[0]*6,length=30)
        self.assertEqual(a[0]['end'],6)
        self.assertEqual(a[0]['score'],0)
    def test_relative_captions(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'clip.srt'
            self.assertTrue(write_srt([dict(start=4,end=9,text="hello")],p,5,7))
            self.assertIn("00:00:00,000 --> 00:00:02,000",p.read_text())
    def test_script_preserved(self):
        raw="Imagine this. A new world. The story continues."
        self.assertEqual(" ".join(split_script(raw)),raw)
if __name__=="__main__": unittest.main()
