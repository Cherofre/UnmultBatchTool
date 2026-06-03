## Now

1. Run final source verification for branch `codex/transparent-tool-updates`:
   - `python -m unittest tests.test_unmult_tool`
   - `python -m py_compile unmult_tool.py`
   - GUI smoke that initializes `UnmultApp`, switches to pure-color mode, checks context-menu/button attributes, and confirms the file list remains browsable.
2. Let the user visually review the source UI:
   - new app name `透明批处理工具`
   - file-list `移除选中` / `清空列表`
   - file-list and preview right-click menus
   - top `打开输出文件夹`
   - black vs pure-color mode switching
   - generated app logo
   - preview canvas mouse-wheel zoom, left-button pan, and light zoom controls aligned beside `对比`
   - pure-color edge cleanup on green/blue background samples
   - numeric entries committing on Enter and on preview/blank-area clicks
   - pure-color mode keeps the file list visible, with the settings area scrolling if needed
3. If accepted, decide the release path:
   - merge branch back to `master`
   - rebuild exe with PyInstaller including `assets/app-logo.png`
   - publish a follow-up release/tag
4. Confirm mixed-mode batch design:
   - recommended direction: per-file mode labels in the file list, e.g. `[黑底]` and `[纯色]`
   - add right-click/bulk actions to mark selected files as black-background or pure-color
   - preview, single-image processing, and batch export should use each file's assigned mode
5. Keep DDS deferred unless the user explicitly resumes it.

## Handoff Notes

Start here: `unmult_tool.py`, especially `UnmultApp._build_settings_section`, `process_image`, `remove_solid_color_background`, and the context-menu methods.
For preview zoom/pan, start at `UnmultApp._build_preview_area`, `_display_preview_image`, `zoom_preview`, `fit_preview_to_canvas`, and `_drag_preview_pan`.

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

Verify next:
- Run the final verification commands listed above.
- If packaging is requested, verify the built exe separately; do not assume source tests prove packaged asset inclusion.
- For preview behavior, manually check mouse-wheel zoom, left-button drag pan, double-click fit, and the zoom control row beside `对比` on a real image.
- For pure-color mode, manually check a green/blue background sample on a dark preview background to confirm edge color residual is reduced.
- For numeric inputs, manually type a value and confirm both Enter and clicking the preview apply the value.
- For solid-color layout, switch to `纯色去除` at `1280x800` and confirm the file list still shows multiple rows.
- For mixed-mode batch, get user approval before implementation; current source still uses the current global mode for batch export.

Do not claim:
- The release exe contains this branch's changes until a new exe is packaged and uploaded.
- Pure-color mode is advanced matting; it is basic key-color removal with tolerance and softness.
- Pure-color edge cleanup is lossless; aggressive `收边`/裁切 can shrink thin semi-transparent details.
- Mixed black/solid batch processing exists only as a proposed design until implemented and tested.
- UI/logo are accepted by the user until they visually review them.
