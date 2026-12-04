"""Visible launchers keep the sandboxed WeChat bundles and their identities intact."""
import plistlib
import shutil
import sys
import tempfile
from pathlib import Path

from prepare_clone import run

ROOT = Path(__file__).resolve().parent
LAUNCHER_ID = 'local.wechat.clone-launcher'
# Stable Homebrew link: sys.executable is python@3.x/bin/python3.x and breaks
# the launcher once Homebrew moves to another minor version.
STABLE_PYTHON = Path('/opt/homebrew/bin/python3')


def launcher_runner(number=None):
    import shlex
    python = STABLE_PYTHON if STABLE_PYTHON.exists() else Path(sys.executable)
    runner = '#!/bin/bash\nset -euo pipefail\nSCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"\n'
    runner += f'exec {shlex.quote(str(python))} -B "$SCRIPT_DIR/sync_clones.py"'
    runner += '' if number is None else f' --clone {number}'
    return runner + '\n'


def read_info(app):
    return plistlib.loads((app / 'Contents/Info.plist').read_bytes())


def visible_app(applications, number):
    return applications / f'微信{number}.app'


def legacy_visible_app(applications, number):
    return applications / f'WeChat {number}.app'


def existing_visible_app(applications, number):
    visible = visible_app(applications, number)
    legacy = legacy_visible_app(applications, number)
    if visible.exists() and legacy.exists():
        raise ValueError('中文和英文入口同时存在，拒绝猜测覆盖。')
    return legacy if legacy.exists() else visible


def runtime_app(applications, number):
    home = Path.home() if applications == Path('/Applications') else applications.parent
    return home / 'Library/Application Support/WeChatClones/Runtime.noindex' / f'WeChat {number}.app'


def legacy_runtime_app(applications, number):
    return applications / '.wechat-clone-runtime' / f'WeChat {number}.app'


def is_launcher(app, number):
    return app.exists() and read_info(app).get('CFBundleIdentifier') == f'{LAUNCHER_ID}{number}'


def clone_app(applications, number):
    visible = existing_visible_app(applications, number)
    if not is_launcher(visible, number):
        return visible
    runtime = runtime_app(applications, number)
    legacy = legacy_runtime_app(applications, number)
    return legacy if not runtime.exists() and legacy.exists() else runtime


def build_launcher(target, main, number=None):
    label = '微信三开' if number is None else f'微信{number}'
    script = '''try
    set runner to POSIX path of (path to resource "run.sh")
    do shell script "/bin/bash " & quoted form of runner
on error errMsg
    display dialog errMsg buttons {"好"} default button "好" with title "%s" with icon caution
end try
''' % label
    run('/usr/bin/osacompile', '-o', target, '-e', script)
    resources = target / 'Contents/Resources'
    for name in ('sync_clones.py', 'prepare_clone.py', 'configure_clone_updates.sh', 'clone_launchers.py'):
        shutil.copy2(ROOT / name, resources / name)
    # Use a fixed interpreter path; Finder does not inherit the terminal PATH.
    (resources / 'run.sh').write_text(launcher_runner(number))
    probe = ROOT / 'clone_health'
    if probe.exists():
        shutil.copy2(probe, resources / 'clone_health')
    else:
        run('/usr/bin/xcrun', 'swiftc', ROOT / 'clone_health.swift', '-o', resources / 'clone_health')
    shutil.copy2(main / 'Contents/Resources/AppIcon.icns', resources / 'WeChatIcon.icns')
    data = read_info(target)
    # Modern osacompile includes a named asset icon, which overrides the ICNS file.
    data.pop('CFBundleIconName', None)
    data.update(CFBundleIdentifier=f'{LAUNCHER_ID}{number}' if number else f'{LAUNCHER_ID}.all',
                CFBundleName=label, CFBundleDisplayName=label, LSUIElement=True,
                CFBundleIconFile='WeChatIcon.icns')
    (target / 'Contents/Info.plist').write_bytes(plistlib.dumps(data))
    run('/usr/bin/codesign', '--force', '--sign', '-', resources / 'clone_health')
    run('/usr/bin/codesign', '--force', '--sign', '-', target)
    run('/usr/bin/codesign', '--verify', '--deep', '--strict', target)


