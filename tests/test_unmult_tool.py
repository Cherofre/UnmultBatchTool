import unittest
import time
from tempfile import TemporaryDirectory
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from PIL import Image

import unmult_tool
from unmult_tool import (
    APP_VERSION,
    PROCESSING_MODE_SOLID,
    PREVIEW_EMPTY_TEXT,
    PREVIEW_MAX_EDGE,
    UI_COLORS,
    UI_RADII,
    UnmultSettings,
    UnmultApp,
    check_update_status,
    is_newer_version,
    make_preview_source,
    parse_dropped_paths,
    process_images,
    unmult_image,
)


class UnmultToolTests(unittest.TestCase):
    def destroy_app(self, app):
        if app.preview_job is not None:
            app.root.after_cancel(app.preview_job)
        if getattr(app, "toast_after_job", None) is not None:
            app.root.after_cancel(app.toast_after_job)
        if app.worker_poll_job is not None:
            app.root.after_cancel(app.worker_poll_job)
        app.root.destroy()

    def test_parse_dropped_paths_handles_multiple_tk_paths(self):
        def splitlist(data):
            self.assertEqual(data, "{D:/素材/a b.png} D:/素材/c.png")
            return ("D:/素材/a b.png", "D:/素材/c.png")

        paths = parse_dropped_paths("{D:/素材/a b.png} D:/素材/c.png", splitlist)

        self.assertEqual(paths, [Path("D:/素材/a b.png"), Path("D:/素材/c.png")])

    def test_app_version_is_release_version(self):
        self.assertEqual(APP_VERSION, "1.1.0")

    def test_is_newer_version_normalizes_release_tags(self):
        self.assertTrue(is_newer_version("v1.0.1", "1.0.0"))
        self.assertFalse(is_newer_version("v1.0.0", "1.0.0"))

    def test_check_update_status_reports_available_release(self):
        title, message = check_update_status(
            "1.0.0",
            lambda: {
                "tag_name": "v1.0.1",
                "html_url": "https://example.test/releases/v1.0.1",
            },
        )

        self.assertEqual(title, "发现新版本")
        self.assertIn("1.0.1", message)
        self.assertIn("https://example.test/releases/v1.0.1", message)

    def test_check_update_status_reports_current_release(self):
        title, message = check_update_status(
            "1.0.0",
            lambda: {"tag_name": "v1.0.0"},
        )

        self.assertEqual(title, "已是最新版本")
        self.assertIn("1.0.0", message)

    def test_check_for_updates_queues_result_for_main_thread(self):
        class ImmediateThread:
            def __init__(self, target, daemon):
                self.target = target

            def start(self):
                self.target()

        app = UnmultApp()
        try:
            with patch("unmult_tool.threading.Thread", ImmediateThread), patch(
                "unmult_tool.check_update_status",
                return_value=("发现新版本", "可下载 v1.2.0"),
            ):
                app.check_for_updates()

            kind, payload = app.worker_queue.get_nowait()
            self.assertEqual(kind, "update_result")
            self.assertEqual(payload, ("发现新版本", "可下载 v1.2.0"))
        finally:
            self.destroy_app(app)

    def test_make_preview_source_downsamples_large_images_without_mutating_original(self):
        image = Image.new("RGBA", (3000, 1200), (128, 64, 32, 255))

        preview = make_preview_source(image, max_edge=900)

        self.assertEqual(image.size, (3000, 1200))
        self.assertEqual(max(preview.size), 900)
        self.assertEqual(preview.mode, "RGBA")

    def test_make_preview_source_default_keeps_click_preview_lightweight(self):
        image = Image.new("RGBA", (3000, 1200), (128, 64, 32, 255))

        preview = make_preview_source(image)

        self.assertLessEqual(max(preview.size), PREVIEW_MAX_EDGE)
        self.assertEqual(PREVIEW_MAX_EDGE, 512)

    def test_make_preview_source_scales_16_bit_grayscale_png_to_8_bit(self):
        image = Image.new("I;16", (3, 1))
        image.putpixel((0, 0), 0)
        image.putpixel((1, 0), 32768)
        image.putpixel((2, 0), 65535)

        preview = make_preview_source(image, max_edge=900)

        self.assertEqual(preview.mode, "RGBA")
        self.assertEqual(preview.getpixel((0, 0)), (0, 0, 0, 255))
        self.assertEqual(preview.getpixel((1, 0)), (128, 128, 128, 255))
        self.assertEqual(preview.getpixel((2, 0)), (255, 255, 255, 255))

    def test_unmult_image_scales_16_bit_grayscale_before_alpha_estimate(self):
        image = Image.new("I;16", (1, 1))
        image.putpixel((0, 0), 32768)

        output = unmult_image(image, UnmultSettings())

        self.assertEqual(output.getpixel((0, 0)), (255, 255, 255, 128))

    def test_process_image_removes_exact_solid_key_color(self):
        image = Image.new("RGBA", (2, 1))
        image.putpixel((0, 0), (0, 255, 0, 255))
        image.putpixel((1, 0), (255, 0, 0, 255))
        settings = UnmultSettings(
            processing_mode="solid",
            key_color="#00ff00",
            color_tolerance=8,
            color_softness=0,
            edge_contract=0,
            alpha_cutoff=0,
        )

        output = unmult_tool.process_image(image, settings)

        self.assertEqual(output.getpixel((0, 0)), (0, 0, 0, 0))
        self.assertEqual(output.getpixel((1, 0)), (255, 0, 0, 255))

    def test_process_image_softens_near_solid_key_edges(self):
        image = Image.new("RGBA", (1, 1), (0, 230, 0, 255))
        settings = UnmultSettings(
            processing_mode="solid",
            key_color="#00ff00",
            color_tolerance=10,
            color_softness=30,
            edge_contract=0,
            alpha_cutoff=0,
        )

        output = unmult_tool.process_image(image, settings)

        r, g, b, alpha = output.getpixel((0, 0))
        self.assertGreaterEqual(g, r)
        self.assertGreaterEqual(g, b)
        self.assertGreater(alpha, 0)
        self.assertLess(alpha, 255)

    def test_process_image_decontaminates_solid_color_edge_rgb(self):
        image = Image.new("RGBA", (1, 1), (10, 220, 10, 255))
        settings = UnmultSettings(
            processing_mode="solid",
            key_color="#00ff00",
            color_tolerance=24,
            color_softness=32,
            edge_contract=0,
            alpha_cutoff=0,
        )

        output = unmult_tool.process_image(image, settings)

        r, g, b, alpha = output.getpixel((0, 0))
        self.assertGreater(alpha, 0)
        self.assertLess(alpha, 255)
        self.assertLess(g, 180)
        self.assertGreaterEqual(r, 20)
        self.assertGreaterEqual(b, 20)

    def test_process_image_suppresses_dark_key_halo_without_edge_contract(self):
        image = Image.new("RGBA", (2, 1))
        image.putpixel((0, 0), (0, 86, 0, 255))
        image.putpixel((1, 0), (74, 76, 75, 255))
        settings = UnmultSettings(
            processing_mode="solid",
            key_color="#00ff00",
            color_tolerance=24,
            color_softness=32,
            edge_contract=0,
            alpha_cutoff=0,
            fringe_cleanup=100,
        )

        output = unmult_tool.process_image(image, settings)

        halo_r, halo_g, halo_b, halo_alpha = output.getpixel((0, 0))
        self.assertLess(halo_alpha, 32)
        self.assertLessEqual(halo_g, max(halo_r, halo_b) + 2)
        self.assertEqual(output.getpixel((1, 0)), (74, 76, 75, 255))

    def test_process_image_cuts_low_alpha_solid_color_edges(self):
        image = Image.new("RGBA", (2, 1))
        image.putpixel((0, 0), (0, 235, 0, 255))
        image.putpixel((1, 0), (255, 0, 0, 255))
        settings = UnmultSettings(
            processing_mode="solid",
            key_color="#00ff00",
            color_tolerance=10,
            color_softness=80,
            edge_contract=0,
            alpha_cutoff=96,
        )

        output = unmult_tool.process_image(image, settings)

        self.assertEqual(output.getpixel((0, 0))[3], 0)
        self.assertEqual(output.getpixel((1, 0))[3], 255)

    def test_process_image_contracts_solid_color_alpha_edge(self):
        image = Image.new("RGBA", (5, 1))
        image.putpixel((0, 0), (0, 255, 0, 255))
        image.putpixel((1, 0), (255, 0, 0, 255))
        image.putpixel((2, 0), (255, 0, 0, 255))
        image.putpixel((3, 0), (255, 0, 0, 255))
        image.putpixel((4, 0), (0, 255, 0, 255))
        settings = UnmultSettings(
            processing_mode="solid",
            key_color="#00ff00",
            color_tolerance=8,
            color_softness=0,
            edge_contract=1,
            alpha_cutoff=0,
        )

        output = unmult_tool.process_image(image, settings)

        self.assertEqual(output.getpixel((1, 0))[3], 0)
        self.assertEqual(output.getpixel((2, 0))[3], 255)
        self.assertEqual(output.getpixel((3, 0))[3], 0)

    def test_app_uses_dark_orange_workbench_palette(self):
        app = UnmultApp()
        try:
            app.root.update_idletasks()
            self.assertEqual(UI_COLORS["app_bg"], "#101318")
            self.assertEqual(UI_COLORS["accent"], "#ff8a3d")
            self.assertEqual(app.root.cget("background"), UI_COLORS["app_bg"])
            self.assertEqual(app.preview_canvas.cget("background"), UI_COLORS["preview_stage_bg"])
            self.assertEqual(
                app.preview_canvas.itemcget(app.preview_backdrop_item, "fill"),
                UI_COLORS["preview_bg"],
            )
            self.assertEqual(
                app.preview_canvas.itemcget(app.preview_backdrop_item, "outline"),
                UI_COLORS["border_soft"],
            )
            self.assertEqual(app.file_list.cget("background"), UI_COLORS["surface"])
            self.assertTrue(hasattr(app, "style"))
        finally:
            self.destroy_app(app)

    def test_dark_workbench_text_tokens_keep_readable_contrast(self):
        def contrast_ratio(foreground, background):
            def channel(value):
                value = value / 255
                if value <= 0.03928:
                    return value / 12.92
                return ((value + 0.055) / 1.055) ** 2.4

            def luminance(hex_color):
                hex_color = hex_color.lstrip("#")
                red = int(hex_color[0:2], 16)
                green = int(hex_color[2:4], 16)
                blue = int(hex_color[4:6], 16)
                return (
                    0.2126 * channel(red)
                    + 0.7152 * channel(green)
                    + 0.0722 * channel(blue)
                )

            first = luminance(foreground)
            second = luminance(background)
            light, dark = max(first, second), min(first, second)
            return (light + 0.05) / (dark + 0.05)

        self.assertGreaterEqual(contrast_ratio(UI_COLORS["text"], UI_COLORS["card_bg"]), 7)
        self.assertGreaterEqual(contrast_ratio(UI_COLORS["muted"], UI_COLORS["card_bg"]), 4.5)
        self.assertGreaterEqual(
            contrast_ratio(UI_COLORS["title_text"], UI_COLORS["card_bg"]),
            7,
        )

    def test_section_titles_are_plain_workbench_labels_without_step_scaffold(self):
        app = UnmultApp()
        try:
            app.root.update_idletasks()

            self.assertIn("文件列表", app.section_title_labels)
            self.assertIn("调整参数", app.section_title_labels)
            self.assertIn("导出设置", app.section_title_labels)
            self.assertNotIn("1. 文件列表", app.section_title_labels)
            self.assertFalse(app.section_accent_rules)

            title = app.section_title_labels["文件列表"]
            self.assertEqual(title.cget("text"), "文件列表")
            self.assertEqual(title.cget("foreground"), UI_COLORS["title_text"])
            self.assertEqual(title.cget("background"), UI_COLORS["card_bg"])
        finally:
            self.destroy_app(app)

    def test_ttk_dark_control_styles_do_not_use_light_hover_or_tracks(self):
        app = UnmultApp()
        try:
            button_backgrounds = [
                value
                for states, value in app.style.map("TButton", "background")
                for _state in states
            ]
            self.assertNotIn("#eef2f6", button_backgrounds)
            self.assertEqual(
                app.style.lookup("TScale", "troughcolor"),
                UI_COLORS["slider_track"],
            )
            self.assertEqual(
                app.style.lookup("TCombobox", "arrowcolor"),
                UI_COLORS["muted"],
            )
        finally:
            self.destroy_app(app)

    def test_dark_scrollbars_are_slim_and_arrowless(self):
        app = UnmultApp()
        try:
            layout = str(app.style.layout("Vertical.TScrollbar")).lower()

            self.assertIn("scrollbar_thumb", UI_COLORS)
            self.assertNotIn("arrow", layout)
            self.assertEqual(
                app.style.lookup("Vertical.TScrollbar", "troughcolor"),
                UI_COLORS["scrollbar_trough"],
            )
            self.assertEqual(
                app.style.lookup("Vertical.TScrollbar", "background"),
                UI_COLORS["scrollbar_thumb"],
            )
        finally:
            self.destroy_app(app)

    def test_preview_zoom_controls_use_flat_dark_square_style(self):
        app = UnmultApp()
        try:
            app.root.update_idletasks()
            fills = {
                app.zoom_out_button.itemcget(item, "fill")
                for item in app.zoom_out_button.find_all()
            }

            self.assertEqual(
                app.preview_zoom_panel.cget("background"),
                UI_COLORS["card_bg"],
            )
            self.assertEqual(int(app.zoom_out_button.cget("height")), 38)
            self.assertIn(UI_COLORS["zoom_button_bg"], fills)
            self.assertIn(UI_COLORS["accent"], fills)
        finally:
            self.destroy_app(app)

    def test_dark_workbench_uses_consistent_rounded_surface_tokens(self):
        app = UnmultApp()
        try:
            app.root.update_idletasks()

            self.assertGreaterEqual(UI_RADII["panel"], 10)
            self.assertEqual(app.export_section.corner_radius, UI_RADII["panel"])
            self.assertEqual(app.preview_frame.corner_radius, UI_RADII["panel"])
            self.assertEqual(app.file_list_shell.corner_radius, UI_RADII["input"])
            self.assertEqual(app.toast_panel.corner_radius, UI_RADII["input"])
            self.assertGreaterEqual(len(app.rounded_backgrounds), 5)
        finally:
            self.destroy_app(app)

    def test_bottom_status_bar_is_replaced_by_dismissible_toast(self):
        app = UnmultApp()
        try:
            app.root.update_idletasks()

            self.assertFalse(hasattr(app, "status_bar"))
            self.assertFalse(hasattr(app, "status_bar_shell"))
            self.assertTrue(hasattr(app, "toast_panel"))
            self.assertTrue(hasattr(app, "toast_close_button"))

            app.show_toast("已载入 1 张图片。", duration=200)
            app.root.update_idletasks()
            self.assertEqual(app.toast_message_label.cget("text"), "已载入 1 张图片。")
            self.assertTrue(app.toast_visible)
            self.assertIsNotNone(app.toast_after_job)

            app.hide_toast()
            app.root.update_idletasks()
            self.assertFalse(app.toast_visible)
            self.assertIsNone(app.toast_after_job)
        finally:
            self.destroy_app(app)

    def test_status_string_updates_show_toast(self):
        app = UnmultApp()
        try:
            app.status.set("参数已重置。")
            app.root.update_idletasks()

            self.assertEqual(app.toast_message_label.cget("text"), "参数已重置。")
            self.assertTrue(app.toast_visible)
        finally:
            self.destroy_app(app)

    def test_toast_constrains_long_status_messages_to_window(self):
        app = UnmultApp()
        try:
            app.root.geometry("1120x680")
            app.root.update_idletasks()
            long_message = "已打开输出文件夹：" + "D:\\" + ("very_long_folder_name\\" * 80)

            app.show_toast(long_message, duration=0)
            app.root.update_idletasks()

            root_right = app.root.winfo_rootx() + app.root.winfo_width()
            toast_right = app.toast_panel.winfo_rootx() + app.toast_panel.winfo_width()
            self.assertLessEqual(toast_right, root_right - 8)
        finally:
            self.destroy_app(app)

    def test_toast_auto_dismisses_after_duration(self):
        app = UnmultApp()
        try:
            app.show_toast("短提示", duration=20)
            deadline = time.time() + 1
            while app.toast_visible and time.time() < deadline:
                app.root.update()
                time.sleep(0.01)

            self.assertFalse(app.toast_visible)
            self.assertIsNone(app.toast_after_job)
        finally:
            self.destroy_app(app)

    def test_show_toast_replaces_existing_dismiss_timer(self):
        app = UnmultApp()
        try:
            app.show_toast("第一条", duration=1000)
            first_job = app.toast_after_job

            app.show_toast("第二条", duration=1000)
            app.root.update_idletasks()

            self.assertEqual(app.toast_message_label.cget("text"), "第二条")
            self.assertIsNotNone(app.toast_after_job)
            self.assertNotEqual(app.toast_after_job, first_job)
        finally:
            self.destroy_app(app)

    def test_import_drop_zone_is_removed_because_whole_app_accepts_drop(self):
        app = UnmultApp()
        try:
            app.root.update_idletasks()

            self.assertFalse(hasattr(app, "import_section"))
            self.assertFalse(hasattr(app, "drop_zone"))
            self.assertFalse(hasattr(app, "drop_zone_label"))
            self.assertEqual(app.file_list_section.master, app.file_list_pane)
            self.assertEqual(app.settings_section.master, app.settings_pane)
        finally:
            self.destroy_app(app)

    def test_toolbar_contains_recursive_folder_option(self):
        app = UnmultApp()
        try:
            app.root.update_idletasks()

            self.assertTrue(hasattr(app, "recursive_checkbutton"))
            self.assertEqual(app.recursive_checkbutton.master, app.toolbar)
            self.assertEqual(app.recursive_checkbutton.cget("text"), "包含子文件夹")
        finally:
            self.destroy_app(app)

    def test_toolbar_keeps_import_focus_and_moves_reset_into_settings(self):
        app = UnmultApp()
        try:
            app.root.update_idletasks()

            self.assertEqual(app.add_files_button.master, app.toolbar)
            self.assertEqual(app.add_folder_button.master, app.toolbar)
            self.assertNotEqual(app.reset_settings_button.master, app.toolbar)
            self.assertEqual(app.reset_settings_button.master, app.settings_header_actions)
        finally:
            self.destroy_app(app)

    def test_dark_title_bar_is_requested_on_window_startup(self):
        app = UnmultApp()
        try:
            self.assertTrue(app.dark_title_bar_attempted)
            self.assertIn(app.dark_title_bar_enabled, (True, False))
        finally:
            self.destroy_app(app)

    def test_canvas_buttons_use_rounded_radius_tokens(self):
        app = UnmultApp()
        try:
            app.root.update_idletasks()

            self.assertEqual(app.open_output_dir_button.corner_radius, UI_RADII["button"])
            self.assertEqual(app.compare_button.corner_radius, UI_RADII["button"])
            self.assertEqual(app.zoom_out_button.corner_radius, UI_RADII["control"])
            self.assertEqual(app.zoom_fit_button.corner_radius, UI_RADII["control"])
        finally:
            self.destroy_app(app)

    def test_key_entries_are_wrapped_in_rounded_shells(self):
        app = UnmultApp()
        try:
            app.root.update_idletasks()

            self.assertEqual(app.output_dir_entry_shell.corner_radius, UI_RADII["input"])
            self.assertEqual(app.suffix_entry_shell.corner_radius, UI_RADII["input"])
            self.assertEqual(app.key_color_entry_shell.corner_radius, UI_RADII["input"])
            self.assertEqual(
                app.slider_entry_shells_by_label["黑场"].corner_radius,
                UI_RADII["input"],
            )
        finally:
            self.destroy_app(app)

    def test_window_title_uses_transparent_batch_tool_name(self):
        app = UnmultApp()
        try:
            self.assertEqual(app.root.title(), "透明批处理工具")
        finally:
            self.destroy_app(app)

    def test_app_loads_generated_logo_icon_when_available(self):
        app = UnmultApp()
        try:
            self.assertTrue(hasattr(app, "app_icon_photo"))
            self.assertIsNotNone(app.app_icon_photo)
        finally:
            self.destroy_app(app)

    def test_layout_places_export_below_preview_and_settings_in_sidebar(self):
        app = UnmultApp()
        try:
            app.root.update_idletasks()
            preview_row = int(app.preview_frame.grid_info()["row"])
            export_row = int(app.export_section.grid_info()["row"])

            self.assertLess(preview_row, export_row)
            self.assertEqual(app.export_section.master, app.preview_column)
            self.assertEqual(app.file_list_section.master, app.file_list_pane)
            self.assertEqual(app.settings_section.master, app.settings_pane)
        finally:
            self.destroy_app(app)

    def test_export_section_groups_path_options_and_actions_by_risk(self):
        app = UnmultApp()
        try:
            app.root.update_idletasks()

            self.assertEqual(app.export_path_row.master, app.export_section_body)
            self.assertEqual(app.export_options_row.master, app.export_section_body)
            self.assertEqual(app.export_action_panel.master, app.export_section_body)
            self.assertEqual(int(app.export_path_row.grid_info()["row"]), 0)
            self.assertEqual(int(app.export_options_row.grid_info()["row"]), 1)
            self.assertEqual(int(app.export_action_panel.grid_info()["row"]), 0)
            self.assertEqual(int(app.export_action_panel.grid_info()["rowspan"]), 2)
            self.assertEqual(app.open_output_dir_button.master, app.export_path_row)
            self.assertNotEqual(app.open_output_dir_button.master, app.toolbar)
        finally:
            self.destroy_app(app)

    def test_export_current_is_primary_and_export_all_is_secondary(self):
        app = UnmultApp()
        try:
            app.root.update_idletasks()

            self.assertEqual(app.export_current_button.variant, "primary")
            self.assertEqual(app.export_all_button.variant, "secondary")
            self.assertEqual(app.export_current_button.master, app.export_action_panel)
            self.assertEqual(app.export_all_button.master, app.export_action_panel)
            self.assertLess(
                int(app.export_current_button.grid_info()["row"]),
                int(app.export_all_button.grid_info()["row"]),
            )
        finally:
            self.destroy_app(app)

    def test_main_layout_uses_resizable_panes_with_more_room_for_settings(self):
        app = UnmultApp()
        try:
            app.root.geometry("1120x680")
            app.root.update()
            initial_file_height = app.file_list_section.winfo_height()
            initial_settings_height = app.settings_section.winfo_height()

            self.assertEqual(app.main_pane.cget("orient"), "horizontal")
            self.assertEqual(app.sidebar_split.cget("orient"), "vertical")
            self.assertGreaterEqual(int(app.main_pane.cget("sashwidth")), 8)
            self.assertGreaterEqual(int(app.sidebar_split.cget("sashwidth")), 8)
            self.assertEqual(int(app.main_pane.cget("showhandle")), 0)
            self.assertEqual(int(app.sidebar_split.cget("showhandle")), 0)
            self.assertGreaterEqual(initial_settings_height, initial_file_height)

            app.root.geometry("1120x860")
            app.root.update()
            file_growth = app.file_list_section.winfo_height() - initial_file_height
            settings_growth = app.settings_section.winfo_height() - initial_settings_height

            self.assertGreater(settings_growth, 40)
            self.assertGreater(settings_growth, file_growth)
        finally:
            self.destroy_app(app)

    def test_sidebar_splitter_and_section_corners_blend_with_sidebar(self):
        app = UnmultApp()
        try:
            app.root.update()

            self.assertEqual(app.sidebar_split.cget("background"), UI_COLORS["panel_bg"])
            self.assertEqual(app.file_list_pane.cget("background"), UI_COLORS["panel_bg"])
            self.assertEqual(app.settings_pane.cget("background"), UI_COLORS["panel_bg"])
            self.assertEqual(app.file_list_section.cget("background"), UI_COLORS["panel_bg"])
            self.assertEqual(app.settings_section.cget("background"), UI_COLORS["panel_bg"])
            self.assertNotEqual(app.sidebar_split.cget("background"), UI_COLORS["app_bg"])
        finally:
            self.destroy_app(app)

    def test_main_gutters_and_preview_corners_blend_with_workbench(self):
        app = UnmultApp()
        try:
            app.root.update()

            self.assertEqual(app.main_pane.cget("background"), UI_COLORS["panel_bg"])
            self.assertEqual(app.preview_column.cget("background"), UI_COLORS["panel_bg"])
            self.assertEqual(app.preview_frame.cget("background"), UI_COLORS["panel_bg"])
            self.assertEqual(app.preview_surface.cget("background"), UI_COLORS["preview_stage_bg"])
            self.assertEqual(app.preview_canvas.cget("background"), UI_COLORS["preview_stage_bg"])
            self.assertIsNotNone(app.preview_backdrop_item)
            self.assertEqual(
                app.preview_canvas.itemcget(app.preview_backdrop_item, "fill"),
                UI_COLORS["preview_bg"],
            )
            self.assertEqual(
                app.preview_canvas.itemcget(app.preview_backdrop_item, "outline"),
                UI_COLORS["border_soft"],
            )
        finally:
            self.destroy_app(app)

    def test_toolbar_is_lightweight_command_rail(self):
        app = UnmultApp()
        try:
            app.root.update_idletasks()

            self.assertFalse(hasattr(app.toolbar, "corner_radius"))
            self.assertLessEqual(int(app.toolbar.cget("pady")), 6)
            self.assertEqual(int(app.add_files_button.cget("height")), 34)
            self.assertEqual(int(app.about_button.cget("height")), 34)
        finally:
            self.destroy_app(app)

    def test_empty_preview_uses_inspection_material_instead_of_plain_black(self):
        app = UnmultApp()
        try:
            app.root.update()

            self.assertIsNone(app.preview_display_image)
            self.assertGreater(len(app.preview_empty_checker_items), 0)
            checker_fills = {
                app.preview_canvas.itemcget(item, "fill")
                for item in app.preview_empty_checker_items
            }
            self.assertIn(UI_COLORS["surface"], checker_fills)
            self.assertIn(UI_COLORS["preview_stage_bg"], checker_fills)
        finally:
            self.destroy_app(app)

    def test_preview_canvas_sits_inside_stage_well(self):
        app = UnmultApp()
        try:
            app.root.update_idletasks()

            self.assertEqual(app.preview_stage.master, app.preview_frame)
            self.assertEqual(app.preview_surface.master, app.preview_stage)
            self.assertEqual(app.preview_canvas.master, app.preview_surface)
            self.assertEqual(app.preview_stage.visual_bg, UI_COLORS["preview_stage_bg"])
            self.assertGreaterEqual(int(app.preview_stage.cget("padx")), 10)
            self.assertGreaterEqual(app.preview_stage.corner_radius, UI_RADII["panel"])
        finally:
            self.destroy_app(app)

    def test_sidebar_sections_use_flat_card_frames(self):
        app = UnmultApp()
        try:
            app.root.update_idletasks()

            self.assertEqual(app.export_section.visual_bg, UI_COLORS["card_bg"])
            self.assertEqual(app.file_list.cget("background"), UI_COLORS["surface"])
        finally:
            self.destroy_app(app)

    def test_settings_mode_sticks_to_top_and_save_actions_live_in_header(self):
        app = UnmultApp()
        try:
            app.root.update()

            settings_header = app.section_headers["调整参数"]
            settings_actions = app.settings_header_actions
            self.assertEqual(app.settings_sticky_bar.master, app.settings_viewport)
            self.assertEqual(app.mode_bar.master, app.settings_sticky_bar)
            self.assertEqual(settings_actions.master, settings_header)
            self.assertEqual(app.save_current_button.master, settings_actions)
            self.assertEqual(app.apply_selected_button.master, settings_actions)
            self.assertNotIn(app.save_current_button, app.settings_sticky_bar.winfo_children())
            self.assertNotIn(app.apply_selected_button, app.settings_sticky_bar.winfo_children())
            self.assertLess(
                int(app.settings_sticky_bar.grid_info()["row"]),
                int(app.settings_canvas.grid_info()["row"]),
            )
            self.assertEqual(int(app.settings_canvas.grid_info()["row"]), 1)
            self.assertGreater(
                settings_header.winfo_rootx() + settings_header.winfo_width(),
                app.apply_selected_button.winfo_rootx()
                + app.apply_selected_button.winfo_width(),
            )
        finally:
            self.destroy_app(app)

    def test_top_toolbar_replaces_large_header(self):
        app = UnmultApp()
        try:
            app.root.update_idletasks()

            self.assertTrue(hasattr(app, "toolbar"))
            self.assertFalse(hasattr(app, "header"))
            self.assertEqual(int(app.toolbar.grid_info()["row"]), 0)
        finally:
            self.destroy_app(app)

    def test_about_window_exposes_check_update_button(self):
        app = UnmultApp()
        try:
            app.show_about()
            app.root.update_idletasks()

            self.assertTrue(hasattr(app, "about_update_button"))
            self.assertTrue(hasattr(app, "about_version_label"))
            self.assertIn(APP_VERSION, app.about_version_label.cget("text"))
            self.assertEqual(app.about_title_label.cget("text"), "透明批处理工具")
        finally:
            if hasattr(app, "about_window") and app.about_window.winfo_exists():
                app.about_window.destroy()
            self.destroy_app(app)

    def test_default_layout_keeps_export_controls_visible(self):
        app = UnmultApp()
        try:
            app.root.update()
            export_bottom = app.export_section.winfo_rooty() + app.export_section.winfo_height()
            root_bottom = app.root.winfo_rooty() + app.root.winfo_height()

            self.assertLess(export_bottom, root_bottom)
        finally:
            self.destroy_app(app)

    def test_solid_color_layout_keeps_file_list_browsable(self):
        app = UnmultApp()
        try:
            app.root.geometry("1280x800")
            app.root.update()
            app.processing_mode.set(PROCESSING_MODE_SOLID)
            app._sync_processing_mode_controls()
            app.root.update_idletasks()

            self.assertGreaterEqual(app.file_list.winfo_height(), 80)
        finally:
            self.destroy_app(app)

    def test_settings_sliders_use_visible_custom_canvas_tracks(self):
        app = UnmultApp()
        try:
            app.root.update_idletasks()

            self.assertEqual(len(app.slider_canvases), 8)
            fills = {
                app.slider_canvases[0].itemcget(item, "fill")
                for item in app.slider_canvases[0].find_all()
            }
            self.assertIn(UI_COLORS["slider_track"], fills)
            self.assertIn(UI_COLORS["slider_fill"], fills)
        finally:
            self.destroy_app(app)

    def test_slider_click_moves_keyboard_focus_to_slider(self):
        app = UnmultApp()
        try:
            app.root.update()
            slider = app.slider_canvases[0]
            slider.focus_set = Mock()

            slider.event_generate("<Button-1>", x=24, y=14)
            app.root.update()

            slider.focus_set.assert_called_once()
        finally:
            self.destroy_app(app)

    def test_settings_returns_solid_color_options_from_ui(self):
        app = UnmultApp()
        try:
            app.processing_mode.set(PROCESSING_MODE_SOLID)
            app.key_color.set("#0000ff")
            app.color_tolerance.set(18)
            app.color_softness.set(44)
            app.edge_contract.set(2)
            app.alpha_cutoff.set(20)
            app.fringe_cleanup.set(75)

            settings = app.settings()

            self.assertEqual(settings.processing_mode, PROCESSING_MODE_SOLID)
            self.assertEqual(settings.key_color, "#0000ff")
            self.assertEqual(settings.color_tolerance, 18)
            self.assertEqual(settings.color_softness, 44)
            self.assertEqual(settings.edge_contract, 2)
            self.assertEqual(settings.alpha_cutoff, 20)
            self.assertEqual(settings.fringe_cleanup, 75)
        finally:
            self.destroy_app(app)

    def test_solid_color_defaults_are_green_screen_friendly(self):
        app = UnmultApp()
        try:
            app.processing_mode.set(PROCESSING_MODE_SOLID)

            settings = app.settings()

            self.assertEqual(settings.key_color, "#00ff00")
            self.assertEqual(settings.color_tolerance, 24)
            self.assertEqual(settings.color_softness, 32)
            self.assertEqual(settings.edge_contract, 1)
            self.assertEqual(settings.alpha_cutoff, 12)
            self.assertEqual(settings.fringe_cleanup, 100)
        finally:
            self.destroy_app(app)

    def test_slider_entry_return_commits_value(self):
        app = UnmultApp()
        try:
            app.root.update()
            entry = app.slider_entries_by_label["黑场"]
            entry.focus_force()
            app.root.update()
            entry.delete(0, app.tk.END)
            entry.insert(0, "42")
            app.root.update()

            entry.event_generate("<Return>")
            app.root.update()

            self.assertEqual(app.black_point.get(), 42)
        finally:
            self.destroy_app(app)

    def test_clicking_blank_preview_commits_focused_slider_entry(self):
        app = UnmultApp()
        try:
            app.root.update()
            entry = app.slider_entries_by_label["黑场"]
            entry.event_generate("<FocusIn>")
            app.root.update()
            entry.delete(0, app.tk.END)
            entry.insert(0, "37")
            app.root.update()

            app.preview_canvas.event_generate("<ButtonPress-1>", x=8, y=8)
            app.preview_canvas.event_generate("<ButtonRelease-1>", x=8, y=8)
            app.root.update()

            self.assertEqual(app.black_point.get(), 37)
        finally:
            self.destroy_app(app)

    def test_slider_value_entry_shell_click_does_not_commit_or_change_selection(self):
        app = UnmultApp()
        try:
            app.files = [Path("first.png"), Path("second.png")]
            app.refresh_file_list()
            app.file_list.selection_set(1)
            app.file_list.activate(1)
            app._update_preview_position()
            entry = app.slider_entries_by_label["黑场"]
            shell = app.slider_entry_shells_by_label["黑场"]
            entry.event_generate("<FocusIn>")
            entry.delete(0, app.tk.END)
            entry.insert(0, "42")
            app.root.update()

            app._commit_setting_entry_on_click(SimpleNamespace(widget=shell))

            self.assertEqual(app.black_point.get(), 0)
            self.assertEqual(app.file_list.curselection(), (1,))
            self.assertEqual(app.preview_position.get(), "2 / 2")
        finally:
            self.destroy_app(app)

    def test_file_list_selection_is_not_exported_to_text_selection(self):
        app = UnmultApp()
        try:
            app.files = [Path("first.png"), Path("second.png")]
            app.refresh_file_list()
            app.file_list.selection_set(1)
            app.file_list.activate(1)
            app._update_preview_position()

            self.assertEqual(app.file_list.cget("exportselection"), 0)
        finally:
            self.destroy_app(app)

    def test_selected_file_uses_active_row_when_selection_temporarily_clears(self):
        app = UnmultApp()
        try:
            app.files = [Path("first.png"), Path("second.png")]
            app.refresh_file_list()
            app.file_list.selection_set(1)
            app.file_list.activate(1)
            app.file_list.selection_clear(0, app.tk.END)

            self.assertEqual(app.selected_file(), Path("second.png"))
        finally:
            self.destroy_app(app)

    def test_slider_entry_commit_preserves_zoom_and_pan(self):
        app = UnmultApp()
        try:
            app.preview_canvas.configure(width=240, height=160)
            app.preview_source = Image.new("RGBA", (400, 240), (40, 60, 80, 255))
            app.update_preview(reset_view=True)
            app.preview_zoom.set(2.25)
            app.preview_pan = (31, -17)
            app.preview_fit_mode = False
            app._draw_preview_canvas()

            entry = app.slider_entries_by_label["黑场"]
            entry.focus_force()
            app.root.update()
            entry.delete(0, app.tk.END)
            entry.insert(0, "18")
            entry.event_generate("<Return>")
            app.root.update()

            self.assertEqual(app.black_point.get(), 18)
            self.assertAlmostEqual(app.preview_zoom.get(), 2.25)
            self.assertEqual(app.preview_pan, (31, -17))
            self.assertFalse(app.preview_fit_mode)
        finally:
            self.destroy_app(app)

    def test_slider_drag_preview_update_preserves_zoom_and_pan(self):
        app = UnmultApp()
        try:
            app.preview_canvas.configure(width=240, height=160)
            app.preview_source = Image.new("RGBA", (400, 240), (40, 60, 80, 255))
            app.update_preview(reset_view=True)
            app.preview_zoom.set(1.8)
            app.preview_pan = (-23, 19)
            app.preview_fit_mode = False
            app._draw_preview_canvas()
            slider = app.slider_canvases[0]
            slider.configure(width=220)
            app.root.update()

            slider.event_generate("<Button-1>", x=96, y=14)
            self.assertIsNotNone(app.preview_job)
            app.root.after_cancel(app.preview_job)
            app._run_scheduled_preview_update()
            app.root.update()

            self.assertNotEqual(app.black_point.get(), 0)
            self.assertAlmostEqual(app.preview_zoom.get(), 1.8)
            self.assertEqual(app.preview_pan, (-23, 19))
            self.assertFalse(app.preview_fit_mode)
        finally:
            self.destroy_app(app)

    def test_processing_mode_switches_visible_settings_group(self):
        app = UnmultApp()
        try:
            app.processing_mode.set(PROCESSING_MODE_SOLID)
            app._sync_processing_mode_controls()
            app.root.update_idletasks()

            self.assertEqual(app.black_settings_frame.grid_info(), {})
            self.assertNotEqual(app.solid_settings_frame.grid_info(), {})
        finally:
            self.destroy_app(app)

    def test_solid_color_edge_cleanup_controls_are_collapsed_by_default(self):
        app = UnmultApp()
        try:
            app.processing_mode.set(PROCESSING_MODE_SOLID)
            app._sync_processing_mode_controls()
            app.root.update_idletasks()

            self.assertEqual(app.solid_advanced_frame.grid_info(), {})
            self.assertTrue(app.solid_advanced_toggle.is_disclosure)
            self.assertEqual(
                app.solid_advanced_toggle.itemcget(
                    app.solid_advanced_toggle.chevron_item,
                    "text",
                ),
                ">",
            )
            self.assertEqual(
                app.solid_advanced_toggle.itemcget(
                    app.solid_advanced_toggle.label_item,
                    "text",
                ),
                "边缘修正",
            )
            self.assertEqual(
                app.slider_entries_by_label["容差"].master.master,
                app.solid_settings_frame,
            )
            self.assertEqual(
                app.slider_entries_by_label["边缘柔化"].master.master,
                app.solid_settings_frame,
            )
            self.assertEqual(
                app.slider_entries_by_label["收边"].master.master,
                app.solid_advanced_frame,
            )
            self.assertEqual(
                app.slider_entries_by_label["低透明裁切"].master.master,
                app.solid_advanced_frame,
            )
            self.assertEqual(
                app.slider_entries_by_label["色边净化"].master.master,
                app.solid_advanced_frame,
            )
        finally:
            self.destroy_app(app)

    def test_solid_color_advanced_edge_cleanup_toggle_reveals_controls(self):
        app = UnmultApp()
        try:
            app.processing_mode.set(PROCESSING_MODE_SOLID)
            app._sync_processing_mode_controls()

            self.assertFalse(app.show_solid_advanced_edges.get())
            app.toggle_solid_advanced_edges()
            app.root.update_idletasks()

            self.assertTrue(app.show_solid_advanced_edges.get())
            self.assertNotEqual(app.solid_advanced_frame.grid_info(), {})
            self.assertEqual(
                app.solid_advanced_toggle.itemcget(
                    app.solid_advanced_toggle.chevron_item,
                    "text",
                ),
                "v",
            )
            self.assertEqual(app.edge_contract.get(), 1)
            self.assertEqual(app.alpha_cutoff.get(), 12)
            self.assertEqual(app.fringe_cleanup.get(), 100)
        finally:
            self.destroy_app(app)

    def test_preview_compare_button_shows_original_until_release(self):
        app = UnmultApp()
        try:
            app.preview_source = Image.new("RGBA", (8, 8), (50, 0, 0, 255))
            app.preview_bg.set("white")
            app.root.update()
            app.update_preview()
            processed_pixel = app.preview_photo._PhotoImage__photo.get(0, 0)

            app.compare_button.event_generate("<ButtonPress-1>", x=10, y=10)
            app.root.update()
            original_pixel = app.preview_photo._PhotoImage__photo.get(0, 0)

            app.compare_button.event_generate("<ButtonRelease-1>", x=10, y=10)
            app.root.update()
            restored_pixel = app.preview_photo._PhotoImage__photo.get(0, 0)

            self.assertNotEqual(processed_pixel, (50, 0, 0))
            self.assertEqual(original_pixel, (50, 0, 0))
            self.assertEqual(restored_pixel, processed_pixel)
        finally:
            self.destroy_app(app)

    def test_preview_uses_canvas_with_theme_zoom_controls_next_to_compare(self):
        app = UnmultApp()
        try:
            app.root.update_idletasks()

            self.assertEqual(app.preview_canvas.winfo_class(), "Canvas")
            self.assertEqual(app.preview_zoom_panel.master, app.preview_nav)
            self.assertEqual(app.preview_zoom_panel.cget("background"), UI_COLORS["card_bg"])
            self.assertEqual(int(app.preview_zoom_panel.grid_info()["row"]), 0)
            self.assertLess(
                int(app.preview_zoom_panel.grid_info()["column"]),
                int(app.compare_button.grid_info()["column"]),
            )
            self.assertTrue(hasattr(app, "zoom_out_button"))
            self.assertTrue(hasattr(app, "zoom_in_button"))
            self.assertTrue(hasattr(app, "zoom_fit_button"))
            self.assertTrue(hasattr(app, "zoom_actual_button"))
        finally:
            self.destroy_app(app)

    def test_preview_zoom_fit_and_actual_size(self):
        app = UnmultApp()
        try:
            app.root.update()
            app.preview_canvas.configure(width=240, height=160)
            app._display_preview_image(Image.new("RGBA", (800, 400), (10, 20, 30, 255)))

            fit_zoom = app.preview_zoom.get()
            app.set_preview_actual_size()
            actual_zoom = app.preview_zoom.get()
            actual_zoom_text = app.preview_zoom_text.get()
            app.fit_preview_to_canvas()

            self.assertLess(fit_zoom, 1.0)
            self.assertEqual(actual_zoom, 1.0)
            self.assertEqual(actual_zoom_text, "100%")
            self.assertAlmostEqual(app.preview_zoom.get(), fit_zoom, places=2)
        finally:
            self.destroy_app(app)

    def test_mouse_wheel_zoom_changes_preview_zoom(self):
        app = UnmultApp()
        try:
            app.root.update()
            app._display_preview_image(Image.new("RGBA", (400, 240), (10, 20, 30, 255)))
            before = app.preview_zoom.get()

            app._on_preview_mousewheel(SimpleNamespace(delta=120, x=120, y=80))

            self.assertGreater(app.preview_zoom.get(), before)
        finally:
            self.destroy_app(app)

    def test_preview_drag_pans_displayed_image(self):
        app = UnmultApp()
        try:
            app.root.update()
            app._display_preview_image(Image.new("RGBA", (400, 240), (10, 20, 30, 255)))
            start_pan = app.preview_pan

            app._begin_preview_pan(SimpleNamespace(x=30, y=40))
            app._drag_preview_pan(SimpleNamespace(x=50, y=65))

            self.assertEqual(app.preview_pan, (start_pan[0] + 20, start_pan[1] + 25))
        finally:
            self.destroy_app(app)

    def test_preview_restore_reuses_cached_processed_image(self):
        app = UnmultApp()
        try:
            app.preview_source = Image.new("RGBA", (8, 8), (50, 0, 0, 255))
            processed = Image.new("RGBA", (8, 8), (255, 0, 0, 128))

            with patch("unmult_tool.process_image", return_value=processed) as process:
                app.update_preview()
                app.show_original_preview()
                app.restore_processed_preview()

            self.assertEqual(process.call_count, 1)
        finally:
            self.destroy_app(app)

    def test_compare_button_enter_key_is_momentary_like_mouse_hold(self):
        app = UnmultApp()
        try:
            app.preview_source = Image.new("RGBA", (8, 8), (50, 0, 0, 255))
            app.preview_bg.set("white")
            app.root.update()
            app.update_preview()
            processed_pixel = app.preview_photo._PhotoImage__photo.get(0, 0)

            app.compare_button.focus_force()
            app.root.update()
            app.compare_button.event_generate("<KeyPress-Return>")
            app.root.update()
            original_pixel = app.preview_photo._PhotoImage__photo.get(0, 0)

            app.compare_button.event_generate("<KeyRelease-Return>")
            app.root.update()
            restored_pixel = app.preview_photo._PhotoImage__photo.get(0, 0)

            self.assertNotEqual(processed_pixel, (50, 0, 0))
            self.assertEqual(original_pixel, (50, 0, 0))
            self.assertEqual(restored_pixel, processed_pixel)
        finally:
            self.destroy_app(app)

    def test_start_batch_ignores_duplicate_launch_while_processing(self):
        app = UnmultApp()
        try:
            app.files = [Path("demo.png")]
            with patch("unmult_tool.threading.Thread") as thread_cls:
                thread = Mock()
                thread_cls.return_value = thread

                app.start_batch()
                app.start_batch()

            self.assertEqual(thread_cls.call_count, 1)
            self.assertEqual(thread.start.call_count, 1)
        finally:
            self.destroy_app(app)

    def test_start_batch_continues_after_failed_image(self):
        class ImmediateThread:
            def __init__(self, target, daemon):
                self.target = target

            def start(self):
                self.target()

        app = UnmultApp()
        try:
            app.files = [Path("bad.png"), Path("good.png")]
            with patch("unmult_tool.threading.Thread", ImmediateThread), patch(
                "unmult_tool.process_images",
                side_effect=[OSError("bad image"), [Path("good_unmult.png")]],
            ) as process:
                app.start_batch()

            messages = []
            while not app.worker_queue.empty():
                messages.append(app.worker_queue.get_nowait())

            self.assertEqual(process.call_count, 2)
            self.assertEqual(messages[-1][0], "done")
            self.assertIn("成功 1", messages[-1][1])
            self.assertIn("失败 1", messages[-1][1])
        finally:
            self.destroy_app(app)

    def test_start_batch_snapshots_settings_before_worker_starts(self):
        class ImmediateThread:
            started = False

            def __init__(self, target, daemon):
                self.target = target

            def start(self):
                type(self).started = True
                self.target()

        app = UnmultApp()
        try:
            image_path = Path("demo.png")
            app.files = [image_path]

            def read_settings(path):
                self.assertFalse(ImmediateThread.started)
                self.assertEqual(path, image_path)
                return UnmultSettings(black_point=9)

            with patch.object(
                app,
                "settings_for_file",
                side_effect=read_settings,
            ) as settings_reader, patch(
                "unmult_tool.threading.Thread",
                ImmediateThread,
            ), patch(
                "unmult_tool.process_images",
                return_value=[Path("demo_unmult.png")],
            ) as process:
                app.start_batch()

            settings_reader.assert_called_once_with(image_path)
            self.assertEqual(process.call_args.args[2].black_point, 9)
        finally:
            self.destroy_app(app)

    def test_start_batch_uses_saved_settings_per_file(self):
        class ImmediateThread:
            def __init__(self, target, daemon):
                self.target = target

            def start(self):
                self.target()

        app = UnmultApp()
        try:
            black = Path("black.png")
            solid = Path("solid.png")
            app.files = [black, solid]
            app.file_settings[black] = UnmultSettings(processing_mode="unmult", black_point=12)
            app.file_settings[solid] = UnmultSettings(
                processing_mode=PROCESSING_MODE_SOLID,
                key_color="#0000ff",
            )

            with patch("unmult_tool.threading.Thread", ImmediateThread), patch(
                "unmult_tool.process_images",
                side_effect=[[Path("black_out.png")], [Path("solid_out.png")]],
            ) as process:
                app.start_batch()

            used_settings = [call.args[2] for call in process.call_args_list]
            self.assertEqual(used_settings[0].processing_mode, "unmult")
            self.assertEqual(used_settings[0].black_point, 12)
            self.assertEqual(used_settings[1].processing_mode, PROCESSING_MODE_SOLID)
            self.assertEqual(used_settings[1].key_color, "#0000ff")
        finally:
            self.destroy_app(app)

    def test_apply_current_settings_to_selected_files_saves_each_selection(self):
        app = UnmultApp()
        try:
            first = Path("first.png")
            second = Path("second.png")
            third = Path("third.png")
            app.files = [first, second, third]
            app.refresh_file_list()
            app.file_list.selection_set(0)
            app.file_list.selection_set(2)
            app.processing_mode.set(PROCESSING_MODE_SOLID)
            app.key_color.set("#0000ff")
            app.color_tolerance.set(41)

            app.apply_current_settings_to_selected_files()

            self.assertEqual(app.file_list.cget("selectmode"), "extended")
            self.assertEqual(app.file_settings[first].processing_mode, PROCESSING_MODE_SOLID)
            self.assertEqual(app.file_settings[first].color_tolerance, 41)
            self.assertNotIn(second, app.file_settings)
            self.assertEqual(app.file_settings[third].key_color, "#0000ff")
        finally:
            self.destroy_app(app)

    def test_remove_selected_file_removes_only_current_selection(self):
        app = UnmultApp()
        try:
            first = Path("first.png")
            second = Path("second.png")
            app.files = [first, second]
            app.refresh_file_list()
            app.file_list.selection_set(1)

            app.remove_selected_file()

            self.assertEqual(app.files, [first])
            self.assertEqual(app.file_list.size(), 1)
            self.assertEqual(app.preview_position.get(), "0 / 1")
        finally:
            self.destroy_app(app)

    def test_process_selected_file_saves_and_exports_current_selection(self):
        class ImmediateThread:
            def __init__(self, target, daemon):
                self.target = target

            def start(self):
                self.target()

        app = UnmultApp()
        try:
            first = Path("first.png")
            second = Path("second.png")
            app.files = [first, second]
            app.refresh_file_list()
            app.file_list.selection_set(1)
            app.processing_mode.set(PROCESSING_MODE_SOLID)
            app.key_color.set("#0000ff")

            with patch("unmult_tool.threading.Thread", ImmediateThread), patch(
                "unmult_tool.process_images",
                return_value=[Path("second_unmult.png")],
            ) as process:
                app.messagebox.showinfo = Mock()
                app.process_selected_file()
                app.root.after_cancel(app.worker_poll_job)
                app.worker_poll_job = None
                app._poll_worker_queue()

            process.assert_called_once()
            self.assertEqual(process.call_args.args[0], [second])
            self.assertEqual(process.call_args.args[2].processing_mode, PROCESSING_MODE_SOLID)
            self.assertEqual(app.file_settings[second].key_color, "#0000ff")
            self.assertFalse(app.is_processing)
        finally:
            self.destroy_app(app)

    def test_open_output_dir_creates_and_opens_configured_directory(self):
        with TemporaryDirectory() as tmp:
            output_dir = Path(tmp) / "new-output"
            app = UnmultApp()
            try:
                app.output_dir.set(str(output_dir))

                with patch("unmult_tool.open_path_in_file_manager") as open_path:
                    app.open_output_dir()

                self.assertTrue(output_dir.exists())
                open_path.assert_called_once_with(output_dir)
            finally:
                self.destroy_app(app)

    def test_context_menus_expose_file_and_preview_actions(self):
        app = UnmultApp()
        try:
            file_labels = [
                app.file_list_context_menu.entrycget(index, "label")
                for index in range(app.file_list_context_menu.index("end") + 1)
                if app.file_list_context_menu.type(index) != "separator"
            ]
            preview_labels = [
                app.preview_context_menu.entrycget(index, "label")
                for index in range(app.preview_context_menu.index("end") + 1)
                if app.preview_context_menu.type(index) != "separator"
            ]

            self.assertIn("保存并导出此图", file_labels)
            self.assertIn("移除此图", file_labels)
            self.assertIn("保存并导出当前图", preview_labels)
            self.assertIn("打开输出文件夹", preview_labels)
        finally:
            self.destroy_app(app)

    def test_overwrite_mode_keeps_same_stem_batch_outputs_unique(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            first_dir = root / "first"
            second_dir = root / "second"
            output_dir = root / "out"
            first_dir.mkdir()
            second_dir.mkdir()
            output_dir.mkdir()
            first = first_dir / "same.jpg"
            second = second_dir / "same.jpg"
            Image.new("RGB", (2, 2), (50, 0, 0)).save(first)
            Image.new("RGB", (2, 2), (100, 0, 0)).save(second)

            written = process_images(
                [first, second],
                output_dir,
                UnmultSettings(),
                overwrite=True,
            )

            self.assertEqual(len(written), 2)
            self.assertEqual(len(set(written)), 2)
            self.assertTrue(all(path.exists() for path in written))

    def test_overwrite_mode_does_not_replace_input_png(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "source.png"
            Image.new("RGBA", (2, 2), (25, 0, 0, 255)).save(source)

            written = process_images(
                [source],
                root,
                UnmultSettings(),
                overwrite=True,
            )

            self.assertNotEqual(source.resolve(), written[0].resolve())
            self.assertTrue(written[0].exists())
            with Image.open(source) as image:
                self.assertEqual(image.getpixel((0, 0)), (25, 0, 0, 255))

    def test_overwrite_mode_does_not_replace_existing_numbered_fallback(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "source.png"
            existing_fallback = root / "source_2.png"
            Image.new("RGBA", (2, 2), (25, 0, 0, 255)).save(source)
            Image.new("RGBA", (2, 2), (10, 20, 30, 255)).save(existing_fallback)

            written = process_images(
                [source],
                root,
                UnmultSettings(),
                overwrite=True,
            )

            self.assertEqual(written[0], root / "source_3.png")
            with Image.open(existing_fallback) as image:
                self.assertEqual(image.getpixel((0, 0)), (10, 20, 30, 255))

    def test_load_selected_preview_clears_stale_preview_on_open_error(self):
        app = UnmultApp()
        try:
            app.files = [Path("broken.png")]
            app.preview_source = Image.new("RGBA", (4, 4), (50, 0, 0, 255))
            app._set_preview_message("预览：old.png")
            app.messagebox.showerror = Mock()

            with patch("unmult_tool.Image.open", side_effect=OSError("broken image")):
                app.load_selected_preview()

            self.assertIsNone(app.preview_source)
            self.assertIsNone(app.preview_photo)
            self.assertEqual(app.preview_message_text, PREVIEW_EMPTY_TEXT)
            self.assertIn("预览失败", app.status.get())
            app.messagebox.showerror.assert_called_once()
        finally:
            self.destroy_app(app)

    def test_load_selected_preview_schedules_processing_instead_of_blocking_click(self):
        with TemporaryDirectory() as tmp:
            image_path = Path(tmp) / "demo.png"
            Image.new("RGBA", (4, 4), (50, 0, 0, 255)).save(image_path)

            app = UnmultApp()
            try:
                app.files = [image_path]
                app.update_preview = Mock()
                app.schedule_preview_update = Mock()

                app.load_selected_preview()

                app.update_preview.assert_not_called()
                app.schedule_preview_update.assert_called_once()
            finally:
                self.destroy_app(app)

    def test_refresh_file_list_preserves_current_selection(self):
        app = UnmultApp()
        try:
            first = Path("first.png")
            second = Path("second.png")
            third = Path("third.png")
            app.files = [first, second]
            app.refresh_file_list()
            app.file_list.selection_set(1)
            app.file_list.activate(1)

            app.files.append(third)
            app.refresh_file_list()

            self.assertEqual(app.file_list.curselection(), (1,))
            self.assertEqual(app.preview_position.get(), "2 / 3")
        finally:
            self.destroy_app(app)

    def test_save_current_settings_to_selected_file_marks_list_row(self):
        app = UnmultApp()
        try:
            image_path = Path("solid.png")
            app.files = [image_path]
            app.refresh_file_list()
            app.file_list.selection_set(0)
            app.processing_mode.set(PROCESSING_MODE_SOLID)
            app.key_color.set("#0000ff")
            app.color_tolerance.set(33)

            app.save_current_settings_to_selected_file()

            saved = app.file_settings[image_path]
            row_text = app.file_list.get(0)
            self.assertEqual(saved.processing_mode, PROCESSING_MODE_SOLID)
            self.assertEqual(saved.key_color, "#0000ff")
            self.assertEqual(saved.color_tolerance, 33)
            self.assertIn("[已保存]", row_text)
            self.assertIn("[纯色]", row_text)
            self.assertIn("solid.png", row_text)
        finally:
            self.destroy_app(app)

    def test_selecting_saved_file_restores_saved_settings_into_draft(self):
        with TemporaryDirectory() as tmp:
            first = Path(tmp) / "first.png"
            second = Path(tmp) / "second.png"
            Image.new("RGBA", (4, 4), (0, 255, 0, 255)).save(first)
            Image.new("RGBA", (4, 4), (50, 0, 0, 255)).save(second)

            app = UnmultApp()
            try:
                app.files = [first, second]
                app.file_settings[first] = UnmultSettings(
                    processing_mode=PROCESSING_MODE_SOLID,
                    key_color="#0000ff",
                    color_tolerance=33,
                    color_softness=44,
                    edge_contract=2,
                    alpha_cutoff=20,
                    fringe_cleanup=75,
                )
                app.file_settings[second] = UnmultSettings(
                    processing_mode="unmult",
                    black_point=17,
                    white_point=220,
                    gamma=1.4,
                    mode="luma",
                )
                app.refresh_file_list()

                app.file_list.selection_set(0)
                app.load_selected_preview()
                app.root.update()

                self.assertEqual(app.processing_mode.get(), PROCESSING_MODE_SOLID)
                self.assertEqual(app.key_color.get(), "#0000ff")
                self.assertEqual(app.color_tolerance.get(), 33)
                self.assertEqual(app.color_softness.get(), 44)
                self.assertEqual(app.edge_contract.get(), 2)
                self.assertEqual(app.alpha_cutoff.get(), 20)
                self.assertEqual(app.fringe_cleanup.get(), 75)

                app.file_list.selection_clear(0, app.tk.END)
                app.file_list.selection_set(1)
                app.load_selected_preview()
                app.root.update()

                self.assertEqual(app.processing_mode.get(), "unmult")
                self.assertEqual(app.black_point.get(), 17)
                self.assertEqual(app.white_point.get(), 220)
                self.assertAlmostEqual(app.gamma.get(), 1.4)
                self.assertEqual(app.mode.get(), "luma")
            finally:
                self.destroy_app(app)

    def test_refresh_file_list_clears_preview_when_selected_file_is_removed(self):
        app = UnmultApp()
        try:
            first = Path("first.png")
            second = Path("second.png")
            app.files = [first, second]
            app.refresh_file_list()
            app.file_list.selection_set(1)
            app.file_list.activate(1)
            app.preview_source = Image.new("RGBA", (4, 4), (50, 0, 0, 255))
            app._set_preview_message("预览：second.png")

            app.files = [first]
            app.refresh_file_list()

            self.assertEqual(app.file_list.curselection(), ())
            self.assertIsNone(app.preview_source)
            self.assertIsNone(app.preview_photo)
            self.assertEqual(app.preview_message_text, PREVIEW_EMPTY_TEXT)
            self.assertEqual(app.preview_position.get(), "0 / 1")
        finally:
            self.destroy_app(app)

    def test_clear_files_restores_preview_empty_state(self):
        app = UnmultApp()
        try:
            app._set_preview_message("预览：demo.png")
            app.clear_files()
            self.assertEqual(app.preview_message_text, PREVIEW_EMPTY_TEXT)
        finally:
            self.destroy_app(app)


if __name__ == "__main__":
    unittest.main()
