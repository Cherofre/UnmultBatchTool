# Dark Workbench UI Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Turn the current global-mode batch tool into a dark, orange-accented transparency workbench with per-image saved settings, selected-file application, single-image export, and mixed-mode batch export.

**Architecture:** Keep the existing single-file Tkinter application and test module. Add a small per-file settings store inside `UnmultApp`, keep the parameter panel as a draft editor, and route preview/export through the selected file's saved settings when available. Restyle via centralized `UI_COLORS`, `UI_FONTS`, and existing custom Canvas controls instead of adding a theme library.

**Tech Stack:** Python, Tkinter/ttk, Pillow, unittest.

---

### Task 1: Per-File Saved Settings

**Files:**
- Modify: `unmult_tool.py`
- Test: `tests/test_unmult_tool.py`

- [ ] Add tests that selecting a file can save the current UI settings to that path, that the file list displays a mode/status prefix, and that selecting a saved file restores its settings into the draft editor.
- [ ] Add `self.file_settings: dict[Path, UnmultSettings] = {}` and helpers `settings_for_file(path)`, `save_current_settings_to_selected_file()`, and `load_settings_into_ui(settings)`.
- [ ] Update `refresh_file_list()` to render display rows with prefixes such as `[未保存][黑底] name.png`, `[已保存][纯色] name.png`.
- [ ] Update list-selection preview loading so saved settings are loaded into the UI before preview generation.
- [ ] Verify with `python -m unittest tests.test_unmult_tool` and commit `Add per-file workbench settings`.

### Task 2: Apply And Export Workbench Actions

**Files:**
- Modify: `unmult_tool.py`
- Test: `tests/test_unmult_tool.py`

- [ ] Add tests for applying the current draft settings to all selected files, saving and exporting the current file, and batch export choosing each file's saved mode.
- [ ] Add workbench actions: `保存到当前图`, `套用到选中`, `保存并导出当前`, and keep `导出全部` as the batch action.
- [ ] Change `process_selected_file()` into a current-file export path that saves the draft first, writes one output PNG, reports status, and advances to the next file when possible.
- [ ] Change batch export to use per-file saved settings; if a file has no saved settings, use the current draft settings and mark this in the completion status.
- [ ] Verify with `python -m unittest tests.test_unmult_tool`, `python -m py_compile unmult_tool.py`, GUI smoke, and commit `Add workbench save and export actions`.

### Task 3: Dark Orange Workbench Theme

**Files:**
- Modify: `unmult_tool.py`
- Test: `tests/test_unmult_tool.py`

- [ ] Add tests that the root, panels, preview, file list, slider tracks, and primary buttons use dark theme tokens and orange accent tokens.
- [ ] Replace the light color system with dark graphite tokens: app background, panel surfaces, card surfaces, field backgrounds, preview black, borders, text, muted text, orange accent, accent hover/pressed, selection, slider track/fill/handle.
- [ ] Rebalance Canvas button palettes so primary actions use orange, secondary actions use dark raised surfaces, and selected mode tags remain readable.
- [ ] Keep the current layout shape, but tune paddings and borders so it reads as a compact desktop workbench rather than a landing page.
- [ ] Verify with tests, py_compile, and a screenshot/GUI smoke at 1280x800, then commit `Restyle app as dark orange workbench`.

### Task 4: Documentation And Handoff

**Files:**
- Modify: `README.md`
- Modify: `PROJECT_STATUS.md`
- Modify: `NEXT_ACTIONS.md`
- Modify: `DECISIONS.md`

- [ ] Document the workbench workflow: edit draft, save to current image, apply to selected images, save/export current, export all.
- [ ] Record that mixed black/solid batch export is handled by per-file saved settings.
- [ ] Record verification evidence and packaging risk: release exe does not include this branch until rebuilt.
- [ ] Run `python -m unittest tests.test_unmult_tool`, `python -m py_compile unmult_tool.py`, and `git diff --check`, then commit `Document dark workbench checkpoint`.
