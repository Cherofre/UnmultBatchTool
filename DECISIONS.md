## Active Decisions

### 2026-07-17: Publish v1.1.0 without Authenticode signing

Status: active

Decision: Accept and publish the Windows `v1.1.0` executable with Authenticode status `NotSigned`. Keep the unsigned/SmartScreen warning visible in release documentation and build metadata.

Reason: The user explicitly accepted the unsigned executable on 2026-07-17. Code signing is therefore no longer a release gate for v1.1.0.

### 2026-07-16: Prepare the next feature release as v1.1.0

Status: active

Decision: Set `APP_VERSION` and release documentation to `1.1.0`; keep public `v1.0.0` untouched until the user explicitly authorizes merge, push, tag, and GitHub Release creation.

Reason: The current branch contains substantial compatible features beyond the already-published 1.0.0 line, so a minor-version release is the smallest correct version step.

### 2026-07-16: Require Pillow 12.3.0 for release builds

Status: active

Decision: Pin runtime/build Pillow to `12.3.0` and do not publish a candidate built with `12.2.0` or older.

Reason: OSV returned eight 2026 advisories for Pillow 12.2.0, all fixed in 12.3.0; an image-processing tool accepts untrusted image inputs and should not knowingly ship the affected decoder version.

### 2026-07-16: Use an isolated, audited Windows release script

Status: active

Decision: Build Windows x64 candidates with `scripts/build_release.ps1` and `requirements-build.txt`. The script must include the app logo and Windows version metadata, rely on the platform-specific tkinterdnd2 hook instead of `--collect-all`, collect license texts, run package smokes, and emit versioned exe/ZIP/SHA-256 assets.

Reason: The ignored local spec files are not reproducible repository configuration, the old command omitted `assets/app-logo.png`, and `--collect-all tkinterdnd2` unnecessarily bundled other operating systems and architectures.

### 2026-07-16: Leave project licensing and code signing to the owner

Status: superseded

Decision: Record the missing project `LICENSE` and unsigned Authenticode state as release gates, but do not choose a license or signing identity without explicit user direction.

Reason: Both choices carry legal/identity consequences outside a technical release-preparation change.

Superseded by: The user accepted an unsigned v1.1.0 build on 2026-07-17. Project licensing remains the only unresolved owner-level release gate.

### 2026-06-02: Use phased local git checkpoints

Status: active

Decision: Treat this as an active build project and commit stable phases locally.

Reason: The tool is being reconstructed and redesigned incrementally; local checkpoints make it easy to roll back.

### 2026-06-02: Keep `AGENTS.md` untouched

Status: active

Decision: Do not create or edit `AGENTS.md` unless the user explicitly asks.

Reason: Project instructions say not to edit `AGENTS.md` again.

### 2026-06-02: Rebuild UI in Tkinter for now

Status: active

Decision: Keep the desktop UI in Tkinter during the next restyle unless the user chooses a larger rewrite.

Reason: Existing source is a compact Tkinter app; staying in Tkinter keeps packaging and iteration simple.

### 2026-06-02: Professional light UI restyle scope

Status: active

Decision: Restyle the source UI with a professional light tool-panel look, without adding new workflow features or rebuilding the exe in this phase.

Reason: The user chose appearance/layout first, pure Tkinter, and source-only delivery for this phase.

### 2026-06-02: Use custom Canvas buttons for polish

Status: active

Decision: Use Canvas-drawn rounded buttons for the main source UI instead of standard `ttk.Button` widgets.

Reason: The user feedback showed the first restyle still looked too close to old Windows controls; Canvas buttons give more control over flat backgrounds, borders, hover states, and the primary action style while staying in pure Tkinter.

### 2026-06-02: Follow red-box reference layout

Status: active

Decision: Use a toolbar-first layout without a large in-window title; keep upload, file list, and adjustment parameters on the left; place preview controls above the preview and export settings below it.

Reason: The user clarified that the generated/reference UI placed key controls around the preview, and the prior left-column-only layout clipped lower controls in the default window.

### 2026-06-03: Use custom Canvas sliders for visibility

Status: active

Decision: Use Canvas-drawn sliders for black point, white point, and Gamma instead of standard `tk.Scale`.

Reason: On Windows the default `tk.Scale` slider handle was too low-contrast against the light panel, making the adjustment controls hard to read.

### 2026-06-03: Original preview compare is momentary

Status: active

Decision: The preview "对比" control is a momentary hold interaction: press shows the original image and release restores the processed preview.

