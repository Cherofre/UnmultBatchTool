## Now

1. Let the user manually verify the latest interaction and pure-color fixes on branch `codex/dark-workbench-ui`: drag-select text inside a numeric value box without switching素材, zoom/pan into an image, then adjust sliders or press Enter in a numeric box and confirm the viewport stays in place. For the attached green-background sample, try `收边=0` or low values first and rely on `色边净化` to suppress the dark green halo.
2. Let the user visually review the polished source UI on branch `codex/dark-workbench-ui`:
   - new app name `透明批处理工具`
   - clearer Microsoft YaHei UI text, brighter muted text, warm title color, and orange section accent rules
   - arrowless slim dark scrollbars in the file list and settings panel
   - flat dark square zoom controls aligned beside `对比`
   - rounded toolbar/buttons, section shells, file-list shell, entry shells, mode/background toggles, and export controls
   - lightweight top command rail instead of a full-width rounded toolbar card
   - draggable left/right main split and draggable file-list/settings sidebar split
   - sidebar splitters and rounded-section corners blend with the panel surface instead of exposing hard black bars
   - main left/right gutter, preview card corners, and the preview black backdrop blend into the workbench surface
   - no separate upload/drop-zone module; drag-and-drop works across the app
   - `包含子文件夹` checkbox in the top toolbar
   - Windows dark title bar is requested via DWM on startup
   - bottom status bar replaced by a closable, auto-dismissing floating toast
   - file-list `移除选中` / `清空列表`
   - file-list and preview right-click menus
   - top `打开输出文件夹`
   - black vs pure-color mode switching
   - sticky settings mode strip contains only `黑底` / `纯色`
   - smaller `保存当前` / `套用选中` actions sit in the `2. 调整参数` title row
   - dark orange workbench theme and generated app logo
   - file-list `[未保存]`/`[已保存]` and `[黑底]`/`[纯色]` labels
   - `保存当前`, `套用选中`, `保存并导出当前`, `导出全部`
   - settings panel receives most extra vertical space when the window grows
   - preview canvas mouse-wheel zoom, left-button pan, and themed zoom controls aligned beside `对比`
   - preview canvas sits inside a dark stage/well instead of directly on the app background
   - pure-color edge cleanup on green/blue background samples
   - numeric entries committing on Enter and on preview/blank-area clicks
   - pure-color mode keeps the file list visible, with the settings area scrolling if needed
   - Impeccable polish pass: plain section titles, reset moved to settings, checkerboard empty preview, disclosure-style pure-color `边缘修正`, and export action hierarchy with `保存并导出当前` as primary
3. Let the user review the latest screenshot `build/ui-dark-workbench-disclosure-polish.png`.
4. If more UI polish is requested, start from visual tests near `test_empty_preview_uses_inspection_material_instead_of_plain_black`, `test_solid_color_edge_cleanup_controls_are_collapsed_by_default`, `test_export_section_groups_path_options_and_actions_by_risk`, and `test_export_current_is_primary_and_export_all_is_secondary`.
5. If the UI is accepted, decide the release path:
   - merge branch back to `master`
   - rebuild exe with PyInstaller including `assets/app-logo.png`
   - publish a follow-up release/tag
6. Keep DDS deferred unless the user explicitly resumes it.

## Handoff Notes

Start here: `unmult_tool.py`, especially `UnmultApp._build_ui`, `_build_toolbar`, `_build_settings_section`, `_build_settings_sticky_bar`, `_build_toast`, `show_toast`, `process_image`, `remove_solid_color_background`, and the context-menu methods.
For preview layout/zoom/pan, start at `UnmultApp._build_preview_area`, `_display_preview_image`, `zoom_preview`, `fit_preview_to_canvas`, and `_drag_preview_pan`.
For the latest numeric-entry/zoom fix, start at `UnmultApp._commit_setting_entry_on_click`, `_is_setting_entry_click_target`, `_add_slider`, and `_run_scheduled_preview_update`.
For the latest selection/halo fix, start at `UnmultApp._build_file_list_section`, `UnmultApp.selected_file_index`, `_dominant_key_channel`, and `remove_solid_color_background`.

Do not redo:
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
- The release exe does not contain this branch's changes until a new exe is packaged and uploaded.
- Pure-color mode is advanced matting; it is basic key-color removal with tolerance and softness.
- Pure-color edge cleanup is lossless; aggressive `收边`/裁切 can shrink thin semi-transparent details.
- UI/logo are accepted by the user until they visually review them.
