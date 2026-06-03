# Transparent Batch Tool Updates Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Rename the UI to `透明批处理工具`, add faster file/preview context actions, add a basic solid-color removal mode, and integrate a generated app logo.

**Architecture:** Keep the existing single-file Tkinter/Pillow structure for this release. Extend `UnmultSettings` with a processing mode and solid-color parameters, then route both preview and export through the same `process_image` dispatcher so CLI, GUI preview, batch export, and single-image export stay consistent.

**Tech Stack:** Python, Tkinter/ttk, Pillow, unittest, PyInstaller later when a release build is requested.

---

### Task 1: Context Actions And Output Folder Shortcut

**Files:**
- Modify: `unmult_tool.py`
- Test: `tests/test_unmult_tool.py`

- [ ] **Step 1: Write failing UI behavior tests**

Add tests that call `remove_selected_file()`, `process_selected_file()`, and `open_output_dir()` directly:

```python
def test_remove_selected_file_removes_only_current_selection(self):
    app = UnmultApp()
    try:
        app.files = [Path("first.png"), Path("second.png")]
        app.refresh_file_list()
        app.file_list.selection_set(1)

        app.remove_selected_file()

        self.assertEqual(app.files, [Path("first.png")])
        self.assertEqual(app.preview_position.get(), "0 / 1")
    finally:
        self.destroy_app(app)
```

- [ ] **Step 2: Verify the tests fail for missing methods**

Run: `python -m unittest tests.test_unmult_tool`

Expected: FAIL with `AttributeError` for the new methods.

- [ ] **Step 3: Implement minimal UI actions**

Add `remove_selected_file`, `process_selected_file`, `open_output_dir`, file-list context menu, preview context menu, and move `清空列表` into the file-list section beside `移除选中`.

- [ ] **Step 4: Verify the tests pass**

Run:

```powershell
python -m unittest tests.test_unmult_tool
python -m py_compile unmult_tool.py
```

- [ ] **Step 5: Commit**

```powershell
git add unmult_tool.py tests/test_unmult_tool.py
git commit -m "Add context actions and output folder shortcut"
```

### Task 2: Rename Visible App Text

**Files:**
- Modify: `unmult_tool.py`
- Modify: `README.md`
- Test: `tests/test_unmult_tool.py`

- [ ] **Step 1: Write failing rename tests**

Add tests that assert the window title and About title use `透明批处理工具`.

- [ ] **Step 2: Verify the rename tests fail**

Run: `python -m unittest tests.test_unmult_tool`

Expected: FAIL because the app still says `Unmult 去黑批处理工具` or `Unmult Batch Tool`.

- [ ] **Step 3: Rename user-facing text**

Update window title, About title/content, help text, README heading/description, and CLI description where appropriate. Keep repository name and executable name unchanged.

- [ ] **Step 4: Verify**

Run:

```powershell
python -m unittest tests.test_unmult_tool
python -m py_compile unmult_tool.py
```

- [ ] **Step 5: Commit**

```powershell
git add unmult_tool.py README.md tests/test_unmult_tool.py
git commit -m "Rename UI to transparent batch tool"
```

### Task 3: Solid Color Removal Mode

**Files:**
- Modify: `unmult_tool.py`
- Test: `tests/test_unmult_tool.py`

- [ ] **Step 1: Write failing algorithm tests**

Add tests for a green pixel becoming transparent, a red pixel staying opaque, and a near-green edge becoming partially transparent when softness is enabled.

- [ ] **Step 2: Verify algorithm tests fail**

Run: `python -m unittest tests.test_unmult_tool`

Expected: FAIL because no solid-color removal dispatcher exists yet.

- [ ] **Step 3: Implement processing dispatcher**

Add mode constants for `unmult` and `solid`, extend `UnmultSettings` with `processing_mode`, `key_color`, `color_tolerance`, and `color_softness`, add `remove_solid_color_background`, and route `process_images` plus preview through `process_image`.

- [ ] **Step 4: Add GUI controls**

Add a mode selector in the settings section, hide/show mode-specific controls as a compact section, and wire presets `绿`, `蓝`, `白`, `黑` plus hex input. Keep the first version focused on tolerance and softness only.

- [ ] **Step 5: Verify**

Run:

```powershell
python -m unittest tests.test_unmult_tool
python -m py_compile unmult_tool.py
```

- [ ] **Step 6: Commit**

```powershell
git add unmult_tool.py tests/test_unmult_tool.py
git commit -m "Add solid color removal mode"
```

### Task 4: Generated Logo Asset

**Files:**
- Create: `assets/app-logo.png`
- Modify: `unmult_tool.py`
- Modify: `README.md`

- [ ] **Step 1: Generate logo concept**

Use built-in image generation, pick the cleanest mark, and copy the final project-bound PNG to `assets/app-logo.png`.

- [ ] **Step 2: Wire app icon when available**

Load `assets/app-logo.png` with Pillow/ImageTk and call `root.iconphoto(True, ...)` without breaking source or packaged runs if the file is missing.

- [ ] **Step 3: Verify**

Run:

```powershell
python -m unittest tests.test_unmult_tool
python -m py_compile unmult_tool.py
```

- [ ] **Step 4: Commit**

```powershell
git add assets/app-logo.png unmult_tool.py README.md
git commit -m "Add generated transparent batch tool logo"
```

### Task 5: Documentation And Ledger

**Files:**
- Modify: `README.md`
- Modify: `PROJECT_STATUS.md`
- Modify: `NEXT_ACTIONS.md`
- Modify: `DECISIONS.md`

- [ ] **Step 1: Update docs and project ledger**

Document `透明批处理工具`, pure-color removal limits, context actions, and the fact that DDS remains deferred.

- [ ] **Step 2: Final verification**

Run:

```powershell
python -m unittest tests.test_unmult_tool
python -m py_compile unmult_tool.py
```

Run a GUI smoke check by creating `UnmultApp`, calling `update_idletasks()`, and verifying the new context menus and open-output-folder button attributes exist.

- [ ] **Step 3: Commit**

```powershell
git add README.md PROJECT_STATUS.md NEXT_ACTIONS.md DECISIONS.md tests/test_unmult_tool.py unmult_tool.py
git commit -m "Document transparent batch tool update checkpoint"
```