Reason: The user asked for clicking or holding to view the original, with release cancelling the comparison.

### 2026-06-03: Defer DDS support

Status: active

Decision: Keep DDS out of the supported input list for now.

Reason: DDS support depends on the specific compression/container variant, so the user chose to postpone it and work on other safety issues first.

### 2026-06-03: Protect current batch inputs during overwrite export

Status: active

Decision: In overwrite mode, allow replacing old output PNG files but never write to a path that matches any current batch input; use numbered fallback names for same-stem collisions.

Reason: The overwrite checkbox should not risk destroying source artwork or silently replacing another item from the same batch.

### 2026-06-03: Scale 16-bit grayscale PNGs by bit depth

Status: active

Decision: Convert `I;16` grayscale PNGs to 8-bit RGBA by dividing channel values by 256 before previewing or unmult processing.

Reason: Direct Pillow conversion clips most 16-bit values to white; bit-depth scaling preserves predictable texture values without introducing auto-contrast.

### 2026-06-03: Keep UI preview lightweight

Status: active

Decision: Cap the source UI preview image at 512px on the longest edge, and schedule list-selection preview processing instead of running it synchronously in the selection callback.

Reason: Large textures can still be processed at full resolution for export, but file-list navigation should remain responsive.

### 2026-06-03: Use public GitHub Releases for update checks

Status: active

Decision: Publish the source release to `Cherofre/UnmultBatchTool` and point the About-window update check at GitHub Releases.

Reason: A public releases endpoint lets the desktop tool check for updates without embedding credentials.

### 2026-06-03: Keep source-only delivery until packaging stage

Status: superseded

Decision: Treat the current UI and behavior changes as source-only until a fresh exe is built.

Reason: The existing `UnmultBatchTool.exe` is an old binary and does not contain the reconstructed source changes.

### 2026-06-03: Ship executable as release asset, not tracked source

Status: active

Decision: Remove the old tracked `UnmultBatchTool.exe` from git, ignore root-level exe artifacts, and publish the freshly built Windows executable only as a GitHub Release asset.

Reason: The repository should stay source-first, while users still get a direct Windows download from the release page.

### 2026-06-03: Rename visible app to 透明批处理工具

Status: active

Decision: Use `透明批处理工具` as the visible window/about/README name, without an extra subtitle. Keep the repository name, current release asset name, and existing `UnmultSettings`/`UnmultApp` code identifiers unchanged for this branch.

Reason: The app now handles black matte removal and pure-color removal, so `去黑批处理` is too narrow. Renaming only visible text avoids disrupting the existing GitHub release chain until a later packaging/release decision.

### 2026-06-03: Keep pure-color removal basic

Status: active

Decision: Add `纯色去除` as a separate processing mode with key color, tolerance, and edge softness. Do not add DDS, advanced despill, semantic matting, or complex chroma-key controls in this phase.

Reason: The user asked to add a basic solid-color removal mode and noted the more complex parts are hard to handle. A focused color-distance alpha estimate is testable and fits the current Tkinter tool.

### 2026-06-03: Put destructive list actions near the list

Status: active

Decision: Move `清空列表` out of the top toolbar into the file-list section and add `移除选中`. Add context menus on both the file list and preview canvas for single-image processing, removal, and folder actions.

Reason: Clearing/removing files is scoped to the list, and right-click actions reduce navigation friction for repeated asset cleanup.

### 2026-06-03: Use generated PNG logo as source asset

Status: active

Decision: Use image generation to create a logo concept, remove its chroma-key background locally, save the final transparent PNG as `assets/app-logo.png`, and load it as the Tk window icon when present.

Reason: The user requested a generated logo. Keeping the final logo as a project asset makes source runs show the new identity while avoiding binary exe churn until the next packaging phase.

### 2026-06-03: Use Canvas for preview navigation

Status: active

Decision: Replace the preview `Label` display surface with a `tk.Canvas`, while keeping the existing processed-preview cache and image-processing pipeline. Add mouse-wheel zoom, left-button pan, double-click fit, and a light themed zoom control group aligned beside `对比`.

Reason: A Label can show the preview but cannot provide comfortable zoom/pan interaction. Canvas gives stable image coordinates without changing export behavior, and keeping zoom controls in the existing operation row preserves the app's light tool-panel theme.

### 2026-06-03: Reverse-composite pure-color edges

Status: active

Decision: For `纯色去除`, decontaminate semi-transparent edge RGB by reverse-compositing against the selected key color after estimating alpha.

