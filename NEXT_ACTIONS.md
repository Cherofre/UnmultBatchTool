## Now

1. ~~Review the release-readiness findings in `docs/reviews/2026-07-16-release-readiness.md` and the public-facing notes in `docs/releases/v1.1.0.md`.~~ Done.
2. ~~Decide the remaining owner-level release gate: project `LICENSE` policy.~~ Done: the owner chose MIT on 2026-08-14; `LICENSE` is committed and packaged by the release script. The user has accepted the unsigned Windows executable for `v1.1.0`.
3. ~~Rebuild the clean candidate package.~~ Done: `scripts/build_release.ps1 -GuiSmoke` on a clean tree at `6e2aaea` passed all 91 tests and packaged the exe/ZIP/checksums with `LICENSE` inside the ZIP (exe SHA-256 `bc8b24db8918ba6414c4724a428c0d9b6ce8d3714d99b870688233af721cc951`).
4. ~~After explicit user authorization, merge/push, tag, and upload.~~ Done on 2026-08-14: merge commit `bef209a` on `master`, tag `v1.1.0`, and public GitHub Release https://github.com/Cherofre/UnmultBatchTool/releases/tag/v1.1.0 with the versioned exe/ZIP/checksum assets. Update check now reports `已是最新版本` against `v1.1.0`.
5. Remaining owner step: on a clean Windows x64 machine, manually smoke the published ZIP: launch, observe any SmartScreen warning, import PNG, black-background export, pure-color export, mixed saved settings, About/update check, and drag-and-drop.
6. Keep DDS deferred. Treat atomic output replacement/cancellation and further preview-thread performance work as separate hardening tasks, not blockers hidden inside this release.

## Handoff Notes

Start here: `RELEASE_CHECKLIST.md`, `scripts/build_release.ps1`, `docs/reviews/2026-07-16-release-readiness.md`, and `docs/releases/v1.1.0.md`.
For the thread-safety fixes, start at `UnmultApp.check_for_updates`, `UnmultApp.start_batch`, and `UnmultApp._poll_worker_queue` in `unmult_tool.py`.
For preview layout/zoom/pan, start at `UnmultApp._build_preview_area`, `_display_preview_image`, `zoom_preview`, `fit_preview_to_canvas`, and `_drag_preview_pan`.
For the latest numeric-entry/zoom fix, start at `UnmultApp._commit_setting_entry_on_click`, `_is_setting_entry_click_target`, `_add_slider`, and `_run_scheduled_preview_update`.
For the latest selection/halo fix, start at `UnmultApp._build_file_list_section`, `UnmultApp.selected_file_index`, `_dominant_key_channel`, and `remove_solid_color_background`.

Do not redo:
- Repository-wide release-readiness review, Pillow OSV check, v1.1.0 version bump, dependency pinning, release script, release notes, or checksum packaging.
- Source reconstruction from `UnmultBatchTool.exe`.
- Drag-and-drop support wiring.
- Preview debouncing/downsampling fix.
- Professional light UI style foundation and main layout restyle.
- User-feedback polish replacing old `LabelFrame` groups and default buttons with flat card sections and Canvas rounded buttons.
- Red-box layout correction removing the big title header and moving export/settings around the preview.
- Slider visibility polish replacing low-contrast system scales with custom Canvas sliders.
- Hold-to-compare preview button.
- Batch safety fixes and output path safety.
- 16-bit grayscale PNG handling and lighter scheduled preview generation for file-list clicks.
- About-window update check and public GitHub release `v1.0.0`.
- Fresh PyInstaller `UnmultBatchTool.exe` uploaded to `v1.0.0`; old tracked exe removed from git and remote branch.
- New branch checkpoints through generated logo and tuned solid-color defaults.
- Zoomable Canvas preview replacing the old preview `Label`.
- Pure-color edge cleanup controls: `收边`, `低透明裁切`, and `色边净化`.
- Numeric value entry confirmation on Enter, FocusOut, and preview/blank-area clicks.
- Solid-color mode no longer pushes the file list out of view; settings scroll internally.
- Dark workbench branch `codex/dark-workbench-ui` includes per-file saved settings, workbench export actions, mixed-mode batch routing, and dark orange theme.
- Dark visual fidelity polish is already committed: clearer Chinese font/contrast, warm title color with orange section rules, dark ttk hover/scale fixes, arrowless slim scrollbars, and flat square zoom controls beside `对比`.
- Rounded UI polish is already committed: shared `UI_RADII`, Canvas rounded backgrounds for major surfaces, rounded entry shells, rounded mode/background toggles, and rounded Canvas buttons/zoom controls.
- The separate upload/drop-zone section is already removed; recursion is in the top toolbar; status bar and section internals were adjusted for visible rounded corners; the native title bar uses DWM dark-title-bar attributes on Windows when available.
- The bottom status bar is already replaced by a bounded floating toast; settings mode stays sticky, while save/apply actions have been moved to the settings title row as smaller secondary buttons.
- The main layout is already resizable via Tk `PanedWindow`: left/right width and file-list/settings height can be dragged, and settings gets the extra vertical growth by default.
- The sidebar splitter and pane backgrounds now use `panel_bg`, avoiding hard `app_bg` black bars around rounded file/settings cards.
- The main left/right splitter and right workspace now use `panel_bg`, and the preview Canvas uses a rounded black backdrop over the stage background to soften the preview corners.
- The preview surface already has a dark stage/well around the black canvas.
- Numeric value entry shells are now treated as part of the active editor, and parameter preview refreshes preserve manual zoom/pan.
- The file list now keeps its own selection while text is selected in numeric entries, and selected-file lookup uses the active list row as a fallback.
- Pure-color mode now suppresses strongly key-colored dark halos through `色边净化` instead of relying on high `收边`.

