# wexin_duokai

Mac 微信多开方案 · 一键升级脚本。

在一台 Mac 上同时跑多个微信账号（默认3个，可扩展），跟随主微信一起升级。脚本保留分身身份，不修改聊天容器；应用自身的数据迁移仍需另行备份与验收。

## 文件索引

| 文件 | 用途 |
|---|---|
| [Mac多开微信.md](Mac多开微信.md) | 完整原理、SOP、故障排查、命名约定 |
| [升级分身.command](升级分身.command) | 主微信升级后，双击此脚本一键同步升级所有分身 |
| [生成三开微信App.command](生成三开微信App.command) | 安装微信2、微信3独立启动入口，并生成桌面三开入口 |
| [configure_clone_updates.sh](configure_clone_updates.sh) | 禁止分身自动下载／安装更新；升级脚本在重签前调用 |
| [clone_launchers.py](clone_launchers.py) | 生成独立图标入口，迁移已退出的分身程序并保留原身份 |
| [sync_clones.py](sync_clones.py) | 启动前版本比较、延后更新、应用替换及失败恢复 |
| [prepare_clone.py](prepare_clone.py) | 自动同步和手动升级共用的分身配置与签名 |
| [clone_health.swift](clone_health.swift) | 检查新分身完成启动并创建应用窗口；生成启动器时编译 |

## 核心原理（一句话）

macOS 把每个 App 的数据隔离在 `~/Library/Containers/<Bundle ID>/`。多开 = 克隆主微信、改 Bundle ID、重新签名。**聊天记录跟 Bundle ID 走**，与 App 文件名/位置无关。

详见 [Mac多开微信.md](Mac多开微信.md)。

## 快速开始

1. 已有主微信（App Store 装的 `WeChat.app`）
2. 下载本项目（`git clone` 或下载 zip）
3. 首次创建两个分身：在项目目录运行 `bash 升级分身.command --create-only`。该模式拒绝覆盖已有分身，不关闭主微信、不修改启动台。
4. 正常退出微信2、微信3，再双击 `生成三开微信App.command`。它把原分身本体移到 `~/Library/Application Support/WeChatClones/Runtime.noindex/`，在“应用程序”中安装中文名称、微信图标的独立启动入口，并生成桌面“微信三开.app”。正在运行的旧分身不会被移动，该分身需退出后再次生成。
5. 日常点击“应用程序”中的微信2或微信3，只检查并启动该分身；桌面“微信三开”则启动三份微信。每次检查版本、构建号和更新策略：同版本且策略有效时直接启动，主微信较新或同版本策略过时时重新构建，缺失本体则创建。
6. 如使用 Dock，将“应用程序”中的这两个入口拖入 Dock。不要固定隐藏目录中的本体或 Dock 的运行中／最近使用本体图标；它们会绕过检查。已有指向本体的别名、快捷指令也应改为 `/Applications/微信2.app` 或 `/Applications/微信3.app`。

主微信是唯一版本来源，两个分身不能独立下载安装更新。分身已运行时保持当前版本，下次完整退出后再点击入口才同步。多个图标同时启动会排队，避免丢掉第二次启动请求。

运行中的旧分身不会被关闭或替换，启动器会提示退出该分身后再打开启动器。新版先完成配置与签名验证，然后替换应用并启动；只有完成启动且持续10秒存在应用窗口，才清理旧程序。60秒内未通过则尝试退出新版、恢复并启动旧程序；若新版无法退出，保留备份，待退出分身后再次打开启动器恢复。启动窗口检查不等同于账号登录、收发和历史聊天验收。

自动升级的事务状态和临时旧程序在 `/Applications/.wechat-clone-update/`；不修改聊天容器，不降低较新分身的版本。程序回退只恢复 App，不回滚微信新版自行迁移过的聊天数据。不要同时运行手动升级命令与启动器。重新生成会将旧英文入口迁移成中文入口，不保留另一份图标；若中英文入口同时存在则停止，避免覆盖。安装新图标布局后，`--create-only` 拒绝重复创建，手动升级命令转交共用同步流程；旧的全量脚本流程仅用于尚未安装独立入口的旧布局。

启动器内嵌所需脚本和窗口检查程序，不依赖项目 `.tmp/` 或项目目录；依赖生成时找到的 Python 3 路径。安装 Python 的路径变化或更新本项目脚本后，重新生成启动器。生成步骤需要 Xcode Command Line Tools 的 `swiftc`。

回归验证：`python3 -B -m unittest -v test_sync_clones test_clone_policy test_clone_launchers`，以及 `bash -n 升级分身.command 生成三开微信App.command configure_clone_updates.sh`。

4.1.15（270100）的创建流程还需保留主程序沙盒权限，并将应用身份和应用组映射为分身 ID。脚本先重签内嵌组件，再仅向最外层主程序应用权限；不要把主程序权限与 `codesign --deep` 一起使用。创建流程使用 `python3` 的标准库处理权限文件。

分身只通过上述脚本同步主微信。旧策略的 `SUAllowsAutomaticUpdates=false` 和 `SUAutomaticallyUpdate=false` 无法拦截微信主动调用安装器；分身的服务名与原签名权限不一致时，会引发安装助手反复重试和系统应用登记膨胀。

`configure_clone_updates.sh` 将分身内的 `Sparkle.framework/XPCServices/Installer.xpc` 改名为 `Installer.xpc.disabled`，保留文件并停用服务。必须保留 `SUEnableInstallerLauncherService=true`：Sparkle 因缺少必需服务而在启动检查阶段停止；将该值设为 false 会允许另一条启动路径。两个旧开关仍保留作为辅助保护，不修改可执行文件、不放宽沙盒权限。上游入口见 [SPUUpdater.m](https://github.com/sparkle-project/Sparkle/blob/2.x/Sparkle/SPUUpdater.m)；本机4.1.15内置定制版已另做原生调用验证。

单独配置后必须重签名；日常使用完整入口。`bash configure_clone_updates.sh --check "$HOME/Library/Application Support/WeChatClones/Runtime.noindex/WeChat 2.app"` 只读检查策略。未知框架布局停止构建。失败恢复时，旧程序若仍有危险更新策略，会保留但不自动启动；分身版本高于主微信且需修复策略时，先升级主微信再同步。脚本不清理既有 LaunchServices 历史登记。分身内的检查更新功能不再承担升级，微信其他版本提示仍可能出现。

> 第一次双击 `.command` 会被 macOS Gatekeeper 拦截：**右键 → 打开 → 打开** 即可一次性放行。

## 适用环境

- macOS（已测：15.7.3 Sequoia）
- 主微信由 Mac App Store 安装到 `/Applications/WeChat.app`

## 许可

MIT
