import tempfile,unittest,time
from pathlib import Path
from shorts.projects import ProjectStore,Conflict,normalize_snapshot
from shorts.media import covered_time,signal_overview,find_highlights

A="a"*32;V="b"*32;X="c"*32;J="d"*32
media={A:{"kind":"asset"},V:{"kind":"video"},X:{"kind":"audio"}}
jobs={J:{"kind":"analyze","status":"done","result":{"source":V,"info":{"duration":120},"cuts":[{"start":10,"end":30}]}}}
def snapshot():
    return dict(fields={"topic":"My own project","script":"Original words","captions":True},theme="paper",assets=[A],scenes=[dict(text="Original words",asset=0,fit="fit",seconds=3,offset=0)],voiceover=X,source=V,analysis=J,selected=0,queue=[dict(index=0,start=10,end=30,layout="crop",caption_style="kinetic",captions=True)])

class ProjectsTests(unittest.TestCase):
    def test_create_reopen_and_update(self):
        with tempfile.TemporaryDirectory() as tmp:
            store=ProjectStore(tmp)
            one=store.put(dict(name="My project",snapshot=snapshot()),media.__getitem__,jobs.__getitem__)
            read=ProjectStore(tmp).get(one["id"])
            self.assertEqual(read["snapshot"]["scenes"][0]["asset"],0)
            self.assertEqual(read["snapshot"]["queue"][0]["caption_style"],"kinetic")
            second=store.put(dict(name="Revised",id=one["id"],revision=1,snapshot=snapshot()),media.__getitem__,jobs.__getitem__)
            self.assertEqual(second["revision"],2)
            self.assertEqual(store.list()[0]["name"],"Revised")
            with self.assertRaises(Conflict):
                store.put(dict(name="Stale",id=one["id"],revision=1,snapshot=snapshot()),media.__getitem__,jobs.__getitem__)
            self.assertEqual(store.get(one["id"])["name"],"Revised")
    def test_refs_and_bounds(self):
        for change in ({"voiceover":A},{"source":A},{"assets":["../../bad"]},{"selected":1},{"theme":"invalid"},{"queue":[{"index":0,"start":10,"end":500}]},{"scenes":[{"text":"Text","asset":3}]},{"fields":{"script":"x"*2401}}):
            bad=snapshot();bad.update(change)
            with self.assertRaises((ValueError,KeyError,TypeError)):normalize_snapshot(bad,media.__getitem__,jobs.__getitem__)
    def test_overlap_union(self):
        cues=[dict(start=0,end=8),dict(start=4,end=12),dict(start=14,end=17)]
        self.assertEqual(covered_time(cues,0,15),13)
    def test_overview(self):
        values=signal_overview([0,.5,1],[.1,.2,.3],limit=2)
        self.assertEqual(len(values),2)
        self.assertEqual(values[-1]["audio"],100)
        self.assertEqual(values[-1]["visual"],100)
        self.assertEqual(signal_overview([],[]),[])
    def test_ranking_transcript_overlap(self):
        cues=[dict(start=0,end=5,text="Why?"),dict(start=1,end=3,text="A thought."),dict(start=40,end=55,text="Relevant point.")]
        cuts=find_highlights(60,[.1]*60,[.1]*60,cues,length=15,limit=8,strategy="speech")
        self.assertTrue(cuts)
        self.assertTrue(all(0<=c["start"]<c["end"]<=60 and 0<=c["score"]<=100 for c in cuts))
if __name__=="__main__":unittest.main()
