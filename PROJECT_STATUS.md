## Current Snapshot

Last Updated: 2026-06-03

Project: UnmultBatchTool
Phase: dark workbench import-panel cleanup

Current state:
- Working branch for this round: `codex/dark-workbench-ui`.
- Reconstructed editable Python source from the original PyInstaller executable.
- Added source launcher, dependency file, README updates, and focused unittest coverage.
- Added first interaction fixes: optional drag-and-drop via `tkinterdnd2`, debounced preview updates, preview downsampling, and a more usable export panel placement.
- Restyled the source UI as a professional light Tkinter tool: centralized style tokens, header/content/status layout, left workflow sidebar, right preview surface, accent primary export button, clearer list and preview empty states.
- Applied user feedback that the first restyle still looked too close to old system controls: replaced `ttk.LabelFrame` sidebar groups with flat white card sections, moved key labels/buttons to custom light surfaces, and replaced default buttons with Canvas-drawn rounded buttons.
- Applied the user's marked reference layout: removed the large in-window title, added a top action toolbar, kept upload/list/settings on the left, moved preview background controls to the preview header, and moved export settings below the preview so the default window shows the full export workflow.
- Applied user feedback that the adjustment sliders were too low-contrast: replaced the left settings `tk.Scale` controls with custom Canvas sliders using visible blue fill, clear gray tracks, and white handles with blue outlines.
- Added a right-side preview "对比" button: pressing or holding it shows the original image, and releasing it restores the processed preview.
- Added batch safety fixes: duplicate batch launches are ignored while processing, and individual failed images no longer stop the rest of the GUI batch.
- Added output path safety: overwrite mode can replace old output files, but it now avoids overwriting any current batch input and keeps same-stem batch outputs unique with numbered fallbacks.
- Tightened preview state handling: failed image preview loads now clear stale preview content, and file-list refresh preserves the current selection when that file remains in the list.
- Added processed-preview caching and keyboard polish: restoring from compare no longer recomputes the same preview, Enter now behaves like a momentary compare key, and clicking a custom slider focuses it for arrow-key nudging.
- Closed subagent review findings: numbered fallback output paths now avoid existing files, and list refresh clears preview if the previously selected file was removed.
- Fixed 16-bit grayscale PNG handling: `I;16` images are scaled down to 8-bit before RGBA conversion so files like `G:\SU_Master\asset\client\gfx\texture\0mmf\111.png` do not preview/process as a white image.
- Reduced file-list selection lag: list selection now schedules preview processing instead of running it inside the click callback, and default preview size is capped at 512px for lighter main-thread preview work.
- Added source version `1.0.0` and a "检查更新" action in the About window, backed by GitHub Releases version checks.
- Published public GitHub repository `Cherofre/UnmultBatchTool` and release `v1.0.0`.
- Removed the old tracked `UnmultBatchTool.exe` from git and the remote branch, and ignored root-level exe artifacts to avoid re-committing binaries.
- Packaged a fresh Windows `UnmultBatchTool.exe` with PyInstaller and uploaded it as the `v1.0.0` release asset.
- Updated README and `.gitignore` to match the release state, document supported input formats, and ignore common export/build artifacts.
- Added implementation plan `docs/superpowers/plans/2026-06-03-transparent-batch-tool-updates.md` and committed phased checkpoints for the new work.
- Renamed the visible source UI to `透明批处理工具` while keeping repository/release binary names unchanged for now.
- Moved list-clearing closer to the file list, added `移除选中`, file-list right-click actions, preview-canvas right-click actions, single selected image processing, and a top toolbar `打开输出文件夹` action.
- Added basic `纯色去除` mode alongside black unmult: green/blue/white/black presets, `#RRGGBB` key color input, tolerance, and edge softness. Preview and export both route through a shared `process_image` dispatcher.
- Generated a project logo with image generation, removed the chroma-key background locally, saved it as `assets/app-logo.png`, and wired it into the Tk window icon when available.
- Replaced the preview display with a zoomable/pannable Canvas: mouse wheel zooms around the cursor, left-button drag pans the preview, double-click or the `适配` control refits, and the bottom operation row exposes zoom out, zoom in, fit, and current zoom/100% reset beside `对比`.
- Corrected the preview zoom controls after user feedback: the zoom controls now use the app's light surface/border theme and sit in the same bottom operation row as `对比`, instead of appearing as a dark floating panel.
- Improved pure-color edge cleanup: semi-transparent color-key edges now use background-color reverse compositing to reduce green/blue residual fringes.
- Added pure-color edge cleanup controls: `收边`, `低透明裁切`, and `色边净化` are exposed as themed sliders and included in preview/export settings.
- Fixed numeric value entry confirmation: slider-side number inputs now commit on Enter, FocusOut, and preview/blank-area clicks by tracking the active setting entry instead of depending only on Tk focus lookup.
- Fixed a solid-color layout regression: the settings card now scrolls internally so switching to `纯色去除` no longer pushes the file list down to an unusable height.
- Added dark workbench implementation plan `docs/superpowers/plans/2026-06-03-dark-workbench-ui.md` and created branch `codex/dark-workbench-ui` from `codex/transparent-tool-updates`.
- Added per-file workbench settings: each file can store its own `UnmultSettings`, file-list rows show `[未保存]`/`[已保存]` and `[黑底]`/`[纯色]`, and selecting a saved file restores its saved settings into the draft editor.
- Added workbench actions: `保存到当前图`, `套用到选中`, `保存并导出当前`, and `导出全部`. The file list now supports extended multi-selection.
- Mixed black/solid batch export is implemented in source: batch export routes each file through its saved settings when available, so black-background and pure-color assets can share one list.
- Restyled the source UI as a dark graphite workbench with orange accents, dark preview surface, dark file list, orange sliders, and orange primary actions.
- Polished the dark workbench UI for closer generated-reference fidelity: Chinese text now uses a clearer Windows UI font with brighter contrast, section/preview/about titles use warm heading color plus orange accent rules, ttk hover/scale styles stay dark, vertical scrollbars are slim and arrowless, and the preview zoom controls are flat dark square buttons aligned beside `对比`.
- Rounded the dark workbench visual system: added shared radius tokens, Canvas-drawn rounded backgrounds for toolbar/sections/drop zone/preview/list surfaces, rounded entry/combobox shells, rounded toggle buttons for mode and preview background choices, and unified rounded Canvas buttons/zoom controls.
- Removed the redundant left upload/drop-zone module because the whole app already accepts drag-and-drop. The sidebar now starts with `1. 文件列表`, `递归子文件夹` lives in the top toolbar, drag-and-drop targets cover the window/toolbar/sidebar/file list/settings/preview/export/status surfaces, section internals are inset so rounded corners remain visible, and Windows DWM dark title-bar styling is attempted at startup.
- Replaced the bottom status bar with a floating toast notification: status updates now appear as a rounded dark toast that can be closed with `x`, auto-dismisses, and constrains long path messages to the window instead of stretching off-screen.
- Made the settings mode/actions area sticky at the top of the settings panel: `模式` stays visible above the scrollable parameter controls, and `保存` / `套用` now sit in the same fixed workbench strip while `保存并导出当前` remains in export settings.

