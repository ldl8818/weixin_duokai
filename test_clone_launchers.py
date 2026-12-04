"""Direct icon routing and preservation of the existing sandboxed application."""
import plistlib
import fcntl
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import sync_clones
from clone_launchers import (LAUNCHER_ID, clone_app, install_one, is_launcher, launcher_runner,
                             legacy_runtime_app, legacy_visible_app, runtime_app, visible_app)
from test_sync_clones import FakeMac, make_app


class LauncherTests(unittest.TestCase):
    def setUp(self):
        root = Path(__file__).parent / '.tmp'
        root.mkdir(exist_ok=True)
        self.temp = tempfile.TemporaryDirectory(dir=root, prefix='launcher-test-')
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.applications = self.root / 'Applications'
        self.applications.mkdir()
        self.visible = visible_app(self.applications, 2)
        self.runtime = runtime_app(self.applications, 2)
        self.prepared = self.root / 'candidate.app'
        self.launcher(self.prepared, 2)
        self.backend = FakeMac()

    def launcher(self, app, number):
        make_app(app, number)
        p = app / 'Contents/Info.plist'
        data = plistlib.loads(p.read_bytes())
        data['CFBundleIdentifier'] = f'{LAUNCHER_ID}{number}'
        p.write_bytes(plistlib.dumps(data))

    def install(self):
        return install_one(self.applications, 2, self.prepared, self.backend)

    def test_move_preserves_real_app_and_routes_new_icon_to_it(self):
        make_app(self.visible, 2)
        before = (self.visible / 'Contents/Info.plist').read_bytes()
        self.assertIsNone(self.install())
        self.assertEqual((self.runtime / 'Contents/Info.plist').read_bytes(), before)
        self.assertTrue(is_launcher(self.visible, 2))
        self.assertEqual(clone_app(self.applications, 2), self.runtime)

    def test_running_real_app_is_not_moved(self):
        make_app(self.visible, 2)
        self.backend.running = True
        self.assertIn('正在运行', self.install())
        self.assertFalse(self.runtime.exists())
        self.assertEqual(clone_app(self.applications, 2), self.visible)

    def test_registration_failure_restores_real_app(self):
        make_app(self.visible, 2)
        calls = []
        def register(app):
            calls.append(app)
            if len(calls) == 1:
                raise RuntimeError('registration failed')
        self.backend.register = register
        with self.assertRaisesRegex(RuntimeError, 'registration failed'):
            self.install()
        self.assertFalse(self.runtime.exists())
        self.assertFalse(is_launcher(self.visible, 2))
        self.assertTrue(self.prepared.exists())

    def test_conflicting_real_apps_are_not_overwritten(self):
        make_app(self.visible, 2)
        make_app(self.runtime, 2)
        with self.assertRaisesRegex(ValueError, '两处'):
            self.install()
        self.assertTrue(self.visible.exists())
        self.assertTrue(self.runtime.exists())

    def test_interrupted_move_can_finish_without_overwriting_runtime(self):
        make_app(self.runtime, 2)
        before = (self.runtime / 'Contents/Info.plist').read_bytes()
        self.assertIsNone(self.install())
        self.assertEqual((self.runtime / 'Contents/Info.plist').read_bytes(), before)

    def test_wrong_runtime_identity_is_rejected(self):
        make_app(self.runtime, 3)
        with self.assertRaisesRegex(ValueError, '身份'):
            self.install()
        self.assertFalse(self.visible.exists())

    def test_launcher_update_keeps_runtime_untouched(self):
        self.launcher(self.visible, 2)
        make_app(self.runtime, 2)
        before = (self.runtime / 'Contents/Info.plist').read_bytes()
        self.assertIsNone(self.install())
        self.assertEqual((self.runtime / 'Contents/Info.plist').read_bytes(), before)
        self.assertFalse((self.root / 'previous-launcher-2.app').exists())

    def test_english_launcher_migrates_to_single_chinese_entry(self):
        legacy = legacy_visible_app(self.applications, 2)
        self.launcher(legacy, 2)
        make_app(self.runtime, 2)
        before = (self.runtime / 'Contents/Info.plist').read_bytes()
        self.assertEqual(clone_app(self.applications, 2), self.runtime)
        self.assertIsNone(self.install())
        self.assertFalse(legacy.exists())
        self.assertEqual(self.visible.name, '微信2.app')
        self.assertTrue(is_launcher(self.visible, 2))
        self.assertEqual((self.runtime / 'Contents/Info.plist').read_bytes(), before)

    def test_failed_chinese_entry_install_restores_english_launcher(self):
        legacy = legacy_visible_app(self.applications, 2)
        self.launcher(legacy, 2)
        make_app(self.runtime, 2)
        self.backend.register = lambda app: (_ for _ in ()).throw(RuntimeError('registration failed'))
        with self.assertRaisesRegex(RuntimeError, 'registration failed'):
            self.install()
        self.assertTrue(is_launcher(legacy, 2))
        self.assertFalse(self.visible.exists())
        self.assertTrue(self.prepared.exists())

    def test_original_english_clone_keeps_identity_during_migration(self):
        legacy = legacy_visible_app(self.applications, 2)
        make_app(legacy, 2)
        before = (legacy / 'Contents/Info.plist').read_bytes()
        self.assertEqual(clone_app(self.applications, 2), legacy)
        self.assertIsNone(self.install())
        self.assertFalse(legacy.exists())
        self.assertEqual((self.runtime / 'Contents/Info.plist').read_bytes(), before)
        self.assertTrue(is_launcher(self.visible, 2))

    def test_conflicting_chinese_and_english_entries_are_rejected(self):
        legacy = legacy_visible_app(self.applications, 2)
        self.launcher(legacy, 2)
        self.launcher(self.visible, 2)
        with self.assertRaisesRegex(ValueError, '同时存在'):
            self.install()
        with self.assertRaisesRegex(ValueError, '同时存在'):
            clone_app(self.applications, 2)
        self.assertTrue(legacy.exists())
        self.assertTrue(self.prepared.exists())

    def test_migration_out_of_applications_preserves_real_app(self):
        self.launcher(self.visible, 2)
        legacy = legacy_runtime_app(self.applications, 2)
        make_app(legacy, 2)
        before = (legacy / 'Contents/Info.plist').read_bytes()
        self.assertEqual(clone_app(self.applications, 2), legacy)
        self.assertIsNone(self.install())
        self.assertFalse(legacy.exists())
        self.assertEqual((self.runtime / 'Contents/Info.plist').read_bytes(), before)
        self.assertNotIn(self.applications, self.runtime.parents)
        self.assertEqual(clone_app(self.applications, 2), self.runtime)

    def test_failed_migration_restores_old_runtime_path(self):
        self.launcher(self.visible, 2)
        legacy = legacy_runtime_app(self.applications, 2)
        make_app(legacy, 2)
        self.backend.register = lambda app: (_ for _ in ()).throw(RuntimeError('registration failed'))
        with self.assertRaisesRegex(RuntimeError, 'registration failed'):
            self.install()
        self.assertTrue(legacy.exists())
        self.assertFalse(self.runtime.exists())
        self.assertTrue(is_launcher(self.visible, 2))

    def test_single_clone_entry_does_not_start_main_or_other_clone(self):
        make_app(self.applications / 'WeChat.app', build='270102')
        self.launcher(self.visible, 2)
        make_app(self.runtime, 2, build='270100')
        other = visible_app(self.applications, 3)
        make_app(other, 3, build='270100')
        before = (other / 'Contents/Info.plist').read_bytes()
        launched = []
        original = self.backend.launch
        def launch(app):
            launched.append(app)
            original(app)
        self.backend.launch = launch
        with patch.object(sync_clones, 'Mac', return_value=self.backend):
            self.assertEqual(sync_clones.main(['--clone', '2'], self.applications), 0)
        self.assertEqual(launched, [self.runtime])
        self.assertEqual((other / 'Contents/Info.plist').read_bytes(), before)
        self.assertEqual(sync_clones.version(self.runtime), sync_clones.version(self.applications / 'WeChat.app'))

    def test_concurrent_icon_request_waits_and_then_launches(self):
        make_app(self.applications / 'WeChat.app')
        make_app(self.visible, 2)
        state = self.applications / '.wechat-clone-update'
        state.mkdir()
        script = '''
import sys
from pathlib import Path
import sync_clones
from test_sync_clones import FakeMac
backend = FakeMac()
sync_clones.Mac = lambda: backend
print('ready', flush=True)
assert sync_clones.main(['--clone', '2'], Path(sys.argv[1])) == 0
assert len(backend.launched) == 1
print('launched', flush=True)
'''
        with (state / 'update.lock').open('a') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            child = subprocess.Popen([sys.executable, '-B', '-c', script, str(self.applications)],
                                     cwd=Path(__file__).parent, stdout=subprocess.PIPE,
                                     stderr=subprocess.PIPE, text=True)
            try:
                self.assertEqual(child.stdout.readline().strip(), 'ready')
                with self.assertRaises(subprocess.TimeoutExpired):
                    child.wait(timeout=.2)
                fcntl.flock(lock, fcntl.LOCK_UN)
                output, errors = child.communicate(timeout=5)
                self.assertEqual(child.returncode, 0, errors)
                self.assertEqual(output.strip(), 'launched')
            finally:
                if child.poll() is None:
                    child.kill()
                    child.wait()


class LauncherRunnerTests(unittest.TestCase):
    def test_runner_uses_stable_homebrew_python_not_versioned_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            stable = Path(tmp) / 'python3'
            stable.symlink_to(sys.executable)
            with patch('clone_launchers.STABLE_PYTHON', stable):
                runner = launcher_runner(2)
        self.assertIn(f'exec {stable} -B "$SCRIPT_DIR/sync_clones.py" --clone 2', runner)
        self.assertNotIn('python@3', runner)

    def test_combined_launcher_runner_has_no_clone_argument(self):
        with tempfile.TemporaryDirectory() as tmp:
            stable = Path(tmp) / 'python3'
            stable.symlink_to(sys.executable)
            with patch('clone_launchers.STABLE_PYTHON', stable):
                runner = launcher_runner()
        self.assertTrue(runner.rstrip().endswith('"$SCRIPT_DIR/sync_clones.py"'))

    def test_runner_falls_back_to_current_python_without_homebrew(self):
        with patch('clone_launchers.STABLE_PYTHON', Path('/nonexistent/python3')):
            runner = launcher_runner(3)
        self.assertIn(f'exec {sys.executable} -B', runner)


if __name__ == '__main__':
    unittest.main()
