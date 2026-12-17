import io, json, tempfile, threading, unittest, urllib.request, urllib.error
from pathlib import Path
from http.server import ThreadingHTTPServer
from unittest.mock import patch
import app
from shorts.diagnostics import require_space,RESERVE,check_system
from shorts.media import probe

class ReadinessTests(unittest.TestCase):
    def test_disk_reserve(self):
        with patch("shorts.diagnostics.storage",return_value={"free":RESERVE+10}):
            require_space(".",10)
            with self.assertRaisesRegex(ValueError,"free disk"):require_space(".",11)
    def test_real_diagnostics_and_cleanup(self):
        with tempfile.TemporaryDirectory() as d:
            report=check_system(d)
            self.assertTrue(report["ready"], report)
            self.assertTrue(any(c["label"]=="Encode and caption test" and c["status"]=="pass" for c in report["checks"]))
            self.assertFalse(list(Path(d).iterdir()))
    def test_disallowed_playlist(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"video.mp4";p.write_text("#EXTM3U\n#EXT-X-VERSION:3\n#EXTINF:1,\nhttp://127.0.0.1:1/test.ts\n#EXT-X-ENDLIST\n")
            with self.assertRaises((RuntimeError,ValueError)):probe(p,uploaded=True)
    def test_local_boundaries_and_headers(self):
        with tempfile.TemporaryDirectory() as d, patch("app.DATA",Path(d)):
            server=ThreadingHTTPServer(("127.0.0.1",0),app.Handler)
            thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
            base=f"http://127.0.0.1:{server.server_port}"
            try:
                with urllib.request.urlopen(base) as res:
                    self.assertIn("frame-ancestors 'none'",res.headers["Content-Security-Policy"])
                    self.assertEqual(res.headers["Cache-Control"],"no-store")
                    self.assertEqual(res.headers["X-Content-Type-Options"],"nosniff")
                for headers in [{"Sec-Fetch-Site":"cross-site"},{"Origin":"https://evil.invalid"},{"Host":"evil.invalid"}]:
                    req=urllib.request.Request(base+"/api/projects",headers=headers)
                    with self.assertRaises(urllib.error.HTTPError) as e:urllib.request.urlopen(req)
                    self.assertEqual(e.exception.code,403)
            finally:
                server.shutdown();server.server_close()

if __name__=="__main__":unittest.main()
