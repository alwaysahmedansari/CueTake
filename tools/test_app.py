#!/usr/bin/env python3
"""Host structural, Java syntax and monotonic timing tests; requires JDK 17+."""
import hashlib
import shutil
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GEN = ROOT / 'tools' / 'build_app.py'
NS = '{http://schemas.android.com/apk/res/android}'
JAVAC = [shutil.which('javac')] if shutil.which('javac') else ['java', '-m', 'jdk.compiler/com.sun.tools.javac.Main']
PARSER = r'''
import java.io.*;
import java.util.*;
import javax.tools.*;
import com.sun.source.util.JavacTask;
public class ParseJava {
 public static void main(String[] args) throws Exception {
  JavaCompiler compiler = ToolProvider.getSystemJavaCompiler();
  if (compiler == null) throw new IllegalStateException("JDK required");
  DiagnosticCollector<JavaFileObject> dc = new DiagnosticCollector<>();
  try (StandardJavaFileManager fm = compiler.getStandardFileManager(dc, null, null)) {
   JavacTask task = (JavacTask) compiler.getTask(null, fm, dc, List.of("-proc:none"), null, fm.getJavaFileObjectsFromStrings(Arrays.asList(args)));
   for (var unit : task.parse()) { if (unit == null) throw new AssertionError("No parse tree"); }
   for (var d : dc.getDiagnostics()) if (d.getKind() == Diagnostic.Kind.ERROR) throw new AssertionError(d.toString());
  }
  System.out.println("Java syntax parsed (not Android type checking)");
 }
}
'''


def run(*args, **kwargs):
    return subprocess.run([str(x) for x in args], check=True, text=True, capture_output=True, **kwargs)


class BootstrapTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.base = Path(cls.tmp.name)
        cls.project = cls.base / 'project'
        run(sys.executable, GEN, '--output', cls.project)
        cls.java = cls.project/'app/src/main/java/com/cuetake/app'
        cls.activity = (cls.java/'MainActivity.java').read_text()

    @classmethod
    def tearDownClass(cls): cls.tmp.cleanup()

    def test_manifest_privacy_and_launchability(self):
        manifest = ET.parse(self.project/'app/src/main/AndroidManifest.xml').getroot()
        permissions = {x.attrib[NS+'name'] for x in manifest.findall('uses-permission')}
        self.assertEqual(permissions, {'android.permission.CAMERA','android.permission.RECORD_AUDIO'})
        features = {x.attrib[NS+'name']: x.attrib[NS+'required'] for x in manifest.findall('uses-feature')}
        self.assertEqual(features.get('android.hardware.camera'), 'false')
        self.assertEqual(features.get('android.hardware.camera.front'), 'true')
        app = manifest.find('application'); self.assertEqual(app.attrib[NS+'allowBackup'],'false')
        activity = app.find('activity'); self.assertEqual(activity.attrib[NS+'exported'],'true')
        self.assertEqual(activity.find('intent-filter/action').attrib[NS+'name'],'android.intent.action.MAIN')
        self.assertEqual(activity.find('intent-filter/category').attrib[NS+'name'],'android.intent.category.LAUNCHER')

    def test_source_and_recorder_are_separate(self):
        self.assertIn('PreviewView.ImplementationMode.COMPATIBLE', self.activity)
        self.assertIn('new TextureView(this)',self.activity)
        self.assertIn('p.setDataSource(this, sourceUri)',self.activity)
        self.assertIn('capture.getOutput().prepareRecording(this, options)',self.activity)
        self.assertIn('VideoCapture.withOutput(recorder)',self.activity)
        self.assertIn('bindToLifecycle(this, CameraSelector.DEFAULT_FRONT_CAMERA, preview, capture)',self.activity)
        self.assertNotIn('MediaProjection',self.activity)
        self.assertNotIn('createVirtualDisplay',self.activity)

    def test_timing_and_output_contract(self):
        for anchor in ('VideoRecordEvent.Start', 'timing.onPlaybackRequested', 'player.start()', 'MediaStore.Video.Media.RELATIVE_PATH','MediaStore.Downloads.IS_PENDING','source_start_ms','estimated_playback_request_offset_ms','reaction_duration_ms','onStop()'):
            self.assertIn(anchor,self.activity)
        self.assertIn('Quality.HD, Quality.SD',self.activity)

    def test_no_overwrites(self):
        before = (self.project/'build.gradle').read_bytes()
        p = subprocess.run([sys.executable,str(GEN),'--output',str(self.project)],capture_output=True,text=True)
        self.assertNotEqual(p.returncode,0)
        self.assertEqual(before,(self.project/'build.gradle').read_bytes())

    def test_deterministic_generation(self):
        other = self.base/'other'; run(sys.executable,GEN,'--output',other)
        def digest(p): return {str(x.relative_to(p)): hashlib.sha256(x.read_bytes()).hexdigest() for x in p.rglob('*') if x.is_file()}
        self.assertEqual(digest(self.project),digest(other))

    def test_all_java_syntax(self):
        parser = self.base/'ParseJava.java'; parser.write_text(PARSER)
        result = run('java',parser,*sorted(self.project.rglob('*.java')))
        self.assertIn('Java syntax parsed',result.stdout)

    def test_real_java_timing_logic(self):
        classes = self.base/'classes'; classes.mkdir()
        run(*JAVAC,'-d',classes,self.java/'TakeTiming.java',self.project/'host-tests/TimingTest.java')
        output = run('java','-cp',classes,'com.cuetake.app.TimingTest').stdout
        self.assertIn('Timing checks passed: 14',output)
        print(output.strip())

if __name__ == '__main__': unittest.main(verbosity=2)