def install_one(applications, number, prepared, backend):
    legacy = legacy_runtime_app(applications, number)
    runtime = runtime_app(applications, number)
    moved = False
    visible = existing_visible_app(applications, number)
    if is_launcher(visible, number) and legacy.exists():
        if runtime.exists():
            raise ValueError('两处均有分身本体，拒绝猜测覆盖。')
        if read_info(legacy).get('CFBundleIdentifier') != f'com.tencent.xinWeChat.clone{number}':
            raise ValueError('旧路径分身身份不匹配。')
        if backend.processes(legacy):
            return f'微信{number}正在运行，退出后再迁移本体并更新入口。'
        runtime.parent.mkdir(parents=True, exist_ok=True)
        legacy.rename(runtime)
        moved = True
    try:
        result = _install_one(applications, number, prepared, backend)
        if result and moved:
            runtime.rename(legacy)
        return result
    except Exception:
        if moved:
            runtime.rename(legacy)
        raise


def _install_one(applications, number, prepared, backend):
    """Move only a stopped genuine app; roll back the move if installation fails."""
    visible = visible_app(applications, number)
    source = existing_visible_app(applications, number)
    runtime = runtime_app(applications, number)
    expected = f'com.tencent.xinWeChat.clone{number}'
    if not is_launcher(prepared, number):
        raise ValueError('待安装的启动入口身份不匹配。')
    if runtime.exists() and read_info(runtime).get('CFBundleIdentifier') != expected:
        raise ValueError('分身本体身份不匹配。')
    if is_launcher(source, number):
        if backend.processes(source):
            return f'微信{number}启动检查正在运行，稍后重试。'
        backup = prepared.parent / f'previous-launcher-{number}.app'
        if backup.exists():
            raise ValueError('存在未处理的启动入口备份，停止覆盖。')
        source.rename(backup)
        try:
            prepared.rename(visible)
            backend.register(visible)
        except Exception:
            if visible.exists():
                visible.rename(prepared)
            backup.rename(source)
            backend.register(source)
            raise
        shutil.rmtree(backup)
        return None
    if source.exists() and read_info(source).get('CFBundleIdentifier') != expected:
        raise ValueError('分身身份不匹配，拒绝移动。')
    if source.exists() and runtime.exists():
        raise ValueError('两处均有分身本体，拒绝猜测覆盖。')
    if backend.processes(source) or backend.processes(runtime):
        return f'微信{number}正在运行，未更换图标入口；正常退出后重新生成启动器。'
    runtime.parent.mkdir(parents=True, exist_ok=True)
    moved = False
    if source.exists():
        source.rename(runtime)
        moved = True
    try:
        prepared.rename(visible)
        if runtime.exists():
            backend.register(runtime)
        backend.register(visible)
    except Exception:
        if visible.exists():
            visible.rename(prepared)
        if moved:
            runtime.rename(source)
            backend.register(source)
        raise
    return None


def install_launchers():
    from sync_clones import Mac
    import fcntl
    applications = Path('/Applications')
    main = applications / 'WeChat.app'
    state = applications / '.wechat-clone-update'
    state.mkdir(exist_ok=True)
    with (state / 'update.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        temp = Path(tempfile.mkdtemp(prefix='launcher-build-', dir=state))
        try:
            candidates = {}
            for number in (2, 3, None):
                app = temp / ('微信三开.app' if number is None else f'微信{number}.app')
                build_launcher(app, main, number)
                candidates[number] = app
            backend = Mac()
            for number in (2, 3):
                message = install_one(applications, number, candidates[number], backend)
                print(message or f'微信{number}图标入口已安装，启动前自动同步主微信。')
            desktop = Path.home() / 'Desktop/微信三开.app'
            previous = temp / 'previous-desktop.app'
            if desktop.exists():
                desktop.rename(previous)
            try:
                candidates[None].rename(desktop)
                backend.register(desktop)
            except Exception:
                if desktop.exists():
                    desktop.rename(candidates[None])
                if previous.exists():
                    previous.rename(desktop)
                raise
            print('桌面微信三开入口已更新。')
        except Exception as error:
            # Preserve rollback artifacts even if the filesystem fails during restoration.
            raise RuntimeError(f'{error}\n本次准备目录已保留：{temp}') from error
        else:
            shutil.rmtree(temp)


if __name__ == '__main__':
    try:
        install_launchers()
    except Exception as error:
        sys.exit(str(error))