Verification evidence:
- Transparent tool plan checkpoint: `python -m unittest tests.test_unmult_tool` ran 30 tests and passed before feature work; branch `codex/transparent-tool-updates` was created from clean `master`.
- Context actions checkpoint: `python -m unittest tests.test_unmult_tool` ran 34 tests and passed; `python -m py_compile unmult_tool.py` passed.
- Rename checkpoint: `python -m unittest tests.test_unmult_tool` ran 35 tests and passed; `python -m py_compile unmult_tool.py` passed.
- Solid color mode checkpoint: `python -m unittest tests.test_unmult_tool` ran 39 tests and passed; `python -m py_compile unmult_tool.py` passed.
- Generated logo checkpoint: generated image copied from `C:\Users\mumengfei\.codex\generated_images\019e87b6-0df5-7531-9da8-075aed24105f\ig_0f2602d7c086e49a016a1fcb0747e881939403fb53e83ec0f2.png`, chroma key removed to `assets/app-logo.png`, corners alpha verified as `0`, alpha extrema verified as `(0, 255)`, `python -m unittest tests.test_unmult_tool` ran 40 tests and passed, and `python -m py_compile unmult_tool.py` passed.
- Solid color default tuning checkpoint: `python -m unittest tests.test_unmult_tool` ran 41 tests and passed; `python -m py_compile unmult_tool.py` passed.
- Final source verification for this branch: `python -m unittest tests.test_unmult_tool` ran 41 tests and passed; `python -m py_compile unmult_tool.py` passed; `git diff --check` passed except Windows CRLF warnings; GUI smoke confirmed title, icon, open-output button, remove-selected button, pure-color panel switching, file/preview context menu labels, and 5 custom sliders.
- Zoomable preview canvas checkpoint: baseline `python -m unittest tests.test_unmult_tool` ran 41 tests and passed; `python -m py_compile unmult_tool.py` passed; after implementation `python -m unittest tests.test_unmult_tool` ran 45 tests and passed; `python -m py_compile unmult_tool.py` passed; `git diff --check` passed except Windows CRLF warnings.
- Final zoomable preview verification: `python -m unittest tests.test_unmult_tool` ran 45 tests and passed; `python -m py_compile unmult_tool.py` passed; `git diff --check` passed except Windows CRLF warnings; GUI smoke confirmed Canvas preview, bottom-right zoom panel, wheel zoom, drag pan, fit restore, and zoom percentage text.
- User-feedback correction: `python -m unittest tests.test_unmult_tool` ran 45 tests and passed; `python -m py_compile unmult_tool.py` passed after moving zoom controls into the preview bottom operation row beside `对比`.
- Solid-color edge contamination fix: red test showed a near-green edge kept `G=220`; after reverse-compositing edge RGB, focused tests passed and `python -m unittest tests.test_unmult_tool` ran 46 tests and passed; `python -m py_compile unmult_tool.py` passed.
- Final user-feedback verification: `python -m unittest tests.test_unmult_tool` ran 46 tests and passed; `python -m py_compile unmult_tool.py` passed; `git diff --check` passed except Windows CRLF warnings; GUI/algorithm smoke confirmed themed zoom panel aligned before `对比`, wheel zoom, drag pan, fit restore, and edge decontamination from `(10, 220, 10, 255)` to `(29, 153, 29, 88)`.
- Stage 1 style foundation: `python -m unittest tests.test_unmult_tool`, `python -m py_compile unmult_tool.py`, and GUI smoke passed.
- Stage 2 layout restyle: `python -m unittest tests.test_unmult_tool`, `python -m py_compile unmult_tool.py`, and GUI smoke passed.
- Stage 3 detail polish: `python -m unittest tests.test_unmult_tool`, `python -m py_compile unmult_tool.py`, and GUI smoke passed.
- UI polish correction: `python -m unittest tests.test_unmult_tool`, `python -m py_compile unmult_tool.py`, GUI smoke, and local screenshot review passed.
- Red-box layout correction: `python -m unittest tests.test_unmult_tool`, `python -m py_compile unmult_tool.py`, GUI smoke, and default-window screenshot review passed.
- Slider visibility polish: `python -m unittest tests.test_unmult_tool`, `python -m py_compile unmult_tool.py`, GUI smoke, and screenshot review passed.
- Hold-to-compare interaction: `python -m unittest tests.test_unmult_tool`, `python -m py_compile unmult_tool.py`, GUI smoke, and screenshot review passed.
- Batch duplicate-launch guard: `python -m unittest tests.test_unmult_tool`, `python -m py_compile unmult_tool.py`, and GUI smoke passed.
- Batch per-file failure continuation: `python -m unittest tests.test_unmult_tool`, `python -m py_compile unmult_tool.py`, and GUI smoke passed.
- Documentation and ignore cleanup: `python -m unittest tests.test_unmult_tool`, `python -m py_compile unmult_tool.py`, GUI smoke, and `git diff --check` passed.
- Output path safety: `python -m unittest tests.test_unmult_tool` ran 14 tests and passed; `python -m py_compile unmult_tool.py` passed; GUI smoke confirmed `UnmultApp` initializes, drag/drop token is present, compare button exists, and `is_processing` starts false.
- Preview state cleanup: `python -m unittest tests.test_unmult_tool` ran 16 tests and passed; `python -m py_compile unmult_tool.py` passed; GUI smoke confirmed empty preview text renders on initialization.
- Preview cache and keyboard polish: `python -m unittest tests.test_unmult_tool` ran 19 tests and passed; `python -m py_compile unmult_tool.py` passed; GUI smoke confirmed `UnmultApp` initializes with drag/drop token, compare button, and 3 custom sliders.
- Subagent review fixes: `python -m unittest tests.test_unmult_tool` ran 21 tests and passed; `python -m py_compile unmult_tool.py` passed; GUI smoke confirmed `UnmultApp` initializes with drag/drop token, compare button, and preview position `0 / 0`.
- Final local verification: `python -m unittest tests.test_unmult_tool` ran 21 tests and passed; `python -m py_compile unmult_tool.py` passed; GUI smoke confirmed drag/drop token, compare button, 3 custom sliders, preview position `0 / 0`, and `is_processing` false; CLI smoke processed 1 generated PNG.
- Final subagent review: read-only review found no Critical or Important blockers, and independently ran `python -B -m unittest -v tests.test_unmult_tool` with 21 tests passing plus Space compare and output fallback spot checks.
- 16-bit PNG fix: `python -m unittest tests.test_unmult_tool` ran 23 tests and passed; `python -m py_compile unmult_tool.py` passed; real-file smoke on `111.png` showed preview extrema `(4, 255)` and processed alpha extrema `(4, 255)`.
- File-list lag fix: `python -m unittest tests.test_unmult_tool` ran 25 tests and passed; `python -m py_compile unmult_tool.py` passed; GUI smoke confirmed preview max edge 512; real-file GUI selection smoke on `111.png` took about 0.17s and scheduled preview generation.
- About update check: `python -m unittest tests.test_unmult_tool` ran 30 tests and passed; `python -m py_compile unmult_tool.py` passed; GUI smoke confirmed the About window shows version `1.0.0`, exposes the update button, and reports `已是最新版本` for tag `v1.0.0`.
- Release verification: `gh release view v1.0.0 --repo Cherofre/UnmultBatchTool` returned non-draft, non-prerelease release URL `https://github.com/Cherofre/UnmultBatchTool/releases/tag/v1.0.0`; runtime `check_update_status()` returned `已是最新版本` for `v1.0.0`.
- Old exe removal: `python -m unittest tests.test_unmult_tool` ran 30 tests and passed; `python -m py_compile unmult_tool.py` passed; commit `9446c78` deleted tracked `UnmultBatchTool.exe` and was pushed to `origin/master`.
- PyInstaller package: `python -m PyInstaller --noconfirm --clean --onefile --windowed --name UnmultBatchTool --hidden-import tkinterdnd2 --collect-all tkinterdnd2 unmult_tool.py` produced `dist\UnmultBatchTool.exe` size 17,977,341 bytes.
- Executable smoke: windowed exe CLI processing via `Start-Process -Wait` exited 0 and wrote PNG output; GUI startup smoke kept the process running after launch and then closed it.
- Release asset verification: `gh release view v1.0.0 --repo Cherofre/UnmultBatchTool` shows asset `UnmultBatchTool.exe`, size 17,977,341 bytes, SHA-256 digest `d83f6fe46eae08858b30cfc596e6553fc4072d5621f3dc85aaee736d38d88021`.
- Solid-color edge cleanup controls checkpoint: `python -m unittest tests.test_unmult_tool` ran 50 tests and passed; `python -m py_compile unmult_tool.py` passed; `git diff --check` passed except Windows CRLF warnings; GUI smoke confirmed title `透明批处理工具`, 8 custom sliders, Enter committing a numeric value, preview-canvas click committing a numeric value, solid-color defaults `收边=1`, `低透明裁切=12`, `色边净化=100`, and drag/drop token availability.
- Solid-color layout fix checkpoint: regression test first failed with file list height `25`; after making the settings card internally scrollable, `python -m unittest tests.test_unmult_tool` ran 51 tests and passed; `python -m py_compile unmult_tool.py` passed; GUI smoke at `1280x800` in solid mode confirmed file list height `92`, file-list section height `152`, settings section height `311`, settings canvas height `260`, and scrollregion `0 0 323 327`.
- Dark workbench branch baseline: on `codex/dark-workbench-ui`, `python -m unittest tests.test_unmult_tool` ran 51 tests and passed; `python -m py_compile unmult_tool.py` passed.
- Per-file settings checkpoint: new red tests first failed for missing `file_settings` and save helpers; after implementation, `python -m unittest tests.test_unmult_tool` ran 53 tests and passed, `python -m py_compile unmult_tool.py` passed, and `git diff --check` passed except Windows CRLF warnings.
- Workbench actions checkpoint: red tests first showed batch export still using global settings, missing apply-selected helper, and old context-menu labels; after implementation, `python -m unittest tests.test_unmult_tool` ran 55 tests and passed, `python -m py_compile unmult_tool.py` passed, GUI smoke confirmed extended list selection and workbench buttons/menu labels, and `git diff --check` passed except Windows CRLF warnings.
- Dark orange theme checkpoint: red test first found `UI_COLORS["app_bg"] == "#eef1f5"` instead of `#101318`; after replacing theme tokens, `python -m unittest tests.test_unmult_tool` ran 55 tests and passed, `python -m py_compile unmult_tool.py` passed, `git diff --check` passed except Windows CRLF warnings, and GUI smoke confirmed root `#101318`, accent `#ff8a3d`, preview `#050607`, file list `#20262d`, text `#f4f7fb`, and extended list selection.
- Final dark workbench verification: `python -m unittest tests.test_unmult_tool` ran 55 tests and passed; `python -m py_compile unmult_tool.py` passed; `git diff --check` passed except Windows CRLF warnings; GUI smoke at `1280x800` in solid mode confirmed root `#101318`, accent `#ff8a3d`, preview `#050607`, file list `#20262d`, extended selection, workbench buttons, and file list height `92`.
- Dark visual fidelity polish: red tests first failed for missing title text tokens, missing section title/accent handles, default arrow scrollbars, light ttk button hover, and the old zoom panel background; after implementation, `python -m unittest tests.test_unmult_tool` ran 60 tests and passed, `python -m py_compile unmult_tool.py` passed, and `git diff --check` passed except Windows CRLF warnings. Screenshot review captured `build/ui-dark-workbench-polished.png` and confirmed clearer Microsoft YaHei UI text, warm heading titles with orange accent rules, arrowless slim scrollbars, and flat dark square zoom buttons beside `对比`.
- Rounded workbench checkpoint: red test first failed because `UI_RADII` did not exist; after implementation, `python -m unittest tests.test_unmult_tool` ran 63 tests and passed, `python -m py_compile unmult_tool.py` passed, and `git diff --check` passed except Windows CRLF warnings. Screenshot review captured `build/ui-dark-workbench-rounded.png` and confirmed rounded toolbar/buttons, section shells, file-list shell, mode/background toggles, entry shells, export actions, and zoom controls at `1280x800`.
- Import-panel cleanup checkpoint: red tests first failed because `import_section`, `drop_zone`, toolbar recursion, rounded status shell, and dark title-bar attempt were still missing or wrong; after implementation, `python -m unittest tests.test_unmult_tool` ran 66 tests and passed, `python -m py_compile unmult_tool.py` passed, and `git diff --check` passed except Windows CRLF warnings. Screenshot review captured `build/ui-dark-workbench-import-removed-titlebar.png`; local smoke confirmed `dark_title_bar_attempted=True` and `dark_title_bar_enabled=True`.
- Floating toast and sticky settings actions checkpoint: red tests first reproduced sticky-action clipping (`settings_sticky_bar` width `334`, `套用` right edge `352`) and long-path toast overflow (`toast_right=12139` beyond a `1120x680` window); after implementation, `python -m unittest tests.test_unmult_tool` ran 72 tests and passed, `python -m py_compile unmult_tool.py` passed, and `git diff --check` passed except Windows CRLF warnings. Subagent review found no Critical blockers; the Important long-path toast issue was fixed before commit. Screenshot review captured `build/ui-dark-workbench-toast-sticky-mode-final.png` and confirmed the bounded toast plus two-row sticky settings work strip.