Verify next:
- Current release-prep verification passed 91 tests in the Pillow 12.3.0 isolated environment, `py_compile`, `pip check`, package archive checks, packaged CLI processing, packaged GUI startup, version metadata inspection, and checksum comparison.
- For a final upload candidate, run `powershell -ExecutionPolicy Bypass -File .\scripts\build_release.ps1 -GuiSmoke` from a clean committed tree; do not use the dirty-tree candidate as the public asset.
- If code changes again, rerun `python -m unittest tests.test_unmult_tool`, `python -m py_compile unmult_tool.py`, `git diff --check`, and a GUI screenshot/smoke pass.
- Latest interaction regression verification passed 3 focused tests, all 86 unit tests, `python -m py_compile unmult_tool.py`, `git diff --check` except CRLF warnings, and a GUI init smoke.
- Latest file-selection and key-halo verification passed focused regression tests, all 89 unit tests, `python -m py_compile unmult_tool.py`, and `git diff --check` except CRLF warnings.
- Current latest verification already passed 77 unit tests, direct `python -m py_compile unmult_tool.py`, diff check, and screenshot review for `build/ui-dark-workbench-gutter-corners-blended.png`.
- For critique-only documentation changes, rerun `git diff --check` and confirm `.impeccable/critique` snapshot plus `PRODUCT.md` are present.
- Latest UI implementation verification passed 83 unit tests, direct `python -m py_compile unmult_tool.py`, `git diff --check` except CRLF warnings, and screenshot review for `build/ui-dark-workbench-impeccable-polish.png`.
- If packaging is requested, verify the built exe separately; do not assume source tests prove packaged asset inclusion.
- For preview behavior, manually check mouse-wheel zoom, left-button drag pan, double-click fit, and the zoom control row beside `对比` on a real image.
- For pure-color mode, manually check a green/blue background sample on a dark preview background to confirm edge color residual is reduced.
- For numeric inputs, manually type a value and confirm both Enter and clicking the preview apply the value.
- For solid-color layout, switch to `纯色去除` at `1280x800` and confirm the file list still shows multiple rows.
- For mixed-mode batch, manually save one black-background file and one pure-color file, then run `导出全部` and verify each uses its saved mode.

Do not claim:
- `v1.1.0` was released without verification of the remote state: as of 2026-08-14 it IS public (merge `bef209a`, tag `v1.1.0`, GitHub Release with exe/ZIP/checksums).
- The executable is signed; current Authenticode status is `NotSigned`.
- ~~The repository has an owner-approved license; no project `LICENSE` exists yet.~~ Confirmed: owner chose MIT on 2026-08-14 and `LICENSE` is committed.
- Pure-color mode is advanced matting; it is basic key-color removal with tolerance and softness.
- Pure-color edge cleanup is lossless; aggressive `收边`/裁切 can shrink thin semi-transparent details.
- UI/logo are accepted by the user until they visually review them.
