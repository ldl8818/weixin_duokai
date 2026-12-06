# weixin_duokai 项目规范

## 项目定位与核心功能

macOS 微信多开（主微信加两个独立 Bundle ID 分身）的创建、独立启动器生成与同步升级脚本公开仓（`CLAUDE.md` 单跳指向本文件）。

- 克隆 Mac App Store 主微信并修改为独立 Bundle ID 分身，保留沙盒权限映射与重签规范，阻断分身独立更新器。
- 生成「微信2」「微信3」独立启动器与桌面「微信三开.app」，在启动前核对主微信版本与更新策略并在异常时恢复旧版程序。

## 核心目录结构

```text
weixin_duokai/
├── 升级分身.command              # 一键同步升级入口（--create-only 首次创建，文件名不可改）
├── 生成三开微信App.command       # 安装独立启动器与桌面「微信三开.app」（文件名不可改，需 swiftc）
├── configure_clone_updates.sh    # 分身更新策略唯一实现（禁用 Sparkle 安装器）
├── clone_launchers.py            # 生成独立图标启动器并迁移已退出分身本体
├── sync_clones.py                # 启动前版本／策略对比、延后更新、应用替换与失败恢复
├── prepare_clone.py              # 自动同步与手动升级共用的分身配置、权限映射与签名
├── clone_health.swift            # 检测新分身启动并持续创建应用窗口（生成启动器时编译内嵌）
├── test_*.py                     # 离线单元测试（test_sync_clones、test_clone_policy、test_clone_launchers）
├── Mac多开微信.md                # 完整原理、手工 SOP 与故障排查
├── README.md                     # 快速上手、原理与关键边界
└── ROADMAP.md                    # 当前进度、待验边界与验证快照
```

## 文档入口

- 项目说明与快速上手：`README.md`
- 完整原理、手工 SOP 与排障：`Mac多开微信.md`
- 当前进度与验证快照：`ROADMAP.md`

## 约定与注意事项

- 命名与标杆：现有 `.command` 文件名（`升级分身.command`、`生成三开微信App.command`）必须保持不变；`configure_clone_updates.sh` 为分身更新策略唯一实现，单独调用后必须重签名并验证签名。
- 分身身份与本体解析：主微信（`/Applications/WeChat.app`）仅作复制来源，分身使用 `com.tencent.xinWeChat.clone<N>`（`N` 从 `2` 开始）。安装独立启动器后，`/Applications/微信2.app`、`/Applications/微信3.app` 为启动器，实际分身本体位于 `~/Library/Application Support/WeChatClones/Runtime.noindex/`，须经 `clone_app()` 解析本体，不对启动器套用微信签名或策略。
- Sparkle 更新阻断：`configure_clone_updates.sh` 将分身内 `Sparkle.framework/XPCServices/Installer.xpc` 重命名为 `Installer.xpc.disabled`，并必须保留 `SUEnableInstallerLauncherService=true`（设为 `false` 会放行另一条启动路径）。微信启动时会开启版本检查，不得以偏好键静态值替代运行态核验；遇到未知框架布局必须停止构建。
- 权限映射与重签顺序：适配微信 `4.1.15`（`270100`）及以上时，须保留主程序沙盒权限并将应用身份与 App Group 映射为分身 ID；先重签内嵌组件，再仅向最外层主程序应用权限，禁止将主程序权限与 `codesign --deep` 混用。升级事务状态保存在 `/Applications/.wechat-clone-update/`。

## 项目红线

- 绝不触碰聊天记录容器：严禁修改、移动或删除 `~/Library/Containers/<Bundle ID>/` 聊天记录容器；程序回退仅恢复 `.app`，不得宣称可回滚微信新版自行迁移过的聊天数据。
- 不强杀、不改可执行文件：迁移与替换仅操作已退出的分身，不得强行关闭运行中的主微信或分身，不得修改微信内部可执行文件或放宽沙盒权限；不得同时运行手动升级脚本与启动器自动同步。
- 公开仓清洁：严禁在源码、文档或测试中写入本机绝对路径、私人账号／聊天数据或 Obsidian 双链。

## 常用命令与验证

执行前须区分只读检查命令与修改本机应用／启动器的副作用命令。

首次创建与生成启动器（需授权，会修改本机应用；仅迁移已退出分身）：

```bash
bash 升级分身.command --create-only
bash 生成三开微信App.command
```

日常局部改动（只读快验：离线单测与 Shell 语法检查）：

```bash
python3 -B -m unittest -v test_sync_clones test_clone_policy test_clone_launchers
bash -n 升级分身.command 生成三开微信App.command configure_clone_updates.sh
```

本机实装核对与全量验收（只读核查策略、Bundle ID 与签名）：

```bash
bash configure_clone_updates.sh --check "$HOME/Library/Application Support/WeChatClones/Runtime.noindex/WeChat 2.app"
codesign --verify --deep --strict "$HOME/Library/Application Support/WeChatClones/Runtime.noindex/WeChat 2.app"
```

- 验收标准：脚本、策略或启动器改动须全部通过离线单测与 `bash -n` 语法检查；涉及本机实装须另行核对 `--check`、Bundle ID 与 `codesign --verify --deep --strict`，并将真实启动、登录收发及更新器阻断结果单独记录，不以静态检查替代；文档或规则改动须核对相对链接有效与 `CLAUDE.md -> AGENTS.md` 软链完好。
