#!/usr/bin/env bash
# Only configure a clone; the caller must re-sign the modified bundle.
set -euo pipefail

check_only=0
if [ "${1:-}" = --check ]; then check_only=1; shift; fi
if [ "$#" -ne 1 ]; then
  echo "用法：bash configure_clone_updates.sh [--check] '/Applications/WeChat 2.app'" >&2
  exit 2
fi

app="$1"
info="$app/Contents/Info.plist"
pb=/usr/libexec/PlistBuddy
bundle_id=$("$pb" -c 'Print :CFBundleIdentifier' "$info")
if [[ ! "$bundle_id" =~ ^com\.tencent\.xinWeChat\.clone([2-9]|[1-9][0-9]+)$ ]]; then
  echo "拒绝修改：目标不是有效的微信分身。" >&2
  exit 2
fi

# Fail closed before Sparkle can create/register an Updater.app. Keep the XPC
# requirement enabled: disabling the flag permits the non-XPC launch fallback.
# Preserve the helper under a non-service name; never patch executable code.
services="$app/Contents/Frameworks/Sparkle.framework/XPCServices"
helper="$services/Installer.xpc"
disabled="$services/Installer.xpc.disabled"
if [ "$check_only" -eq 1 ]; then
  if [ -e "$helper" ] || [ ! -d "$disabled" ]; then exit 1; fi
  [ "$("$pb" -c 'Print :SUEnableInstallerLauncherService' "$info")" = true ]
  for key in SUAutomaticallyUpdate SUAllowsAutomaticUpdates; do
    [ "$("$pb" -c "Print :$key" "$info")" = false ]
  done
  exit 0
fi
[ -d "$services" ] || { echo '未知 Sparkle 布局，停止配置。' >&2; exit 2; }
if [ -d "$helper" ] && [ ! -e "$disabled" ]; then
  mv "$helper" "$disabled"
fi
[ ! -e "$helper" ] && [ -d "$disabled" ] || { echo '安装服务状态异常，停止配置。' >&2; exit 2; }
"$pb" -c 'Set :SUEnableInstallerLauncherService true' "$info"

# Retain these as defense in depth; WeChat's direct updater calls bypass them.
for key in SUAutomaticallyUpdate SUAllowsAutomaticUpdates; do
  if "$pb" -c "Print :$key" "$info" >/dev/null 2>&1; then
    "$pb" -c "Set :$key false" "$info"
  else
    "$pb" -c "Add :$key bool false" "$info"
  fi
  /usr/bin/defaults write "$bundle_id" "$key" -bool false
  [ "$("$pb" -c "Print :$key" "$info")" = false ]
  [ "$(/usr/bin/defaults read "$bundle_id" "$key")" = 0 ]
done
printf '%s：已停用内置安装服务，更新仅通过主微信同步。\n' "$bundle_id"
