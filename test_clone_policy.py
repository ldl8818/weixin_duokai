"""Read-only policy checks against isolated bundle fixtures."""
import plistlib
import subprocess
import tempfile
import unittest
from pathlib import Path


class PolicyTests(unittest.TestCase):
    def setUp(self):
        root = Path(__file__).resolve().parent
        (root / '.tmp').mkdir(exist_ok=True)
        self.temp = tempfile.TemporaryDirectory(dir=root / '.tmp', prefix='policy-test-')
        self.addCleanup(self.temp.cleanup)
        self.app = Path(self.temp.name) / 'Clone.app'
        self.services = self.app / 'Contents/Frameworks/Sparkle.framework/XPCServices'
        (self.services / 'Installer.xpc.disabled').mkdir(parents=True)
        self.info = self.app / 'Contents/Info.plist'
        self.data = dict(CFBundleIdentifier='com.tencent.xinWeChat.clone2',
                         SUEnableInstallerLauncherService=True,
                         SUAutomaticallyUpdate=False, SUAllowsAutomaticUpdates=False)
        self.script = root / 'configure_clone_updates.sh'

    def check(self):
        self.info.write_bytes(plistlib.dumps(self.data))
        before = self.info.read_bytes()
        result = subprocess.run(['/bin/bash', str(self.script), '--check', str(self.app)],
                                capture_output=True)
        self.assertEqual(self.info.read_bytes(), before)
        return result.returncode

    def test_disabled_installer_passes(self):
        self.assertEqual(self.check(), 0)

    def test_live_installer_fails_even_with_disabled_copy(self):
        (self.services / 'Installer.xpc').mkdir()
        self.assertNotEqual(self.check(), 0)

    def test_missing_disabled_helper_fails(self):
        (self.services / 'Installer.xpc.disabled').rmdir()
        self.assertNotEqual(self.check(), 0)

    def test_non_xpc_fallback_is_rejected(self):
        self.data['SUEnableInstallerLauncherService'] = False
        self.assertNotEqual(self.check(), 0)

    def test_main_app_is_rejected_without_modification(self):
        self.data['CFBundleIdentifier'] = 'com.tencent.xinWeChat'
        self.assertNotEqual(self.check(), 0)

    def test_enabled_download_or_install_is_rejected(self):
        for key in ('SUAutomaticallyUpdate', 'SUAllowsAutomaticUpdates'):
            with self.subTest(key=key):
                self.data[key] = True
                self.assertNotEqual(self.check(), 0)
                self.data[key] = False


if __name__ == '__main__':
    unittest.main()