Dirty state:
- Work is now on branch `codex/dark-workbench-ui`.
- Branch contains local feature commits after `codex/transparent-tool-updates`, including dark visual fidelity commit `42606a6`, rounded UI commit `bafb76a`, import-panel cleanup commit `d829e5d`, and floating toast/sticky settings commit `0abac52`; it has not been pushed.
- Release tag `v1.0.0` remains on the previously published 1.0.0 release line and does not include this new feature work.

Known risks:
- DDS support is intentionally deferred and is not in the current supported input list.
- The `v1.0.0` release executable has not been rebuilt for this branch, so it does not include the new name, context menus, pure-color mode, or logo.
- The `v1.0.0` release executable also does not include the latest pure-color edge cleanup sliders or numeric-entry confirmation fixes.
- The `v1.0.0` release executable also does not include the solid-color layout fix.
- The `v1.0.0` release executable also does not include the dark workbench UI, per-file settings, workbench actions, or mixed-mode batch export.
- Pure-color removal is basic color-keying: it can remove subject areas close to the key color and does not do advanced despill or semantic matting. Strong `收边` can also eat thin details.
- Preview processing can still be heavy for large images because image processing preview computation runs in the Tk main thread.
- Full visual/manual review by the user is still needed because automated checks cannot judge final polish.
