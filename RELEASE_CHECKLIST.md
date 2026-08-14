# v1.1.0 远端 Release 清单

> ✅ 已完成（2026-08-14）：按本清单完成合并（`bef209a`）、push、tag `v1.1.0` 和 GitHub Release 上传（exe/ZIP/SHA256SUMS，MIT `LICENSE` 已随包附带）。发布 URL：https://github.com/Cherofre/UnmultBatchTool/releases/tag/v1.1.0
> 剩余唯一人工项：在干净 Windows x64 机器上冒烟已发布 ZIP（第 4 步，含 SmartScreen 观察）。

这份清单只准备发布，不会自动 push、打 tag 或创建 GitHub Release。

## 本地候选包

1. 在目标发布分支确认 `git status --short --branch` 干净，并确认 `APP_VERSION` 与目标 tag 一致。
2. 运行：

   ```powershell
   powershell -ExecutionPolicy Bypass -File .\scripts\build_release.ps1 -GuiSmoke
   ```

3. 检查 `dist\release\v1.1.0\` 下的 `BUILD-INFO.txt`、`RELEASE_NOTES.md`、`licenses\` 和 `SHA256SUMS.txt`。
4. 在一台干净的 Windows x64 机器上运行 ZIP 内的 exe，至少验证：启动、导入一张 PNG、黑底导出、纯色导出、打开“关于/检查更新”。
5. ~~在发布前确认项目自己的许可证策略~~ 已完成（2026-08-14）：项目所有者选择 MIT License，仓库根目录已添加 `LICENSE`，发布脚本会把 `LICENSE` 一并放进 ZIP 包。
6. 已确认：项目所有者接受 `v1.1.0` 使用未签名 exe。保留发布说明中的 SmartScreen 风险提示，并确认构建信息标记为 `Authenticode: NotSigned`。

## 合并与远端操作（需用户明确授权）

以下命令示例默认将当前功能分支合并到 `master`；执行前先确认分支策略和审阅结果：

```powershell
git switch master
git pull --ff-only origin master
git merge --no-ff codex/dark-workbench-ui
git push origin master
git tag -a v1.1.0 -m "Release v1.1.0"
git push origin v1.1.0
```

然后用 GitHub CLI 创建 Release：

```powershell
gh release create v1.1.0 `
  .\dist\release\UnmultBatchTool-v1.1.0-win-x64.exe `
  .\dist\release\UnmultBatchTool-v1.1.0-win-x64.zip `
  .\dist\release\SHA256SUMS-v1.1.0.txt `
  --repo Cherofre/UnmultBatchTool `
  --title "透明批处理工具 1.1.0" `
  --notes-file .\docs\releases\v1.1.0.md
```

发布后验证：

```powershell
gh release view v1.1.0 --repo Cherofre/UnmultBatchTool
```

再从已发布构建的“关于”窗口执行一次“检查更新”，确认不会继续把 `v1.1.0` 报告为新版本。