Reason: The earlier pure-color mode made edge alpha partially transparent but left green/blue RGB in the edge pixels, causing visible colored fringes on dark backgrounds. Reverse compositing reduces this residual without adding complex matting controls.

### 2026-06-03: Expose basic edge cleanup sliders

Status: active

Decision: Add `收边`, `低透明裁切`, and `色边净化` as explicit pure-color cleanup controls, with conservative defaults of `1`, `12`, and `100`.

Reason: Residual green/blue edge pixels can remain after distance-based keying. A small alpha erosion, low-alpha cutoff, and adjustable fringe cleanup are understandable controls for artists and stay within the current basic color-keying scope.

### 2026-06-03: Track the active numeric setting entry

Status: active

Decision: Numeric slider entry boxes remember the active edited entry and commit it on Enter, FocusOut, or preview/blank-area clicks instead of relying only on `root.focus_get()`.

Reason: Tk focus state can be unreliable when clicking non-focusable surfaces, which made manual numeric input feel unfinished unless another entry box was clicked.

### 2026-06-03: Scroll settings instead of shrinking file list

Status: active

Decision: Keep the left file list browsable in solid-color mode by giving the settings card an internal scroll area when its controls exceed the available sidebar height.

Reason: The file list is the main navigation surface. Adding pure-color edge cleanup sliders made the settings card taller and grid layout shrank the file list to about one row at the default window size.

### 2026-06-03: Use per-file processing mode labels for mixed batches

Status: active

Decision: For batches that mix black-background and pure-color assets, add per-file mode labels in the file list and actions to mark selected files as `黑底` or `纯色`.

Reason: A global mode is simple but cannot handle mixed batches. Automatic detection is risky for game textures, while manual per-file labels are predictable and make preview, single-file processing, and batch export share the same routing.

### 2026-06-03: Treat settings panel as an explicit draft editor

Status: active

Decision: Parameter edits affect the preview immediately but only bind to an image after `保存到当前图`, `套用到选中`, or `保存并导出当前`.

Reason: Artists may rough in settings, apply them to a batch, then fine-tune individual images. Explicit save avoids accidentally changing a file's stored settings while browsing.

### 2026-06-03: Use dark graphite theme with orange accent

Status: active

Decision: Restyle the source UI around dark graphite surfaces and restrained orange highlights, while preserving the existing toolbar/sidebar/preview/export layout.

Reason: The user's reference points to a professional game-art tool feel. The dark workbench theme also suits texture inspection better than the previous light panel style.

### 2026-06-03: Polish dark workbench readability and control shape

Status: active

Decision: Use `Microsoft YaHei UI` for clearer Chinese text, keep primary/muted/title colors at stronger dark-mode contrast, render section titles as warm heading text with a short orange accent rule, remove arrow elements from vertical scrollbars, and make the preview zoom controls flat dark square buttons aligned beside `对比`.

Reason: The user said the dark UI still did not match the generated reference closely enough: text looked unclear, title color was wrong, and the wheel/zoom/scroll control colors and form felt off.

### 2026-06-03: Use restrained rounded dark controls

Status: active

Decision: Add shared radius tokens and apply restrained rounding to major dark workbench surfaces and controls: 12px panels, 9px buttons, 8px input/list/control shells, and 10px drop zones. Keep the preview canvas and scrollbars visually clean instead of turning the whole app into pill-shaped controls.

Reason: The user requested a rounded style after the dark workbench polish. Moderate radii match the reference-like tool feel while preserving the dense, professional texture-processing workflow.

### 2026-06-03: Remove redundant upload panel and keep native window chrome

Status: active

Decision: Remove the separate upload/drop-zone module because drag-and-drop is supported across the app; move `递归子文件夹` to the top toolbar. For the native Windows title bar, request DWM dark title-bar/caption colors using the real `wm frame` handle instead of replacing the window with a borderless custom chrome.

Reason: The user pointed out the upload drop zone duplicated whole-app drag-and-drop and that the white title bar broke the dark style. DWM preserves normal Windows move/minimize/maximize behavior while improving visual match when the OS supports it.

### 2026-06-03: Use floating toast and sticky settings work strip

Status: active

Decision: Remove the bottom status bar from the layout. Keep existing `status` updates as a floating toast that can be closed, auto-dismisses, and caps long messages to the window. Keep the settings mode switch sticky at the top of the settings panel, but place smaller `保存当前` / `套用选中` actions in the settings title row. Export-specific actions stay in the export section.

