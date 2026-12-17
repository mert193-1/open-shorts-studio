import json,shutil,subprocess,tempfile,unittest
from pathlib import Path
from install_windows import ROOT,PRODUCT,ROOT_MARKER,payload,write_manifest,verify_payload,install,launcher,uninstaller
from shorts.instance import workspace_lock,WorkspaceBusy

class WindowsPackageTests(unittest.TestCase):
    def fixture(self,folder):
        folder.mkdir()
        for p in payload(ROOT):
            target=folder/p;target.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(ROOT/p,target)
        write_manifest(folder)
        return folder
    def test_manifest_and_tamper(self):
        with tempfile.TemporaryDirectory() as tmp:
            source=self.fixture(Path(tmp)/"source");self.assertIn(Path("web/index.html"),verify_payload(source))
            (source/"web/index.html").write_text("modified",encoding="utf-8")
            with self.assertRaisesRegex(ValueError,"manifest"):verify_payload(source)
    def test_install_upgrade_and_failure_rollback(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp);source=self.fixture(folder/"source");root=folder/"user"/"OpenShortsStudio"
            commands=[];shortcuts=[]
            def runner(args,**kw):
                args=list(map(str,args));commands.append(args)
                self.assertEqual(kw["env"]["SHORTS_STUDIO_DATA"],str((root/"data").resolve()))
                # Simulate subprocess success without claiming Windows executes here.
                if "--check" in args:self.assertTrue(Path(args[1]).is_file())
            v1=install(source,root,runner=runner,create_shortcut=lambda *a:shortcuts.append(a))
            self.assertTrue((v1/"app.py").exists());self.assertEqual(len(shortcuts),1)
            initial_launcher=(root/"Launch_Studio.cmd").read_text()
            data=root/"data"/"saved.json";data.write_text("do not overwrite")
            v2=install(source,root,runner=runner,create_shortcut=None)
            self.assertNotEqual(v1,v2);self.assertTrue(v1.exists());self.assertEqual(data.read_text(),"do not overwrite")
            self.assertNotEqual((root/"Launch_Studio.cmd").read_text(),initial_launcher)
            previous=(root/"Launch_Studio.cmd").read_bytes()
            def failure(args,**kw):
                if "--check" in args:raise subprocess.CalledProcessError(1,args)
            with self.assertRaises(subprocess.CalledProcessError):install(source,root,runner=failure,create_shortcut=None)
            self.assertEqual((root/"Launch_Studio.cmd").read_bytes(),previous)
            self.assertEqual(len(list((root/"versions").iterdir())),2)
            self.assertEqual(data.read_text(),"do not overwrite")
    def test_unrelated_directory_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/"other";root.mkdir();(root/"keep.txt").write_text("keep")
            src=self.fixture(Path(tmp)/"source")
            with self.assertRaisesRegex(ValueError,"unrelated"):install(src,root,runner=lambda *a,**kw:None)
            self.assertEqual((root/"keep.txt").read_text(),"keep")
    def test_launcher_and_uninstall(self):
        self.assertIn('SHORTS_STUDIO_DATA=%~dp0data',launcher("0.8.0-abcd1234"))
        with self.assertRaises(ValueError):launcher("../evil")
        self.assertIn('data" will be kept',uninstaller())
        self.assertNotIn("Remove-Item -LiteralPath (Join-Path $root 'data')",uninstaller())
    def test_workspace_lock(self):
        with tempfile.TemporaryDirectory() as tmp:
            with workspace_lock(tmp):
                with self.assertRaises(WorkspaceBusy):
                    with workspace_lock(tmp):pass
            with workspace_lock(tmp):pass
