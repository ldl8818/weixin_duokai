# wexin_duokai

Mac 微信多开方案与一键同步升级脚本：在一台 Mac 上同时运行主微信与多个独立账号分身（默认 3 开，可扩展），跟随 Mac App Store 主微信同步升级。脚本保留分身身份且不修改聊天容器；微信自身的数据迁移仍需另行备份与验收。

> 完整原理、手工 SOP 与故障排查见 [Mac多开微信.md](Mac多开微信.md)，Agent 维护约束见 [AGENTS.md](AGENTS.md)，当前进度见 [ROADMAP.md](ROADMAP.md)。

## 文件索引

| 文件 | 用途 |
| --- | --- |
| [Mac多开微信.md](Mac多开微信.md) | 完整原理、手工 SOP、启动台故障排查与命名约定 |
| [升级分身.command](升级分身.command) | 主微信升级后双击一键同步升级分身；`--create-only` 首次创建 |
| [生成三开微信App.command](生成三开微信App.command) | 安装「微信2」「微信3」独立启动入口并生成桌面「微信三开.app」 |
| [configure_clone_updates.sh](configure_clone_updates.sh) | 禁用分身 Sparkle 自动下载与安装更新；升级脚本在重签前调用 |
| [clone_launchers.py](clone_launchers.py) | 生成独立图标启动器，迁移已退出分身本体并保留原 Bundle ID |
| [sync_clones.py](sync_clones.py) | 启动前版本／策略核对、延后更新、应用替换与失败自动恢复 |
| [prepare_clone.py](prepare_clone.py) | 自动同步与手动升级共用的分身配置、沙盒权限映射与重签 |
| [clone_health.swift](clone_health.swift) | 检测新分身完成启动并持续出现应用窗口（生成启动器时编译，需 `swiftc`） |

## 核心原理

macOS 将每个 App 的沙盒数据隔离在 `~/Library/Containers/<Bundle ID>/`。多开即克隆主微信、修改为独立 Bundle ID（`com.tencent.xinWeChat.clone<N>`，`N` 从 2 开始）并重签名。**聊天记录随 Bundle ID 走**，与 App 文件名或存放路径无关。

## 快速开始

### 前提条件

- macOS（已测：15.7.3 Sequoia），已安装 Xcode Command Line Tools（提供 `swiftc`）与 Python 3。
- 主微信已由 Mac App Store 安装在 `/Applications/WeChat.app`。

> 首次双击 `.command` 若被 macOS Gatekeeper 拦截，**右键 → 打开 → 打开** 即可一次性放行。

### 首次安装与日常使用（会修改本机应用）

1. **首次创建两个分身**：在项目根目录执行 `bash 升级分身.command --create-only`（拒绝覆盖已有分身，不关闭主微信）。
2. **安装独立启动入口**：先完整退出微信2、微信3，再双击 `生成三开微信App.command`。脚本将分身本体迁至 `~/Library/Application Support/WeChatClones/Runtime.noindex/`，在「应用程序」安装「微信2」「微信3」独立入口，并在桌面生成「微信三开.app」。运行中的旧分身不会被移动，需退出后再次生成。
3. **日常启动与自动同步**：直接点击「应用程序」中的「微信2」「微信3」或桌面「微信三开」。每次启动自动核对主微信版本、构建号与更新策略：同版且策略有效时直接启动；主微信升级或策略过时时自动重建替换；若 60 秒内未通过 10 秒窗口存活检查，自动恢复旧版分身。
4. **Dock 固定注意**：如需固定到 Dock，只拖入 `/Applications/微信2.app` 或 `/Applications/微信3.app`，不要固定隐藏目录本体或 Dock「最近使用」中的运行本体图标，以免绕过版本检查。

### 只读检查与离线回归（无副作用）

```bash
# 运行全部离线单元测试
python3 -B -m unittest -v test_sync_clones test_clone_policy test_clone_launchers

# 校验 Shell 脚本语法
bash -n 升级分身.command 生成三开微信App.command configure_clone_updates.sh

# 只读核对指定分身更新策略
bash configure_clone_updates.sh --check "$HOME/Library/Application Support/WeChatClones/Runtime.noindex/WeChat 2.app"
```

## 关键边界说明

- **唯一版本来源与更新阻断**：主微信是唯一版本来源；`configure_clone_updates.sh` 通过将 `Sparkle.framework/XPCServices/Installer.xpc` 改名为 `Installer.xpc.disabled` 并保留 `SUEnableInstallerLauncherService=true` 阻断分身自行安装更新（详见 [SPUUpdater.m](https://github.com/sparkle-project/Sparkle/blob/2.x/Sparkle/SPUUpdater.m)），不修改可执行文件也不放宽沙盒权限。
- **不强杀、不回滚聊天数据**：运行中的分身不会被强行关闭或替换；升级事务状态保存在 `/Applications/.wechat-clone-update/`，失败回退仅恢复 `.app`，不回滚新版微信已迁移的聊天数据；不要同时运行手动升级脚本与启动器。
- **启动器自包含与重建**：启动器内嵌所需脚本和窗口检查程序，不依赖项目目录，但绑定生成时的 Python 3 路径；更新本仓库脚本或更换 Python 路径后，重新运行 `生成三开微信App.command` 即可更新启动器。
- **验收边界**：启动窗口存活检查不等同于账号登录、消息收发与历史聊天完整验收。

## 许可

MIT
