# AGENTS.md

本仓库（`wexin_duokai`）用于维护 macOS 微信多开（主微信加两个独立 Bundle ID 分身）的创建、独立启动器生成与同步升级脚本，面向所有本地 AI Agent 共用（`CLAUDE.md` 单跳指向本文件）。全局偏好与通用工程原则遵循用户级配置，本文件仅规定本仓特有架构、更新策略、签名边界与验收标准。

## 仓库结构

| 路径 | 职责与内容 | 维护约束 |
| --- | --- | --- |
| `升级分身.command` | 一键同步升级入口（`--create-only` 首次创建） | 现有 `.command` 文件名必须保持不变 |
| `生成三开微信App.command` | 安装「微信2」「微信3」独立启动器及桌面「微信三开.app」 | 现有 `.command` 文件名必须保持不变；编译需 `swiftc` |
| `configure_clone_updates.sh` | 分身更新策略的唯一实现（禁用 Sparkle 安装器） | 单独调用后必须重签名并验证签名 |
| `clone_launchers.py` | 生成独立图标启动器并迁移已退出分身本体 | 通过 `clone_app()` 解析本体，不对启动器套用微信签名或策略 |
| `sync_clones.py` | 启动前版本／策略对比、延后更新、应用替换与失败恢复 | 事务状态在 `/Applications/.wechat-clone-update/` |
| `prepare_clone.py` | 自动同步与手动升级共用的分身配置、权限映射与签名 | 4.1.15+ 保留沙盒权限映射，禁止主程序权限与 `codesign --deep` 混用 |
| `clone_health.swift` | 检测新分身启动并持续创建应用窗口 | 生成启动器时编译内嵌 |
| `test_*.py` | `test_sync_clones`、`test_clone_policy`、`test_clone_launchers` 单元测试 | 离线回归，不操作真实微信进程或容器 |
| `README.md` / `Mac多开微信.md` / `ROADMAP.md` | 人类上手说明、完整原理与 SOP、当前进度 | 原理与手工 SOP 归 [Mac多开微信.md](Mac多开微信.md) |

## 常用命令与验证

执行前必须区分只读检查命令与修改应用／启动器的副作用命令。

| 场景 | 命令（在仓库根目录执行） | 性质 | 完成判据 |
| --- | --- | --- | --- |
| 运行全部 Python 单元测试 | `python3 -B -m unittest -v test_sync_clones test_clone_policy test_clone_launchers` | 只读 | 全部用例通过，无失败或错误 |
| 校验 Shell 脚本语法 | `bash -n 升级分身.command 生成三开微信App.command configure_clone_updates.sh` | 只读 | 退出码为 `0` |
| 只读核对分身更新策略 | `bash configure_clone_updates.sh --check "$HOME/Library/Application Support/WeChatClones/Runtime.noindex/WeChat 2.app"` | 只读 | 确认策略状态与 `Installer.xpc.disabled` 生效 |
| 校验分身签名与 Bundle ID | `codesign --verify --deep --strict <分身本体.app>` | 只读 | 签名校验通过且 Bundle ID 为 `com.tencent.xinWeChat.clone<N>` |
| 首次创建分身／生成启动器 | `bash 升级分身.command --create-only` ／ `bash 生成三开微信App.command` | 需授权（修改本机应用） | 仅迁移已退出分身，不覆盖运行中程序 |

## 实现与维护规范

- **分身身份与路径**：主微信（`/Applications/WeChat.app`）仅作为复制来源；分身使用 `com.tencent.xinWeChat.clone<N>`（`N` 从 `2` 开始）。安装独立启动器后，可见路径 `/Applications/微信2.app`、`/Applications/微信3.app` 为启动器，实际分身本体位于 `~/Library/Application Support/WeChatClones/Runtime.noindex/`，必须通过 `clone_app()` 解析本体。
- **Sparkle 更新阻断策略**：`configure_clone_updates.sh` 将分身内 `Sparkle.framework/XPCServices/Installer.xpc` 重命名为 `Installer.xpc.disabled`，并必须保留 `SUEnableInstallerLauncherService=true`（设为 `false` 会放行另一条启动路径）。微信会在启动时开启版本检查，不得把偏好键静态值当作禁止检查的证明；遇到未知框架布局必须停止构建。
- **权限映射与重签顺序**：适配微信 4.1.15（270100）及以上时，必须保留主程序沙盒权限并将应用身份与 App Group 映射为分身 ID；先重签内嵌组件，再仅向最外层主程序应用权限，不得将主程序权限与 `codesign --deep` 联用。

## 安全与数据红线

- **绝不触碰聊天记录容器**：严禁修改、移动或删除 `~/Library/Containers/<Bundle ID>/` 聊天记录容器；程序回退只恢复 `.app`，不得宣称可回滚微信新版自行迁移过的聊天数据。
- **不强杀、不改可执行文件**：迁移与替换只能操作已退出的分身，不得强行关闭运行中的主微信或分身，不得修改微信内部可执行文件或放宽沙盒权限；不得同时运行手动升级脚本与启动器自动同步。

## 改动验收标准

| 改动类型 | 必须执行的验收动作 |
| --- | --- |
| 脚本、策略或启动器代码 | 运行 `python3 -B -m unittest -v test_sync_clones test_clone_policy test_clone_launchers` 与 `bash -n` 语法检查；涉及本机实装时另行核对 `configure_clone_updates.sh --check`、Bundle ID 与 `codesign --verify --deep --strict`，并将真实启动、登录收发及更新器阻断结果单独记录，不用静态检查替代 |
| 文档或规则 | 读回受影响文件，核对相对链接有效、无 Obsidian 双链或私人本地路径泄露，且 `CLAUDE.md` 与 `AGENTS.md` 逐字节一致 |
