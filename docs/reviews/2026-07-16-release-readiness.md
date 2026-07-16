# 2026-07-16 仓库与 Release 准备审查

## 范围与基线

- 审查分支：`codex/dark-workbench-ui`
- 远端基线：`origin/master` / 已发布 `v1.0.0`
- 当前分支相对远端 master：45 个提交、工作树初始干净
- 源码规模：Tkinter 单文件应用，算法/界面/导出集中在 `unmult_tool.py`
- 初始验证：89 项 unittest 通过、`py_compile` 通过、CLI PNG 冒烟通过、`pip check` 无损坏依赖

## 发现与处理

### P0 — Pillow 12.2.0 命中安全公告（已处理）

OSV 在 2026-07-16 对 Pillow `12.2.0` 返回 8 条公告（CVE-2026-54059、CVE-2026-54060、CVE-2026-55379、CVE-2026-55380、CVE-2026-55798、CVE-2026-59199、CVE-2026-59203、CVE-2026-59205），修复版本均为 `12.3.0`。运行依赖和隔离发布环境已固定到 `Pillow==12.3.0`。

### P1 — 批量导出线程读取 Tk 变量（已处理）

旧实现在线程函数中为未保存图片调用 `self.settings_for_file()`，最终读取 Tk `IntVar/DoubleVar/StringVar`。真实 Tk 运行时这属于跨线程访问，可能随机报 `RuntimeError` 或 `TclError`。现在在启动线程前于主线程快照每个文件的 `UnmultSettings`。

### P1 — 更新检查线程调用 `root.after`（已处理）

旧实现从网络线程直接调用 `self.root.after(0, ...)`。现在网络线程只写入线程安全队列，由主线程轮询并显示结果；异常也会转成可见的失败提示。

### P1 — 现有 PyInstaller 命令漏打包 logo（已处理）

`resource_path("assets/app-logo.png")` 依赖运行时资源，但旧命令/忽略的 spec 没有 `--add-data`，因此 one-file exe 归档中没有 logo。新脚本会显式加入 logo、版本信息，并检查归档内容。

### P1 — 旧配置收集了全部平台 tkdnd（已处理）

`--collect-all tkinterdnd2` 会把 Linux/macOS/多种 Windows 架构文件一起塞进 Windows 包。新脚本依赖 PyInstaller 平台 hook，只保留当前 Windows x64 组件，并在归档审计中拒绝其它平台目录。

### P1 — 源码版本仍为 1.0.0（已处理）

当前分支相对 v1.0.0 已有大量功能更新；版本已提升到 `1.1.0`，README、测试和发布说明同步更新。

### P2 — 依赖未锁定、构建工具未声明（已处理）

运行依赖改为固定版本，新增 `requirements-build.txt` 锁定 PyInstaller 及其直接构建依赖；发布脚本在 `build/release-venv` 中安装并验证。

### P2 — README 与实际 UI 文案不一致（已处理）

README 原先仍写“底部状态栏”和“套用到选中”；已更新为浮动提示和当前按钮文案。

## 残余风险与发布前决策

- 仓库没有 `LICENSE`。这是项目所有者必须确认的授权决策，本次不擅自添加。
- 项目所有者已于 2026-07-17 接受 `v1.1.0` 使用未签名 exe；Windows SmartScreen/杀毒软件提示是已接受且必须披露的风险，不再是发布门槛。
- 导出仍直接写目标 PNG；窗口在导出中被强制关闭时，极端情况下可能留下不完整文件。后续可单独引入临时文件 + 原子替换和取消任务。
- 预览处理仍在 Tk 主线程执行（已限制到 512px），超大素材可能让预览短暂卡顿。
- 仓库没有 GitHub Actions/其它 CI；当前 Release 可信度依赖本机 Windows 构建脚本和人工干净机验证。
- `unmult_tool.py` 同时承载算法、GUI、线程和 CLI，文件规模较大；测试覆盖较强，但后续模块化应作为独立重构并保持行为测试，不应夹在发布提交中。
- 纯色模式是基础 color-key，不保证复杂发丝、半透明烟雾或主体同色区域的结果。
- `AGENTS.md` 按仓库既有决策未创建；本次会话的工作区指令来自外部上下文，台账健康脚本仍会报告缺失。

## 最终验证矩阵

- 隔离环境：Python 3.12.10、Pillow 12.3.0、tkinterdnd2 0.4.4.1、PyInstaller 6.20.0。
- 自动化：91 项 unittest 全部通过；`py_compile`、`pip check`、`git diff --check` 通过（仅 Windows 换行提示）。
- 安全：OSV 对 Pillow 12.3.0 未返回公告；旧 Pillow 12.2.0 不再用于发布构建。
- 归档：exe 包含 `assets/app-logo.png` 和 `tkinterdnd2/tkdnd/win-x64/libtkdnd2.9.5.dll`，没有 Linux、macOS、win-x86 或 win-arm64 tkdnd 目录。
- 包体：Windows 文件/产品版本均为 1.1.0；ZIP 包含 exe、README、发布说明、构建信息、校验值和三方许可文本。
- 运行：打包 exe 的 CLI PNG 处理通过；GUI 启动 3 秒保持存活并可响应，测试后无遗留进程。
- 完整性：生成的 SHA-256 文件与 versioned exe/ZIP 实际哈希一致。
- 未验证：另一台干净 Windows x64 机器的人工工作流、SmartScreen 表现、最终视觉接受度和正式远端 Release。