Reason: The bottom notification strip consumed layout space without helping the workbench flow. The mode switch affects which controls are visible and should remain sticky, while save/apply are secondary parameter actions and read better as compact title-row controls.

### 2026-06-03: Use resizable pane layout and preview stage

Status: active

Decision: Replace the fixed left sidebar/content grid with Tk `PanedWindow` splitters: one horizontal split between sidebar and preview/export, and one vertical split between file list and adjustment settings. Keep the top toolbar as a lightweight command rail, and wrap the preview canvas in a dark stage/well.

Reason: The prior layout left an awkward blank toolbar band, gave all extra sidebar height to the file list, and made the preview read as a raw black rectangle. Resizable panes let artists allocate space to the image list, parameters, or preview as needed while giving the canvas a clearer workbench surface.

### 2026-06-04: Blend sidebar splitters with panel surface

Status: active

Decision: Use `panel_bg` for the sidebar `PanedWindow`, its file/settings pane hosts, and the rounded section parent surface. Keep the main left/right splitter visually separated from the preview workspace, but avoid `app_bg` inside the sidebar stack.

Reason: The user pointed out that the sidebar file/settings divider and rounded card corners still looked like hard black bars or square cutouts. Matching the splitter and parent surface to the sidebar panel color preserves the draggable layout while making the rounded sections feel embedded.

### 2026-06-04: Draw preview black surface as a rounded backdrop

Status: active

Decision: Use `panel_bg` for the main splitter/right workspace and keep the Tk Canvas itself on `preview_stage_bg`; draw the black preview surface as a rounded Canvas backdrop with a soft outline.

Reason: Tk Canvas widgets are rectangular, so using black as the widget background made the preview look like a hard square block even inside a rounded stage. Drawing the black area inside the Canvas lets the outer corners blend with the stage and panel surfaces without replacing the existing zoom/pan preview architecture.

### 2026-06-04: Use Impeccable product context for UI critique

Status: active

Decision: Add `PRODUCT.md` with a product-register brief for the Tkinter workbench and archive the Impeccable critique snapshot under `.impeccable/critique/`.

Reason: The user asked for `$impeccable` review, and the skill requires product context before critique. Keeping the context and snapshot in the repo makes future `layout`, `distill`, `onboard`, or `polish` passes start from the same design intent instead of re-inferring it from chat history.

### 2026-06-04: Apply Impeccable UI polish selections

Status: active

Decision: Address all critique priority areas in the source UI, but keep the parameter simplification scoped to folding only the pure-color advanced edge cleanup controls. Make `保存并导出当前` the primary export action and demote `导出全部` to secondary.

Reason: The user chose to do all critique items, specifically chose `只折叠高级边缘修正`, and chose `保存并导出当前` as the emphasized action. This preserves the workbench's single-image fine-tuning flow while keeping batch export available.

### 2026-06-04: Prefer plain-language labels and disclosure affordances

Status: active

Decision: Use `包含子文件夹` instead of `递归子文件夹`, and render `边缘修正` as a disclosure row with a chevron and hint text rather than a plain button.

Reason: The user pointed out that non-technical users may not understand `递归`, and that the previous `边缘修正` control did not communicate that more controls were hidden behind it.

### 2026-06-04: Preserve viewport during parameter edits

Status: active

Decision: Treat rounded numeric entry shells as part of the active setting editor, and make slider/numeric-entry preview refreshes redraw the processed image without resetting preview zoom, pan, or manual-fit state.

Reason: Artists need to zoom into an edge and adjust parameters in place. Clicking inside the rounded number field should not be interpreted as leaving the editor, and parameter updates should not refit the canvas unless the user explicitly switches image or asks to fit.

### 2026-06-04: Keep file selection independent from text selection

Status: active

Decision: Set the file list `exportselection` to false and use the active row as a fallback when list selection is temporarily empty.

Reason: Tk listboxes can export their selected row to the same selection mechanism used by entry text selection. Drag-selecting numbers can therefore clear the file-list selection and make the app fall back to the first file.

### 2026-06-04: Suppress key-colored halos before using hard edge contraction

Status: active

Decision: For solid-color removal, use `色边净化` to suppress alpha and neutralize the key channel on strongly key-dominant dark halo pixels that distance-based matching misses. Keep `收边` as an optional hard alpha contraction rather than the primary way to remove residual green/blue edges.

Reason: High `收边` is a MinFilter-style alpha erosion and will eat thin art details. The user's sample shows dark green spill left by semi-transparent edges, which is better handled by key-hue spill suppression than by cutting more of the silhouette.
