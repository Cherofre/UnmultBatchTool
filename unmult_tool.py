from __future__ import annotations

import argparse
import json
import math
import os
import queue
import re
import subprocess
import sys
import threading
import urllib.error
import urllib.request
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Callable, Iterable, Sequence
from urllib.parse import unquote, urlparse

from PIL import Image, ImageFilter, ImageTk


APP_VERSION = "1.1.0"
APP_NAME = "透明批处理工具"
PROJECT_OWNER = "Cherofre"
PROJECT_REPO = "UnmultBatchTool"
PROJECT_RELEASES_URL = f"https://github.com/{PROJECT_OWNER}/{PROJECT_REPO}/releases"
LATEST_RELEASE_API_URL = (
    f"https://api.github.com/repos/{PROJECT_OWNER}/{PROJECT_REPO}/releases/latest"
)

SUPPORTED_EXTENSIONS = {
    ".bmp",
    ".jpg",
    ".jpeg",
    ".png",
    ".tif",
    ".tiff",
    ".webp",
}

PROCESSING_MODE_UNMULT = "unmult"
PROCESSING_MODE_SOLID = "solid"
PREVIEW_MAX_EDGE = 512
PREVIEW_EMPTY_TEXT = "拖入图片或从左侧列表选择素材"


def resource_path(relative_path: str) -> Path:
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    return base / relative_path

UI_COLORS = {
    "app_bg": "#101318",
    "header_bg": "#12161b",
    "panel_bg": "#151a20",
    "card_bg": "#171c22",
    "surface": "#202833",
    "surface_hover": "#2b3541",
    "field_bg": "#11161b",
    "preview_bg": "#050607",
    "preview_stage_bg": "#0c1117",
    "border": "#343d49",
    "border_soft": "#252d36",
    "border_strong": "#596675",
    "text": "#f8fafc",
    "title_text": "#fff1df",
    "muted": "#c3cad4",
    "muted_soft": "#909aa8",
    "accent": "#ff8a3d",
    "accent_hover": "#ffad70",
    "accent_pressed": "#d9641f",
    "accent_soft": "#432719",
    "accent_text": "#111318",
    "slider_track": "#3a4450",
    "slider_fill": "#ff8a3d",
    "slider_handle": "#ffe0c2",
    "selection": "#47301f",
    "scrollbar_trough": "#11161b",
    "scrollbar_thumb": "#586472",
    "scrollbar_thumb_hover": "#ff8a3d",
    "zoom_button_bg": "#1b222b",
    "zoom_button_hover": "#26313c",
    "zoom_button_pressed": "#3b2719",
    "zoom_button_border": "#3b4653",
    "status_bg": "#13171c",
    "success": "#52d18a",
}

UI_FONTS = {
    "base": ("Microsoft YaHei UI", 10),
    "small": ("Microsoft YaHei UI", 10),
    "title": ("Microsoft YaHei UI", 15, "bold"),
    "section": ("Microsoft YaHei UI", 10, "bold"),
    "button": ("Microsoft YaHei UI", 10, "bold"),
}

UI_RADII = {
    "panel": 12,
    "button": 9,
    "input": 8,
    "control": 8,
    "drop": 10,
}


def _version_key(version: str) -> tuple[int, ...]:
    cleaned = version.strip().lstrip("vV").split("-", 1)[0].split("+", 1)[0]
    parts = []
    for part in cleaned.split("."):
        match = re.match(r"\d+", part)
        parts.append(int(match.group(0)) if match else 0)
    while len(parts) < 3:
        parts.append(0)
    return tuple(parts)


def is_newer_version(latest_version: str, current_version: str = APP_VERSION) -> bool:
    return _version_key(latest_version) > _version_key(current_version)


def fetch_latest_release(
    api_url: str = LATEST_RELEASE_API_URL,
    timeout: int = 8,
) -> dict[str, str]:
    request = urllib.request.Request(
        api_url,
        headers={"User-Agent": f"{PROJECT_REPO}/{APP_VERSION}"},
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


def check_update_status(
    current_version: str = APP_VERSION,
    fetcher: Callable[[], dict[str, str]] = fetch_latest_release,
) -> tuple[str, str]:
    try:
        release = fetcher()
    except (OSError, urllib.error.URLError, json.JSONDecodeError) as exc:
        return (
            "检查更新失败",
            f"当前版本：{current_version}\n无法连接更新服务器：{exc}",
        )

    latest = str(release.get("tag_name") or "").strip()
    if not latest:
        return (
            "检查更新失败",
            f"当前版本：{current_version}\n远端 release 信息无效。",
        )

    release_url = str(release.get("html_url") or PROJECT_RELEASES_URL)
    if is_newer_version(latest, current_version):
        return (
            "发现新版本",
            f"当前版本：{current_version}\n最新版本：{latest}\n下载地址：{release_url}",
        )
    return (
        "已是最新版本",
        f"当前版本：{current_version}\n最新版本：{latest}\n{PROJECT_RELEASES_URL}",
    )


def _path_from_drop_item(item: str) -> Path:
    if item.startswith("file://"):
        parsed = urlparse(item)
        path = unquote(parsed.path)
        if len(path) >= 3 and path[0] == "/" and path[2] == ":":
            path = path[1:]
        return Path(path)
    return Path(item)


def parse_dropped_paths(
    data: str,
    splitlist: Callable[[str], Sequence[str]],
) -> list[Path]:
    if not data.strip():
        return []
    return [_path_from_drop_item(item) for item in splitlist(data) if item]


def _to_rgba_8bit(image: Image.Image) -> Image.Image:
    if image.mode.startswith("I;16"):
        grayscale = image.point(lambda value: value / 256).convert("L")
        return grayscale.convert("RGBA")
    return image.convert("RGBA")


def make_preview_source(
    image: Image.Image,
    max_edge: int = PREVIEW_MAX_EDGE,
) -> Image.Image:
    preview = _to_rgba_8bit(image)
    if max(preview.size) > max_edge:
        preview = preview.copy()
        preview.thumbnail((max_edge, max_edge), Image.Resampling.LANCZOS)
    return preview


@dataclass(frozen=True)
class UnmultSettings:
    black_point: int = 0
    white_point: int = 255
    gamma: float = 1.0
    mode: str = "max"
    premultiplied_output: bool = False
    processing_mode: str = PROCESSING_MODE_UNMULT
    key_color: str = "#00ff00"
    color_tolerance: int = 24
    color_softness: int = 32
    edge_contract: int = 1
    alpha_cutoff: int = 12
    fringe_cleanup: int = 100


def _clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def _luminance(r: int, g: int, b: int, mode: str) -> float:
    if mode == "luma":
        return 0.2126 * r + 0.7152 * g + 0.0722 * b
    if mode == "average":
        return (r + g + b) / 3
    return max(r, g, b)


def unmult_image(image: Image.Image, settings: UnmultSettings) -> Image.Image:
    """Remove a black matte by estimating alpha and un-premultiplying RGB."""
    source = _to_rgba_8bit(image)
    pixels = source.load()
    width, height = source.size
    output = Image.new("RGBA", source.size)
    out_pixels = output.load()

    black = _clamp(settings.black_point, 0, 254)
    white = _clamp(settings.white_point, black + 1, 255)
    scale = 255 / (white - black)
    gamma = max(0.05, settings.gamma)

    for y in range(height):
        for x in range(width):
            r, g, b, existing_alpha = pixels[x, y]
            brightness = _luminance(r, g, b, settings.mode)
            alpha_float = _clamp((brightness - black) * scale / 255, 0, 1)
            if gamma != 1:
                alpha_float = math.pow(alpha_float, gamma)
            alpha_float *= existing_alpha / 255
            alpha = int(round(alpha_float * 255))

            if alpha <= 0:
                out_pixels[x, y] = (0, 0, 0, 0)
                continue

            if settings.premultiplied_output:
                out_pixels[x, y] = (r, g, b, alpha)
                continue

            inv_alpha = 255 / alpha
            out_r = int(round(_clamp(r * inv_alpha, 0, 255)))
            out_g = int(round(_clamp(g * inv_alpha, 0, 255)))
            out_b = int(round(_clamp(b * inv_alpha, 0, 255)))
            out_pixels[x, y] = (out_r, out_g, out_b, alpha)

    return output


def parse_hex_color(value: str) -> tuple[int, int, int]:
    color = value.strip()
    if color.startswith("#"):
        color = color[1:]
    if len(color) == 3:
        color = "".join(channel * 2 for channel in color)
    if not re.fullmatch(r"[0-9a-fA-F]{6}", color):
        raise ValueError("颜色需要是 #RRGGBB 格式。")
    return (
        int(color[0:2], 16),
        int(color[2:4], 16),
        int(color[4:6], 16),
    )


def _dominant_key_channel(r: int, g: int, b: int) -> int | None:
    channels = (r, g, b)
    high = max(channels)
    low = min(channels)
    if high - low < 32 or channels.count(high) != 1:
        return None
    return channels.index(high)


def remove_solid_color_background(
    image: Image.Image,
    settings: UnmultSettings,
) -> Image.Image:
    source = _to_rgba_8bit(image)
    pixels = source.load()
    width, height = source.size
    output = Image.new("RGBA", source.size)
    out_pixels = output.load()

    key_r, key_g, key_b = parse_hex_color(settings.key_color)
    tolerance = _clamp(settings.color_tolerance, 0, 255)
    softness = _clamp(settings.color_softness, 0, 255)
    fringe_cleanup = _clamp(settings.fringe_cleanup, 0, 100) / 100
    key_channel = _dominant_key_channel(key_r, key_g, key_b)

    for y in range(height):
        for x in range(width):
            r, g, b, existing_alpha = pixels[x, y]
            distance = max(abs(r - key_r), abs(g - key_g), abs(b - key_b))

            if distance <= tolerance:
                alpha_float = 0
            elif softness <= 0:
                alpha_float = 1
            else:
                alpha_float = _clamp((distance - tolerance) / softness, 0, 1)

            used_spill_alpha = False
            if (
                key_channel is not None
                and fringe_cleanup > 0
                and alpha_float >= 0.999
            ):
                channels = [r, g, b]
                key_value = channels[key_channel]
                other_max = max(
                    channels[index]
                    for index in range(3)
                    if index != key_channel
                )
                if key_value - other_max > tolerance:
                    chroma_alpha = _clamp(other_max / key_value, 0, 1)
                    spill_alpha = 1 - (1 - chroma_alpha) * fringe_cleanup
                    if spill_alpha < alpha_float:
                        alpha_float = spill_alpha
                        used_spill_alpha = True

            alpha = int(round(alpha_float * existing_alpha))
            if alpha <= 0:
                out_pixels[x, y] = (0, 0, 0, 0)
            else:
                if used_spill_alpha:
                    channels = [r, g, b]
                    other_max = max(
                        channels[index]
                        for index in range(3)
                        if index != key_channel
                    )
                    channels[key_channel] = int(
                        round(
                            channels[key_channel]
                            + (other_max - channels[key_channel]) * fringe_cleanup
                        )
                    )
                    r, g, b = channels
                elif alpha_float < 0.999 and fringe_cleanup > 0:
                    inverse_alpha = 1 / max(alpha_float, 0.001)
                    clean_r = _clamp((r - key_r * (1 - alpha_float)) * inverse_alpha, 0, 255)
                    clean_g = _clamp((g - key_g * (1 - alpha_float)) * inverse_alpha, 0, 255)
                    clean_b = _clamp((b - key_b * (1 - alpha_float)) * inverse_alpha, 0, 255)
                    r = int(round(r + (clean_r - r) * fringe_cleanup))
                    g = int(round(g + (clean_g - g) * fringe_cleanup))
                    b = int(round(b + (clean_b - b) * fringe_cleanup))
                out_pixels[x, y] = (r, g, b, alpha)

    alpha = output.getchannel("A")
    alpha_cutoff = int(round(_clamp(settings.alpha_cutoff, 0, 255)))
    if alpha_cutoff > 0:
        alpha = alpha.point(lambda value: 0 if value <= alpha_cutoff else value)
    edge_contract = int(round(_clamp(settings.edge_contract, 0, 8)))
    for _ in range(edge_contract):
        alpha = alpha.filter(ImageFilter.MinFilter(3))
    output.putalpha(alpha)
    return output


def process_image(image: Image.Image, settings: UnmultSettings) -> Image.Image:
    if settings.processing_mode == PROCESSING_MODE_SOLID:
        return remove_solid_color_background(image, settings)
    return unmult_image(image, settings)


def collect_images(paths: Sequence[Path], recursive: bool = False) -> list[Path]:
    images: list[Path] = []
    for path in paths:
        if path.is_dir():
            iterator = path.rglob("*") if recursive else path.iterdir()
            images.extend(
                item
                for item in iterator
                if item.is_file() and item.suffix.lower() in SUPPORTED_EXTENSIONS
            )
            continue

        if path.is_file() and path.suffix.lower() in SUPPORTED_EXTENSIONS:
            images.append(path)

    return sorted(dict.fromkeys(images))


def _path_key(path: Path | str) -> str:
    return os.path.normcase(str(Path(path).expanduser().resolve(strict=False)))


def output_path_for(
    input_path: Path,
    output_dir: Path,
    suffix: str,
    overwrite: bool,
    reserved_paths: set[str] | None = None,
    protected_paths: Iterable[Path | str] | None = None,
) -> Path:
    output_dir.mkdir(parents=True, exist_ok=True)
    reserved_keys = reserved_paths if reserved_paths is not None else set()
    protected_keys = {_path_key(input_path)}
    if protected_paths is not None:
        protected_keys.update(_path_key(path) for path in protected_paths)

    name_suffix = "" if overwrite else suffix
    index = 1
    while True:
        if index == 1:
            candidate = output_dir / f"{input_path.stem}{name_suffix}.png"
        else:
            candidate = output_dir / f"{input_path.stem}{name_suffix}_{index}.png"
        candidate_key = _path_key(candidate)
        conflicts_with_input = candidate_key in protected_keys
        conflicts_with_reserved = candidate_key in reserved_keys
        conflicts_with_existing = candidate.exists() and (not overwrite or index > 1)
        if not (
            conflicts_with_input
            or conflicts_with_reserved
            or conflicts_with_existing
        ):
            return candidate
        index += 1


def process_images(
    image_paths: Iterable[Path],
    output_dir: Path,
    settings: UnmultSettings,
    suffix: str = "_unmult",
    overwrite: bool = False,
    reserved_paths: set[str] | None = None,
    protected_paths: Iterable[Path | str] | None = None,
) -> list[Path]:
    written: list[Path] = []
    image_paths = list(image_paths)
    protected_keys = {_path_key(path) for path in image_paths}
    if protected_paths is not None:
        protected_keys.update(_path_key(path) for path in protected_paths)
    if reserved_paths is None:
        reserved_paths = set()

    for image_path in image_paths:
        with Image.open(image_path) as image:
            output = process_image(image, settings)
        destination = output_path_for(
            image_path,
            output_dir,
            suffix,
            overwrite,
            reserved_paths,
            protected_keys,
        )
        output.save(destination, "PNG")
        reserved_paths.add(_path_key(destination))
        written.append(destination)
    return written


def open_path_in_file_manager(path: Path) -> None:
    if os.name == "nt":
        os.startfile(str(path))  # type: ignore[attr-defined]
        return
    opener = "open" if sys.platform == "darwin" else "xdg-open"
    subprocess.Popen([opener, str(path)])


def checkerboard(size: tuple[int, int], cell: int = 16) -> Image.Image:
    width, height = size
    image = Image.new("RGB", size, "#d9d9d9")
    pixels = image.load()
    for y in range(height):
        for x in range(width):
            if (x // cell + y // cell) % 2:
                pixels[x, y] = (245, 245, 245)
    return image


def composite_preview(image: Image.Image, background: str = "checker") -> Image.Image:
    rgba = image.convert("RGBA")
    if background == "black":
        base = Image.new("RGBA", rgba.size, (0, 0, 0, 255))
    elif background == "white":
        base = Image.new("RGBA", rgba.size, (255, 255, 255, 255))
    else:
        base = checkerboard(rgba.size).convert("RGBA")
    base.alpha_composite(rgba)
    return base.convert("RGB")


class UnmultApp:
    def __init__(self) -> None:
        import tkinter as tk
        from tkinter import filedialog, messagebox, ttk

        try:
            from tkinterdnd2 import DND_FILES, TkinterDnD
        except ImportError:
            DND_FILES = None
            TkinterDnD = None

        self.tk = tk
        self.ttk = ttk
        self.filedialog = filedialog
        self.messagebox = messagebox
        self.drop_file_token = DND_FILES

        self.root = TkinterDnD.Tk() if TkinterDnD is not None else tk.Tk()
        self.root.title(APP_NAME)
        self.root.geometry("1280x760")
        self.root.minsize(1120, 680)
        self.app_icon_photo = None
        self._load_app_icon()
        self.dark_title_bar_attempted = False
        self.dark_title_bar_enabled = False
        self.style = ttk.Style(self.root)
        self._configure_style()

        self.files: list[Path] = []
        self.file_list_paths: list[Path] = []
        self.file_settings: dict[Path, UnmultSettings] = {}
        self.preview_source: Image.Image | None = None
        self.preview_photo: ImageTk.PhotoImage | None = None
        self.preview_display_image: Image.Image | None = None
        self.preview_image_item: int | None = None
        self.preview_backdrop_item: int | None = None
        self.preview_empty_checker_items: list[int] = []
        self.preview_text_item: int | None = None
        self.preview_message_text = PREVIEW_EMPTY_TEXT
        self.processed_preview_key: tuple[int, UnmultSettings] | None = None
        self.processed_preview_image: Image.Image | None = None
        self.composite_preview_key: tuple[int, UnmultSettings, str] | None = None
        self.composite_preview_image: Image.Image | None = None
        self.preview_job: str | None = None
        self.worker_poll_job: str | None = None
        self.toast_after_job: str | None = None
        self.toast_visible = False
        self.about_window = None
        self.about_update_button = None
        self.about_version_label = None
        self.is_processing = False
        self.slider_canvases: list[object] = []
        self.slider_value_entries: list[object] = []
        self.slider_entries_by_label: dict[str, object] = {}
        self.slider_entry_committers: dict[object, Callable[[], str]] = {}
        self.slider_entry_shells_by_label: dict[str, object] = {}
        self.section_headers: dict[str, object] = {}
        self.section_title_labels: dict[str, object] = {}
        self.section_accent_rules: dict[str, object] = {}
        self.rounded_backgrounds: list[object] = []
        self.active_setting_entry = None
        self.worker_queue: queue.Queue[tuple[str, object]] = queue.Queue()

        self.black_point = tk.IntVar(value=0)
        self.white_point = tk.IntVar(value=255)
        self.gamma = tk.DoubleVar(value=1.0)
        self.mode = tk.StringVar(value="max")
        self.processing_mode = tk.StringVar(value=PROCESSING_MODE_UNMULT)
        self.key_color = tk.StringVar(value="#00ff00")
        self.color_tolerance = tk.IntVar(value=24)
        self.color_softness = tk.IntVar(value=32)
        self.edge_contract = tk.IntVar(value=1)
        self.alpha_cutoff = tk.IntVar(value=12)
        self.fringe_cleanup = tk.IntVar(value=100)
        self.show_solid_advanced_edges = tk.BooleanVar(value=False)
        self.preview_zoom = tk.DoubleVar(value=1.0)
        self.preview_zoom_text = tk.StringVar(value="100%")
        self.preview_fit_mode = True
        self.preview_pan = (0, 0)
        self.preview_pan_start = (0, 0)
        self.preview_pan_origin = (0, 0)
        self.preview_bg = tk.StringVar(value="checker")
        self.suffix = tk.StringVar(value="_unmult")
        self.output_dir = tk.StringVar(value=str(Path.cwd() / "unmult_output"))
        self.recursive = tk.BooleanVar(value=False)
        self.overwrite = tk.BooleanVar(value=False)
        self.premultiplied_output = tk.BooleanVar(value=False)
        self.preview_position = tk.StringVar(value="0 / 0")
        self.status = tk.StringVar(value="请选择图片或文件夹。")

        self._build_ui()
        self.dark_title_bar_enabled = self._apply_dark_title_bar()
        self.status_trace_id = self.status.trace_add("write", self._on_status_changed)
        self.root.bind_all("<ButtonPress-1>", self._commit_setting_entry_on_click, add="+")
        self._enable_drag_and_drop()
        self._poll_worker_queue()

    def run(self) -> None:
        self.root.mainloop()

    def _load_app_icon(self) -> None:
        icon_path = resource_path("assets/app-logo.png")
        if not icon_path.exists():
            return
        try:
            with Image.open(icon_path) as image:
                icon = image.copy()
            icon.thumbnail((256, 256), Image.Resampling.LANCZOS)
            self.app_icon_photo = ImageTk.PhotoImage(icon)
            self.root.iconphoto(True, self.app_icon_photo)
        except Exception:
            self.app_icon_photo = None

    def _apply_dark_title_bar(self) -> bool:
        self.dark_title_bar_attempted = True
        if sys.platform != "win32":
            return False
        try:
            import ctypes
            from ctypes import wintypes

            self.root.update_idletasks()
            frame_handle = self.root.tk.call("wm", "frame", self.root._w)
            hwnd_value = int(frame_handle, 0) if frame_handle else self.root.winfo_id()
            hwnd = wintypes.HWND(hwnd_value)
            enabled = ctypes.c_int(1)
            size = ctypes.sizeof(enabled)
            dwm = ctypes.windll.dwmapi
            applied = False
            for attribute in (20, 19):
                result = dwm.DwmSetWindowAttribute(
                    hwnd,
                    ctypes.c_uint(attribute),
                    ctypes.byref(enabled),
                    ctypes.c_uint(size),
                )
                applied = applied or result == 0

            def color_ref(hex_color: str) -> int:
                value = hex_color.lstrip("#")
                red = int(value[0:2], 16)
                green = int(value[2:4], 16)
                blue = int(value[4:6], 16)
                return red | (green << 8) | (blue << 16)

            for attribute, color in (
                (34, UI_COLORS["border_soft"]),
                (35, UI_COLORS["app_bg"]),
                (36, UI_COLORS["text"]),
            ):
                color_value = ctypes.c_int(color_ref(color))
                dwm.DwmSetWindowAttribute(
                    hwnd,
                    ctypes.c_uint(attribute),
                    ctypes.byref(color_value),
                    ctypes.c_uint(ctypes.sizeof(color_value)),
                )
            return applied
        except Exception:
            return False

    def _configure_style(self) -> None:
        colors = UI_COLORS
        fonts = UI_FONTS
        if "clam" in self.style.theme_names():
            self.style.theme_use("clam")

        self.root.configure(background=colors["app_bg"])
        self.root.option_add("*Font", fonts["base"])
        self.root.option_add("*Listbox.Font", fonts["small"])
        self.root.option_add("*Listbox.Background", colors["card_bg"])
        self.root.option_add("*Listbox.Foreground", colors["text"])
        self.root.option_add("*Listbox.selectBackground", colors["selection"])
        self.root.option_add("*Listbox.selectForeground", colors["text"])
        self.root.option_add("*Listbox.BorderWidth", 0)
        self.root.option_add("*Listbox.Relief", "flat")

        self.style.configure(".", font=fonts["base"])
        self.style.configure("TFrame", background=colors["app_bg"])
        self.style.configure("Panel.TFrame", background=colors["card_bg"])
        self.style.configure("Card.TFrame", background=colors["card_bg"])
        self.style.configure(
            "TLabel",
            background=colors["app_bg"],
            foreground=colors["text"],
        )
        self.style.configure(
            "Muted.TLabel",
            background=colors["app_bg"],
            foreground=colors["muted"],
            font=fonts["small"],
        )
        self.style.configure(
            "Title.TLabel",
            background=colors["app_bg"],
            foreground=colors["title_text"],
            font=fonts["title"],
        )
        self.style.configure(
            "TButton",
            background=colors["surface"],
            foreground=colors["text"],
            bordercolor=colors["border"],
            focusthickness=2,
            focuscolor=colors["accent"],
            font=fonts["button"],
            padding=(10, 7),
            relief="flat",
        )
        self.style.map(
            "TButton",
            background=[
                ("pressed", colors["border_soft"]),
                ("active", colors["surface_hover"]),
            ],
            bordercolor=[("focus", colors["accent"])],
            foreground=[("disabled", colors["muted_soft"])],
        )
        self.style.configure(
            "Accent.TButton",
            background=colors["accent"],
            foreground=colors["accent_text"],
            bordercolor=colors["accent"],
            font=fonts["button"],
            padding=(12, 8),
        )
        self.style.map(
            "Accent.TButton",
            background=[
                ("pressed", colors["accent_pressed"]),
                ("active", colors["accent_hover"]),
            ],
            foreground=[("disabled", colors["surface"])],
        )
        self.style.configure(
            "TLabelFrame",
            background=colors["panel_bg"],
            bordercolor=colors["border"],
            lightcolor=colors["border"],
            darkcolor=colors["border"],
            relief="solid",
            padding=8,
        )
        self.style.configure(
            "TLabelFrame.Label",
            background=colors["panel_bg"],
            foreground=colors["title_text"],
            font=fonts["section"],
        )
        self.style.configure(
            "TEntry",
            fieldbackground=colors["field_bg"],
            foreground=colors["text"],
            bordercolor=colors["border"],
            lightcolor=colors["border"],
            darkcolor=colors["border"],
            insertcolor=colors["text"],
            padding=(7, 6),
        )
        self.style.configure(
            "Rounded.TEntry",
            fieldbackground=colors["field_bg"],
            foreground=colors["text"],
            bordercolor=colors["field_bg"],
            lightcolor=colors["field_bg"],
            darkcolor=colors["field_bg"],
            insertcolor=colors["text"],
            relief="flat",
            padding=(7, 5),
        )
        self.style.configure(
            "TCombobox",
            fieldbackground=colors["field_bg"],
            background=colors["field_bg"],
            foreground=colors["text"],
            bordercolor=colors["border"],
            arrowcolor=colors["muted"],
            padding=(6, 5),
        )
        self.style.configure(
            "Rounded.TCombobox",
            fieldbackground=colors["field_bg"],
            background=colors["field_bg"],
            foreground=colors["text"],
            bordercolor=colors["field_bg"],
            lightcolor=colors["field_bg"],
            darkcolor=colors["field_bg"],
            arrowcolor=colors["muted"],
            relief="flat",
            padding=(6, 5),
        )
        self.style.map(
            "TCombobox",
            fieldbackground=[("readonly", colors["field_bg"])],
            selectbackground=[("readonly", colors["selection"])],
            selectforeground=[("readonly", colors["text"])],
        )
        self.style.map(
            "Rounded.TCombobox",
            fieldbackground=[("readonly", colors["field_bg"])],
            selectbackground=[("readonly", colors["selection"])],
            selectforeground=[("readonly", colors["text"])],
        )
        self.style.configure(
            "TScale",
            background=colors["card_bg"],
            troughcolor=colors["slider_track"],
            bordercolor=colors["border"],
            lightcolor=colors["border"],
            darkcolor=colors["border"],
        )
        self.style.configure(
            "TCheckbutton",
            background=colors["card_bg"],
            foreground=colors["text"],
            focuscolor=colors["accent"],
            indicatorbackground=colors["surface"],
            indicatorforeground=colors["accent"],
            bordercolor=colors["border"],
        )
        self.style.map(
            "TCheckbutton",
            background=[("active", colors["card_bg"])],
            foreground=[("disabled", colors["muted"])],
        )
        self.style.configure(
            "Vertical.TScrollbar",
            background=colors["scrollbar_thumb"],
            troughcolor=colors["scrollbar_trough"],
            bordercolor=colors["scrollbar_trough"],
            lightcolor=colors["scrollbar_trough"],
            darkcolor=colors["scrollbar_trough"],
            arrowcolor=colors["scrollbar_thumb"],
            relief="flat",
            gripcount=0,
            width=10,
        )
        self.style.map(
            "Vertical.TScrollbar",
            background=[("active", colors["scrollbar_thumb_hover"])],
            arrowcolor=[("active", colors["scrollbar_thumb_hover"])],
        )
        self.style.layout(
            "Vertical.TScrollbar",
            [
                (
                    "Vertical.Scrollbar.trough",
                    {
                        "sticky": "ns",
                        "children": [
                            (
                                "Vertical.Scrollbar.thumb",
                                {"expand": "1", "sticky": "nswe"},
                            )
                        ],
                    },
                )
            ],
        )
        self.style.configure("Header.TFrame", background=colors["header_bg"])
        self.style.configure("Sidebar.TFrame", background=colors["panel_bg"])
        self.style.configure(
            "Preview.TFrame",
            background=colors["preview_bg"],
            bordercolor=colors["border"],
            relief="solid",
        )
        self.style.configure(
            "Preview.TLabel",
            background=colors["preview_bg"],
            foreground=colors["muted"],
            font=fonts["base"],
        )
        self.style.configure(
            "Status.TLabel",
            background=colors["status_bg"],
            foreground=colors["muted"],
            font=fonts["small"],
            padding=(12, 7),
        )

    def _build_ui(self) -> None:
        root = self.root
        tk = self.tk
        colors = UI_COLORS

        root.columnconfigure(0, weight=1)
        root.rowconfigure(1, weight=1)

        self._build_toolbar(root)

        content = tk.Frame(root, bg=colors["app_bg"], bd=0, highlightthickness=0)
        content.grid(row=1, column=0, sticky="nsew", padx=12, pady=(6, 10))
        content.columnconfigure(0, weight=1)
        content.rowconfigure(0, weight=1)
        self.content = content

        main_pane = tk.PanedWindow(
            content,
            orient="horizontal",
            bg=colors["panel_bg"],
            bd=0,
            sashwidth=9,
            sashpad=0,
            sashrelief="flat",
            showhandle=False,
            handlesize=18,
            handlepad=260,
            opaqueresize=True,
        )
        main_pane.grid(row=0, column=0, sticky="nsew")
        self.main_pane = main_pane

        side = self.ttk.Frame(main_pane, style="Sidebar.TFrame", padding=10, width=420)
        side.columnconfigure(0, weight=1)
        side.rowconfigure(0, weight=1)
        self.sidebar = side

        sidebar_split = tk.PanedWindow(
            side,
            orient="vertical",
            bg=colors["panel_bg"],
            bd=0,
            sashwidth=9,
            sashpad=0,
            sashrelief="flat",
            showhandle=False,
            handlesize=18,
            handlepad=130,
            opaqueresize=True,
        )
        sidebar_split.grid(row=0, column=0, sticky="nsew")
        self.sidebar_split = sidebar_split

        self.file_list_pane = tk.Frame(sidebar_split, bg=colors["panel_bg"], bd=0, highlightthickness=0)
        self.file_list_pane.columnconfigure(0, weight=1)
        self.file_list_pane.rowconfigure(0, weight=1)
        self.settings_pane = tk.Frame(sidebar_split, bg=colors["panel_bg"], bd=0, highlightthickness=0)
        self.settings_pane.columnconfigure(0, weight=1)
        self.settings_pane.rowconfigure(0, weight=1)
        sidebar_split.add(self.file_list_pane, minsize=150, height=230, stretch="never")
        sidebar_split.add(self.settings_pane, minsize=260, stretch="always")

        self._build_file_list_section(self.file_list_pane, row=0)
        self._build_settings_section(self.settings_pane, row=0)

        right = tk.Frame(main_pane, bg=colors["panel_bg"], bd=0, highlightthickness=0)
        right.columnconfigure(0, weight=1)
        right.rowconfigure(0, weight=1)
        self.preview_column = right
        main_pane.add(side, minsize=350, width=420, stretch="never")
        main_pane.add(right, minsize=620, stretch="always")

        self._build_preview_area(right, row=0)
        self._build_export_section(right, row=1)
        self._build_toast(root)

    def _build_toolbar(self, parent) -> None:
        tk = self.tk
        colors = UI_COLORS
        toolbar = tk.Frame(
            parent,
            bg=colors["app_bg"],
            highlightthickness=0,
            bd=0,
            padx=12,
            pady=5,
        )
        toolbar.grid(row=0, column=0, sticky="ew")
        toolbar.columnconfigure(8, weight=1)
        self.toolbar = toolbar

        self.add_files_button = self._create_button(
            toolbar,
            "添加文件",
            self.add_files,
            width=98,
            height=34,
        )
        self.add_files_button.grid(
            row=0,
            column=0,
            padx=(0, 8),
        )
        self.add_folder_button = self._create_button(
            toolbar,
            "添加文件夹",
            self.add_folder,
            width=112,
            height=34,
        )
        self.add_folder_button.grid(
            row=0,
            column=1,
            padx=(0, 8),
        )
        self.recursive_checkbutton = self.ttk.Checkbutton(
            toolbar,
            text="包含子文件夹",
            variable=self.recursive,
        )
        self.recursive_checkbutton.grid(row=0, column=2, sticky="w", padx=(0, 12))
        self._toolbar_separator(toolbar).grid(row=0, column=3, sticky="ns", padx=(4, 12))
        self.help_button = self._create_button(
            toolbar,
            "使用说明",
            self.show_help,
            width=98,
            height=34,
        )
        self.help_button.grid(
            row=0,
            column=9,
            padx=(0, 8),
        )
        self.about_button = self._create_button(
            toolbar,
            "关于",
            self.show_about,
            width=70,
            height=34,
        )
        self.about_button.grid(
            row=0,
            column=10,
        )

    def _toolbar_separator(self, parent):
        return self.tk.Frame(parent, width=1, bg=UI_COLORS["border_soft"], bd=0)

    def _visual_background(self, widget, fallback: str) -> str:
        bg = getattr(widget, "visual_bg", None)
        if bg:
            return bg
        try:
            return widget.cget("background")
        except self.tk.TclError:
            return fallback

    def _rounded_rect_points(
        self,
        x1: float,
        y1: float,
        x2: float,
        y2: float,
        radius: float,
    ) -> list[float]:
        radius = max(0, min(radius, (x2 - x1) / 2, (y2 - y1) / 2))
        return [
            x1 + radius,
            y1,
            x2 - radius,
            y1,
            x2,
            y1,
            x2,
            y1 + radius,
            x2,
            y2 - radius,
            x2,
            y2,
            x2 - radius,
            y2,
            x1 + radius,
            y2,
            x1,
            y2,
            x1,
            y2 - radius,
            x1,
            y1 + radius,
            x1,
            y1,
        ]

    def _create_rounded_rect(
        self,
        canvas,
        x1: float,
        y1: float,
        x2: float,
        y2: float,
        radius: float,
        **kwargs,
    ) -> int:
        return canvas.create_polygon(
            self._rounded_rect_points(x1, y1, x2, y2, radius),
            smooth=True,
            splinesteps=12,
            **kwargs,
        )

    def _install_rounded_background(
        self,
        widget,
        *,
        fill: str,
        outline: str,
        radius: int,
        parent_bg: str | None = None,
    ):
        if parent_bg is None:
            parent_bg = self._visual_background(widget.master, UI_COLORS["app_bg"])
        widget.configure(bg=parent_bg, bd=0, highlightthickness=0)
        widget.corner_radius = radius
        widget.visual_bg = fill

        canvas = self.tk.Canvas(
            widget,
            bg=parent_bg,
            bd=0,
            highlightthickness=0,
            takefocus=False,
        )
        canvas.place(x=0, y=0, relwidth=1, relheight=1)
        canvas.corner_radius = radius
        canvas.visual_bg = fill
        self.rounded_backgrounds.append(canvas)

        def redraw(_event=None) -> None:
            width = max(2, widget.winfo_width())
            height = max(2, widget.winfo_height())
            canvas.configure(bg=parent_bg)
            canvas.delete("all")
            self._create_rounded_rect(
                canvas,
                1,
                1,
                width - 1,
                height - 1,
                radius,
                fill=fill,
                outline=outline,
                width=1,
            )
            canvas.tk.call("lower", canvas._w)

        widget.bind("<Configure>", redraw, add="+")
        redraw()
        return canvas

    def _create_entry_shell(self, parent, *, textvariable, width=None, justify=None):
        colors = UI_COLORS
        parent_bg = self._visual_background(parent, colors["card_bg"])
        shell = self.tk.Frame(parent, bg=parent_bg, bd=0, highlightthickness=0)
        self._install_rounded_background(
            shell,
            fill=colors["field_bg"],
            outline=colors["border"],
            radius=UI_RADII["input"],
            parent_bg=parent_bg,
        )
        shell.columnconfigure(0, weight=1)
        entry_options = {
            "textvariable": textvariable,
            "style": "Rounded.TEntry",
        }
        if width is not None:
            entry_options["width"] = width
        if justify is not None:
            entry_options["justify"] = justify
        entry = self.ttk.Entry(shell, **entry_options)
        entry.grid(row=0, column=0, sticky="ew", padx=2, pady=2)
        return shell, entry

    def _create_combobox_shell(
        self,
        parent,
        *,
        textvariable,
        values,
        width=None,
        state="readonly",
    ):
        colors = UI_COLORS
        parent_bg = self._visual_background(parent, colors["card_bg"])
        shell = self.tk.Frame(parent, bg=parent_bg, bd=0, highlightthickness=0)
        self._install_rounded_background(
            shell,
            fill=colors["field_bg"],
            outline=colors["border"],
            radius=UI_RADII["input"],
            parent_bg=parent_bg,
        )
        shell.columnconfigure(0, weight=1)
        combo_options = {
            "textvariable": textvariable,
            "state": state,
            "values": values,
            "style": "Rounded.TCombobox",
        }
        if width is not None:
            combo_options["width"] = width
        combo = self.ttk.Combobox(shell, **combo_options)
        combo.grid(row=0, column=0, sticky="ew", padx=2, pady=2)
        return shell, combo

    def _create_toggle_button(
        self,
        parent,
        *,
        text: str,
        value: str,
        variable,
        command,
        width: int,
        height: int = 34,
    ):
        colors = UI_COLORS
        parent_bg = self._visual_background(parent, colors["card_bg"])
        canvas = self.tk.Canvas(
            parent,
            width=width,
            height=height,
            bg=parent_bg,
            bd=0,
            highlightthickness=0,
            cursor="hand2",
            takefocus=True,
        )
        canvas.corner_radius = UI_RADII["button"]
        state = {"hover": False, "pressed": False}

        def selected() -> bool:
            return variable.get() == value

        def redraw() -> None:
            canvas.delete("all")
            is_selected = selected()
            if state["pressed"]:
                fill = colors["zoom_button_pressed"]
            elif is_selected:
                fill = colors["accent_soft"]
            elif state["hover"]:
                fill = colors["surface_hover"]
            else:
                fill = colors["surface"]
            outline = colors["accent"] if is_selected or canvas.focus_get() == canvas else colors["border"]
            self._create_rounded_rect(
                canvas,
                1,
                1,
                max(width, canvas.winfo_width()) - 1,
                max(height, canvas.winfo_height()) - 1,
                UI_RADII["button"],
                fill=fill,
                outline=outline,
            )
            canvas.create_text(
                max(width, canvas.winfo_width()) / 2,
                max(height, canvas.winfo_height()) / 2,
                text=text,
                fill=colors["title_text"] if is_selected else colors["text"],
                font=UI_FONTS["small"],
            )

        def activate(_event=None) -> str:
            state["pressed"] = False
            variable.set(value)
            command()
            redraw()
            return "break"

        canvas.bind("<Configure>", lambda _event: redraw())
        canvas.bind("<Enter>", lambda _event: (state.update(hover=True), redraw()))
        canvas.bind("<Leave>", lambda _event: (state.update(hover=False, pressed=False), redraw()))
        canvas.bind("<ButtonPress-1>", lambda _event: (state.update(pressed=True), redraw(), "break")[-1])
        canvas.bind("<ButtonRelease-1>", activate)
        canvas.bind("<Return>", activate)
        canvas.bind("<space>", activate)
        canvas.bind("<FocusIn>", lambda _event: redraw())
        canvas.bind("<FocusOut>", lambda _event: redraw())
        variable.trace_add("write", lambda *_args: redraw())
        redraw()
        return canvas

    def _build_header(self, parent) -> None:
        tk = self.tk
        colors = UI_COLORS
        fonts = UI_FONTS
        header = tk.Frame(
            parent,
            bg=colors["header_bg"],
            highlightthickness=1,
            highlightbackground=colors["border_soft"],
            bd=0,
            padx=16,
            pady=11,
        )
        header.grid(row=0, column=0, sticky="ew")
        header.columnconfigure(0, weight=1)
        self.header = header

        tk.Label(
            header,
            text=APP_NAME,
            bg=colors["header_bg"],
            fg=colors["text"],
            font=fonts["title"],
        ).grid(
            row=0,
            column=0,
            sticky="w",
        )
        tk.Label(
            header,
            text="批量处理素材背景，生成透明 PNG",
            bg=colors["header_bg"],
            fg=colors["muted"],
            font=fonts["small"],
        ).grid(row=1, column=0, sticky="w", pady=(2, 0))

    def _create_section(self, parent, title: str, row: int, sticky: str = "ew"):
        tk = self.tk
        colors = UI_COLORS
        fonts = UI_FONTS
        parent_bg = self._visual_background(parent, colors["panel_bg"])
        section = tk.Frame(
            parent,
            bg=parent_bg,
            highlightthickness=0,
            bd=0,
        )
        self._install_rounded_background(
            section,
            fill=colors["card_bg"],
            outline=colors["border"],
            radius=UI_RADII["panel"],
            parent_bg=parent_bg,
        )
        section.grid(row=row, column=0, sticky=sticky, pady=(0, 10))
        section.columnconfigure(0, weight=1)
        inner_pad = max(6, UI_RADII["panel"] // 2)

        header = tk.Frame(section, bg=colors["card_bg"], padx=12, pady=8)
        header.grid(row=0, column=0, sticky="ew", padx=inner_pad, pady=(1, 0))
        header.columnconfigure(0, weight=1)
        self.section_headers[title] = header

        title_label = tk.Label(
            header,
            text=title,
            bg=colors["card_bg"],
            fg=colors["title_text"],
            font=fonts["section"],
            anchor="w",
        )
        title_label.grid(row=0, column=0, sticky="w")
        self.section_title_labels[title] = title_label

        body = tk.Frame(section, bg=colors["card_bg"], padx=12, pady=0)
        body.grid(row=1, column=0, sticky="nsew", padx=inner_pad, pady=(0, 12))
        body.columnconfigure(0, weight=1)
        return section, body

    def _create_label(self, parent, text: str, *, muted: bool = False):
        colors = UI_COLORS
        fonts = UI_FONTS
        return self.tk.Label(
            parent,
            text=text,
            bg=colors["card_bg"],
            fg=colors["muted"] if muted else colors["text"],
            font=fonts["small"],
            anchor="w",
        )

    def _button_palette(self, variant: str) -> dict[str, str]:
        colors = UI_COLORS
        if variant == "primary":
            return {
                "bg": colors["accent"],
                "fg": colors["accent_text"],
                "hover": colors["accent_hover"],
                "pressed": colors["accent_pressed"],
                "border": colors["accent"],
            }
        return {
            "bg": colors["surface"],
            "fg": colors["text"],
            "hover": colors["surface_hover"],
            "pressed": colors["border_soft"],
            "border": colors["border"],
        }

    def _create_button(
        self,
        parent,
        text: str,
        command,
        *,
        variant: str = "secondary",
        width: int = 104,
        height: int | None = None,
        press_command=None,
        release_command=None,
    ):
        tk = self.tk
        colors = UI_COLORS
        palette = self._button_palette(variant)
        height = height or (40 if variant == "primary" else 38)
        radius = UI_RADII["button"]
        parent_bg = self._visual_background(parent, colors["card_bg"])
        button = tk.Canvas(
            parent,
            width=width,
            height=height,
            bg=parent_bg,
            bd=0,
            highlightthickness=0,
            cursor="hand2",
            takefocus=True,
        )
        button.corner_radius = radius
        button.variant = variant
        button.button_text = text
        state = {"bg": palette["bg"], "border": palette["border"]}

        def rounded_rect(
            x1: int,
            y1: int,
            x2: int,
            y2: int,
            r: int,
            **kwargs,
        ) -> None:
            points = [
                x1 + r,
                y1,
                x2 - r,
                y1,
                x2,
                y1,
                x2,
                y1 + r,
                x2,
                y2 - r,
                x2,
                y2,
                x2 - r,
                y2,
                x1 + r,
                y2,
                x1,
                y2,
                x1,
                y2 - r,
                x1,
                y1 + r,
                x1,
                y1,
            ]
            button.create_polygon(points, smooth=True, splinesteps=12, **kwargs)

        def redraw() -> None:
            width = max(button.winfo_width(), 40)
            button.delete("all")
            border = state["border"]
            if button.focus_get() == button:
                border = colors["accent"]
            rounded_rect(
                1,
                1,
                width - 1,
                height - 1,
                radius,
                fill=state["bg"],
                outline=border,
            )
            button.create_text(
                width / 2,
                height / 2,
                text=text,
                fill=palette["fg"],
                font=UI_FONTS["button"],
            )

        def apply_colors(bg: str) -> None:
            state["bg"] = bg
            redraw()

        def press(_event=None) -> str:
            apply_colors(palette["pressed"])
            if press_command is not None:
                press_command()
            return "break"

        def activate(_event=None) -> str:
            apply_colors(palette["hover"])
            if release_command is not None:
                release_command()
            else:
                command()
            return "break"

        button.bind("<Configure>", lambda _event: redraw())
        button.bind("<Enter>", lambda _event: apply_colors(palette["hover"]))
        button.bind("<Leave>", lambda _event: apply_colors(palette["bg"]))
        button.bind("<ButtonPress-1>", press)
        button.bind("<ButtonRelease-1>", activate)
        button.bind("<FocusIn>", lambda _event: redraw())
        button.bind("<FocusOut>", lambda _event: redraw())
        if press_command is not None:
            button.bind("<KeyPress-space>", press)
            button.bind("<KeyRelease-space>", activate)
            button.bind("<KeyPress-Return>", press)
            button.bind("<KeyRelease-Return>", activate)
        else:
            button.bind("<Return>", activate)
            button.bind("<space>", activate)
        redraw()
        return button

    def _create_disclosure(
        self,
        parent,
        text: str,
        hint: str,
        variable,
        command,
        *,
        width: int = 260,
        height: int = 42,
    ):
        colors = UI_COLORS
        canvas = self.tk.Canvas(
            parent,
            width=width,
            height=height,
            bg=self._visual_background(parent, colors["card_bg"]),
            bd=0,
            highlightthickness=0,
            cursor="hand2",
            takefocus=True,
        )
        canvas.is_disclosure = True
        canvas.corner_radius = UI_RADII["input"]
        state = {"bg": colors["surface"], "border": colors["border_soft"]}

        def redraw() -> None:
            current_width = max(canvas.winfo_width(), width)
            canvas.delete("all")
            border = colors["accent"] if canvas.focus_get() == canvas else state["border"]
            self._create_rounded_rect(
                canvas,
                1,
                1,
                current_width - 1,
                height - 1,
                UI_RADII["input"],
                fill=state["bg"],
                outline=border,
            )
            chevron = "v" if variable.get() else ">"
            canvas.chevron_item = canvas.create_text(
                18,
                height / 2,
                text=chevron,
                fill=colors["accent"],
                font=UI_FONTS["button"],
            )
            canvas.label_item = canvas.create_text(
                38,
                14,
                text=text,
                fill=colors["text"],
                font=UI_FONTS["button"],
                anchor="w",
            )
            canvas.hint_item = canvas.create_text(
                38,
                29,
                text=hint,
                fill=colors["muted_soft"],
                font=UI_FONTS["small"],
                anchor="w",
            )

        def apply_bg(bg: str) -> None:
            state["bg"] = bg
            redraw()

        def activate(_event=None) -> str:
            command()
            apply_bg(colors["surface_hover"])
            return "break"

        canvas.redraw_disclosure = redraw
        canvas.bind("<Configure>", lambda _event: redraw())
        canvas.bind("<Enter>", lambda _event: apply_bg(colors["surface_hover"]))
        canvas.bind("<Leave>", lambda _event: apply_bg(colors["surface"]))
        canvas.bind("<ButtonPress-1>", lambda _event: (apply_bg(colors["border_soft"]), "break")[-1])
        canvas.bind("<ButtonRelease-1>", activate)
        canvas.bind("<Return>", activate)
        canvas.bind("<space>", activate)
        canvas.bind("<FocusIn>", lambda _event: redraw())
        canvas.bind("<FocusOut>", lambda _event: redraw())
        variable.trace_add("write", lambda *_args: redraw())
        redraw()
        return canvas

    def _build_export_section(self, parent, row: int) -> None:
        ttk = self.ttk
        self.export_section, body = self._create_section(parent, "导出设置", row)
        self.export_section_body = body
        body.columnconfigure(0, weight=1)
        body.columnconfigure(1, weight=0)

        path_row = self.tk.Frame(body, bg=UI_COLORS["card_bg"], bd=0, highlightthickness=0)
        self.export_path_row = path_row
        path_row.grid(row=0, column=0, sticky="ew", padx=(0, 14))
        path_row.columnconfigure(0, weight=1)

        self._create_label(path_row, "输出目录", muted=True).grid(
            row=0,
            column=0,
            sticky="w",
            columnspan=3,
        )
        self.output_dir_entry_shell, self.output_dir_entry = self._create_entry_shell(
            path_row,
            textvariable=self.output_dir,
        )
        self.output_dir_entry_shell.grid(
            row=1,
            column=0,
            sticky="ew",
            pady=(4, 0),
        )
        self._create_button(path_row, "选择输出目录", self.pick_output_dir, width=116).grid(
            row=1,
            column=1,
            sticky="ew",
            padx=(8, 0),
            pady=(4, 0),
        )
        self.open_output_dir_button = self._create_button(
            path_row,
            "打开输出文件夹",
            self.open_output_dir,
            width=130,
        )
        self.open_output_dir_button.grid(row=1, column=2, sticky="ew", padx=(8, 0), pady=(4, 0))

        options_row = self.tk.Frame(body, bg=UI_COLORS["card_bg"], bd=0, highlightthickness=0)
        self.export_options_row = options_row
        options_row.grid(row=1, column=0, sticky="ew", padx=(0, 14), pady=(12, 0))
        options_row.columnconfigure(0, weight=0)
        options_row.columnconfigure(1, weight=0)
        options_row.columnconfigure(2, weight=1)

        self._create_label(options_row, "文件后缀", muted=True).grid(
            row=0,
            column=0,
            sticky="w",
        )
        self.suffix_entry_shell, self.suffix_entry = self._create_entry_shell(
            options_row,
            textvariable=self.suffix,
            width=14,
        )
        self.suffix_entry_shell.grid(
            row=1,
            column=0,
            sticky="w",
            pady=(4, 0),
        )
        checks = self.tk.Frame(options_row, bg=UI_COLORS["card_bg"])
        checks.grid(row=1, column=1, sticky="w", padx=(18, 0), pady=(4, 0))
        ttk.Checkbutton(
            checks,
            text="覆盖同名 PNG",
            variable=self.overwrite,
        ).grid(row=0, column=0, sticky="w", padx=(0, 12))
        ttk.Checkbutton(
            checks,
            text="保持预乘 RGB",
            variable=self.premultiplied_output,
            command=self.schedule_preview_update,
        ).grid(row=0, column=1, sticky="w")

        actions = self.tk.Frame(body, bg=UI_COLORS["card_bg"], bd=0, highlightthickness=0)
        self.export_action_panel = actions
        actions.grid(row=0, column=1, rowspan=2, sticky="nsew")
        self.export_current_button = self._create_button(
            actions,
            "保存并导出当前",
            self.process_selected_file,
            variant="primary",
            width=150,
            height=44,
        )
        self.export_current_button.grid(row=0, column=0, sticky="ew")
        self.export_all_button = self._create_button(
            actions,
            "导出全部",
            self.start_batch,
            width=150,
        )
        self.export_all_button.grid(row=1, column=0, sticky="ew", pady=(8, 0))

    def _build_settings_section(self, parent, row: int) -> None:
        ttk = self.ttk
        tk = self.tk
        colors = UI_COLORS
        self.settings_section, viewport = self._create_section(parent, "调整参数", row, sticky="nsew")
        self.settings_section.rowconfigure(1, weight=1)
        self.settings_viewport = viewport
        viewport.rowconfigure(1, weight=1)
        viewport.columnconfigure(0, weight=1)

        self._build_settings_header_actions(self.section_headers["调整参数"])
        self._build_settings_sticky_bar(viewport)

        self.settings_canvas = tk.Canvas(
            viewport,
            height=248,
            bg=colors["card_bg"],
            bd=0,
            highlightthickness=0,
        )
        self.settings_scrollbar = ttk.Scrollbar(
            viewport,
            orient="vertical",
            style="Vertical.TScrollbar",
            command=self.settings_canvas.yview,
        )
        self.settings_canvas.configure(yscrollcommand=self.settings_scrollbar.set)
        self.settings_canvas.grid(row=1, column=0, sticky="nsew")
        self.settings_scrollbar.grid(row=1, column=1, sticky="ns", padx=(6, 0))

        body = tk.Frame(self.settings_canvas, bg=colors["card_bg"])
        self.settings_body = body
        self.settings_canvas_window = self.settings_canvas.create_window(
            0,
            0,
            window=body,
            anchor="nw",
        )
        body.bind("<Configure>", self._update_settings_scroll_region)
        self.settings_canvas.bind(
            "<Configure>",
            lambda event: self.settings_canvas.itemconfigure(
                self.settings_canvas_window,
                width=event.width,
            ),
        )
        body.columnconfigure(0, weight=1)

        self.black_settings_frame = tk.Frame(body, bg=colors["card_bg"])
        self.black_settings_frame.columnconfigure(0, minsize=108, weight=0)
        self.black_settings_frame.columnconfigure(1, weight=1)
        self.black_settings_frame.columnconfigure(2, minsize=70, weight=0)
        self._add_slider(self.black_settings_frame, "黑场", self.black_point, 0, 240, 0)
        self._add_slider(self.black_settings_frame, "白场", self.white_point, 16, 255, 1)
        self._add_slider(
            self.black_settings_frame,
            "Alpha Gamma",
            self.gamma,
            0.25,
            3,
            2,
        )

        self._create_label(self.black_settings_frame, "亮度算法").grid(
            row=3,
            column=0,
            sticky="ew",
            pady=4,
        )
        self.mode_combobox_shell, mode_box = self._create_combobox_shell(
            self.black_settings_frame,
            textvariable=self.mode,
            values=("max", "luma", "average"),
            width=12,
        )
        self.mode_combobox_shell.grid(row=3, column=1, sticky="ew", pady=4)
        mode_box.bind("<<ComboboxSelected>>", lambda _event: self.schedule_preview_update())

        self.solid_settings_frame = tk.Frame(body, bg=colors["card_bg"])
        self.solid_settings_frame.columnconfigure(0, minsize=108, weight=0)
        self.solid_settings_frame.columnconfigure(1, weight=1)
        self.solid_settings_frame.columnconfigure(2, minsize=70, weight=0)

        self._create_label(self.solid_settings_frame, "背景色").grid(
            row=0,
            column=0,
            sticky="ew",
            pady=4,
        )
        self.key_color_entry_shell, key_entry = self._create_entry_shell(
            self.solid_settings_frame,
            textvariable=self.key_color,
            width=12,
        )
        self.key_color_entry_shell.grid(row=0, column=1, sticky="ew", pady=4)
        key_entry.bind("<Return>", lambda _event: self.schedule_preview_update())
        key_entry.bind("<FocusOut>", lambda _event: self.schedule_preview_update())

        preset_row = tk.Frame(self.solid_settings_frame, bg=colors["card_bg"])
        preset_row.grid(row=1, column=0, columnspan=3, sticky="ew", pady=(2, 4))
        for column, (label, value) in enumerate(
            (("绿", "#00ff00"), ("蓝", "#0000ff"), ("白", "#ffffff"), ("黑", "#000000"))
        ):
            self._create_button(
                preset_row,
                label,
                lambda chosen=value: self._set_key_color(chosen),
                width=44,
            ).grid(row=0, column=column, padx=(0, 6))

        self._add_slider(
            self.solid_settings_frame,
            "容差",
            self.color_tolerance,
            0,
            255,
            2,
        )
        self._add_slider(
            self.solid_settings_frame,
            "边缘柔化",
            self.color_softness,
            0,
            255,
            3,
        )
        self.solid_advanced_toggle = self._create_disclosure(
            self.solid_settings_frame,
            "边缘修正",
            "收边 / 裁切 / 色边净化",
            self.show_solid_advanced_edges,
            self.toggle_solid_advanced_edges,
            width=270,
        )
        self.solid_advanced_toggle.grid(
            row=4,
            column=0,
            columnspan=3,
            sticky="ew",
            pady=(8, 4),
        )

        self.solid_advanced_frame = tk.Frame(self.solid_settings_frame, bg=colors["card_bg"])
        self.solid_advanced_frame.columnconfigure(0, minsize=108, weight=0)
        self.solid_advanced_frame.columnconfigure(1, weight=1)
        self.solid_advanced_frame.columnconfigure(2, minsize=70, weight=0)
        self._add_slider(
            self.solid_advanced_frame,
            "收边",
            self.edge_contract,
            0,
            3,
            0,
        )
        self._add_slider(
            self.solid_advanced_frame,
            "低透明裁切",
            self.alpha_cutoff,
            0,
            64,
            1,
        )
        self._add_slider(
            self.solid_advanced_frame,
            "色边净化",
            self.fringe_cleanup,
            0,
            100,
            2,
        )
        self._sync_solid_advanced_edges()
        self._sync_processing_mode_controls()
        self._bind_settings_scroll_events()

    def _build_settings_header_actions(self, header) -> None:
        actions = self.tk.Frame(header, bg=UI_COLORS["card_bg"], bd=0, highlightthickness=0)
        self.settings_header_actions = actions
        actions.grid(row=0, column=2, sticky="e")
        self.save_current_button = self._create_button(
            actions,
            "保存到当前图",
            self.save_current_settings_to_selected_file,
            width=104,
            height=32,
        )
        self.save_current_button.grid(row=0, column=0, padx=(0, 6))
        self.apply_selected_button = self._create_button(
            actions,
            "套用选中",
            self.apply_current_settings_to_selected_files,
            width=82,
            height=32,
        )
        self.apply_selected_button.grid(row=0, column=1, padx=(0, 6))
        self.reset_settings_button = self._create_button(
            actions,
            "重置",
            self.reset_settings,
            width=62,
            height=32,
        )
        self.reset_settings_button.grid(row=0, column=2)

    def _build_settings_sticky_bar(self, parent) -> None:
        tk = self.tk
        colors = UI_COLORS
        bar = tk.Frame(
            parent,
            bg=colors["card_bg"],
            bd=0,
            highlightthickness=0,
            padx=8,
            pady=7,
        )
        self.settings_sticky_bar = bar
        self._install_rounded_background(
            bar,
            fill=colors["surface"],
            outline=colors["border_soft"],
            radius=UI_RADII["input"],
            parent_bg=colors["card_bg"],
        )
        bar.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 10))
        bar.columnconfigure(0, weight=1)
        bar.columnconfigure(1, weight=1)

        mode_bar = tk.Frame(bar, bg=colors["surface"], bd=0, highlightthickness=0)
        self.mode_bar = mode_bar
        mode_bar.grid(row=0, column=0, columnspan=2, sticky="w")
        tk.Label(
            mode_bar,
            text="模式",
            bg=colors["surface"],
            fg=colors["muted"],
            font=UI_FONTS["small"],
        ).grid(row=0, column=0, padx=(0, 6))
        self._add_processing_mode_option(mode_bar, "黑底", PROCESSING_MODE_UNMULT, 1)
        self._add_processing_mode_option(mode_bar, "纯色", PROCESSING_MODE_SOLID, 2)

    def _build_file_list_section(self, parent, row: int) -> None:
        tk = self.tk
        ttk = self.ttk
        colors = UI_COLORS
        self.file_list_section, body = self._create_section(
            parent,
            "文件列表",
            row,
            sticky="nsew",
        )
        self.file_list_section.rowconfigure(1, weight=1)
        self.file_list_section.columnconfigure(0, weight=1)
        body.rowconfigure(0, weight=1)
        body.columnconfigure(0, weight=1)

        actions = tk.Frame(self.file_list_section, bg=colors["card_bg"])
        actions.grid(row=0, column=0, sticky="e", padx=(0, 10), pady=4)
        self.remove_selected_button = self._create_button(
            actions,
            "移除选中",
            self.remove_selected_file,
            width=86,
        )
        self.remove_selected_button.grid(row=0, column=0, padx=(0, 6))
        self.clear_files_button = self._create_button(
            actions,
            "清空列表",
            self.clear_files,
            width=86,
        )
        self.clear_files_button.grid(row=0, column=1)

        list_shell = tk.Frame(body, bg=colors["card_bg"], bd=0, highlightthickness=0)
        self.file_list_shell = list_shell
        self._install_rounded_background(
            list_shell,
            fill=colors["surface"],
            outline=colors["border_soft"],
            radius=UI_RADII["input"],
            parent_bg=colors["card_bg"],
        )
        list_shell.grid(row=0, column=0, sticky="nsew")
        list_shell.rowconfigure(0, weight=1)
        list_shell.columnconfigure(0, weight=1)

        self.file_list = tk.Listbox(
            list_shell,
            width=34,
            height=7,
            selectmode="extended",
            exportselection=False,
            bg=colors["surface"],
            fg=colors["text"],
            selectbackground=colors["selection"],
            selectforeground=colors["text"],
            activestyle="none",
            highlightthickness=0,
            highlightcolor=colors["accent"],
            highlightbackground=colors["border_soft"],
            relief="flat",
            borderwidth=0,
        )
        list_scrollbar = ttk.Scrollbar(
            list_shell,
            orient="vertical",
            style="Vertical.TScrollbar",
        )
        self.file_list.configure(yscrollcommand=list_scrollbar.set)
        list_scrollbar.configure(command=self.file_list.yview)
        self.file_list.grid(row=0, column=0, sticky="nsew", padx=(2, 0), pady=2)
        list_scrollbar.grid(row=0, column=1, sticky="ns", padx=(6, 2), pady=2)
        self.file_list.bind(
            "<<ListboxSelect>>",
            lambda _event: self.load_selected_preview(),
        )
        self.file_list.bind("<Button-3>", self._show_file_list_context_menu)
        self.file_list.bind("<Control-Button-1>", self._show_file_list_context_menu)
        self._build_file_list_context_menu()

    def _build_preview_area(self, parent, row: int) -> None:
        tk = self.tk
        colors = UI_COLORS
        fonts = UI_FONTS
        main = tk.Frame(
            parent,
            bg=colors["panel_bg"],
            highlightthickness=0,
            bd=0,
            padx=14,
            pady=14,
        )
        self._install_rounded_background(
            main,
            fill=colors["card_bg"],
            outline=colors["border"],
            radius=UI_RADII["panel"],
            parent_bg=colors["panel_bg"],
        )
        main.grid(row=row, column=0, sticky="nsew", pady=(0, 10))
        main.columnconfigure(0, weight=1)
        main.rowconfigure(1, weight=1)
        self.preview_frame = main

        header = tk.Frame(main, bg=colors["card_bg"])
        header.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        header.columnconfigure(1, weight=1)
        tk.Label(
            header,
            text="预览",
            bg=colors["card_bg"],
            fg=colors["title_text"],
            font=fonts["section"],
            anchor="w",
        ).grid(row=0, column=0, sticky="w")

        controls = tk.Frame(header, bg=colors["card_bg"])
        controls.grid(row=0, column=1, sticky="e")
        tk.Label(
            controls,
            text="预览背景:",
            bg=colors["card_bg"],
            fg=colors["muted"],
            font=fonts["small"],
        ).grid(row=0, column=0, padx=(0, 6))
        self._add_preview_bg_option(controls, "灰格", "checker", 1)
        self._add_preview_bg_option(controls, "黑色", "black", 2)
        self._add_preview_bg_option(controls, "白色", "white", 3)

        self.preview_stage = tk.Frame(
            main,
            bg=colors["card_bg"],
            bd=0,
            highlightthickness=0,
            padx=12,
            pady=12,
        )
        self._install_rounded_background(
            self.preview_stage,
            fill=colors["preview_stage_bg"],
            outline=colors["border_soft"],
            radius=UI_RADII["panel"],
            parent_bg=colors["card_bg"],
        )
        self.preview_stage.grid(row=1, column=0, sticky="nsew")
        self.preview_stage.rowconfigure(0, weight=1)
        self.preview_stage.columnconfigure(0, weight=1)

        self.preview_surface = tk.Frame(
            self.preview_stage,
            bg=colors["preview_stage_bg"],
            bd=0,
            highlightthickness=0,
        )
        self.preview_surface.grid(row=0, column=0, sticky="nsew")
        self.preview_surface.rowconfigure(0, weight=1)
        self.preview_surface.columnconfigure(0, weight=1)

        self.preview_canvas = tk.Canvas(
            self.preview_surface,
            bg=colors["preview_stage_bg"],
            highlightthickness=0,
            relief="flat",
            bd=0,
            cursor="fleur",
        )
        self.preview_label = self.preview_canvas
        self.preview_canvas.grid(row=0, column=0, sticky="nsew")
        self.preview_backdrop_item = self._create_rounded_rect(
            self.preview_canvas,
            1,
            1,
            2,
            2,
            UI_RADII["panel"] + 2,
            fill=colors["preview_bg"],
            outline=colors["border_soft"],
        )
        self.preview_text_item = self.preview_canvas.create_text(
            0,
            0,
            text=PREVIEW_EMPTY_TEXT,
            anchor="center",
            font=fonts["base"],
            fill=colors["muted"],
        )
        self.preview_canvas.bind(
            "<Configure>",
            self._on_preview_canvas_configure,
        )
        self.preview_canvas.bind("<MouseWheel>", self._on_preview_mousewheel)
        self.preview_canvas.bind("<Button-4>", self._on_preview_mousewheel)
        self.preview_canvas.bind("<Button-5>", self._on_preview_mousewheel)
        self.preview_canvas.bind("<ButtonPress-1>", self._begin_preview_pan)
        self.preview_canvas.bind("<B1-Motion>", self._drag_preview_pan)
        self.preview_canvas.bind("<ButtonRelease-1>", self._end_preview_pan)
        self.preview_canvas.bind("<Double-Button-1>", lambda _event: self.fit_preview_to_canvas())
        self.preview_canvas.bind("<Button-3>", self._show_preview_context_menu)
        self.preview_canvas.bind("<Control-Button-1>", self._show_preview_context_menu)
        self._build_preview_context_menu()

        nav = tk.Frame(main, bg=colors["card_bg"])
        nav.grid(row=2, column=0, sticky="ew", pady=(10, 0))
        nav.columnconfigure(2, weight=1)
        self.preview_nav = nav
        self._create_button(nav, "上一张", self.select_previous_file, width=82).grid(
            row=0,
            column=0,
            padx=(0, 8),
        )
        self._create_button(nav, "下一张", self.select_next_file, width=82).grid(
            row=0,
            column=1,
            padx=(0, 12),
        )
        tk.Label(
            nav,
            textvariable=self.preview_position,
            bg=colors["card_bg"],
            fg=colors["muted"],
            font=fonts["small"],
            anchor="center",
        ).grid(row=0, column=2)
        self._build_preview_zoom_controls(nav)
        self.compare_button = self._create_button(
            nav,
            "对比",
            self.restore_processed_preview,
            width=90,
            press_command=self.show_original_preview,
            release_command=self.restore_processed_preview,
        )
        self.compare_button.grid(row=0, column=4, sticky="e", padx=(8, 0))

    def _add_preview_bg_option(self, parent, text: str, value: str, column: int) -> None:
        button = self._create_toggle_button(
            parent,
            text=text,
            value=value,
            variable=self.preview_bg,
            command=self.schedule_preview_update,
            width=52,
            height=32,
        )
        button.grid(row=0, column=column, padx=(0, 6))

    def _build_preview_zoom_controls(self, parent) -> None:
        colors = UI_COLORS
        self.preview_zoom_panel = self.tk.Frame(
            parent,
            bg=colors["card_bg"],
            highlightthickness=0,
            bd=0,
            padx=0,
            pady=0,
        )
        self.preview_zoom_panel.grid(row=0, column=3, sticky="e")
        self.zoom_out_button = self._create_zoom_button(
            self.preview_zoom_panel,
            "-",
            lambda: self.zoom_preview(1 / 1.2),
            width=42,
        )
        self.zoom_out_button.grid(row=0, column=0, padx=(0, 6))
        self.zoom_in_button = self._create_zoom_button(
            self.preview_zoom_panel,
            "+",
            lambda: self.zoom_preview(1.2),
            width=42,
        )
        self.zoom_in_button.grid(row=0, column=1, padx=(0, 8))
        self.zoom_fit_button = self._create_zoom_button(
            self.preview_zoom_panel,
            "适配",
            self.fit_preview_to_canvas,
            width=60,
        )
        self.zoom_fit_button.grid(row=0, column=2, padx=(0, 8))
        self.zoom_actual_button = self._create_zoom_button(
            self.preview_zoom_panel,
            self.preview_zoom_text,
            self.set_preview_actual_size,
            width=68,
        )
        self.zoom_actual_button.grid(row=0, column=3)

    def _create_zoom_button(self, parent, text, command, *, width: int):
        colors = UI_COLORS
        canvas = self.tk.Canvas(
            parent,
            width=width,
            height=38,
            bg=self._visual_background(parent, colors["card_bg"]),
            bd=0,
            highlightthickness=0,
            cursor="hand2",
            takefocus=True,
        )
        canvas.corner_radius = UI_RADII["control"]
        state = {"bg": colors["zoom_button_bg"], "border": colors["zoom_button_border"]}

        def label() -> str:
            return text.get() if hasattr(text, "get") else str(text)

        def rounded_rect(fill: str, outline: str) -> None:
            button_width = max(width, canvas.winfo_width())
            button_height = max(38, canvas.winfo_height())
            self._create_rounded_rect(
                canvas,
                1,
                1,
                button_width - 1,
                button_height - 1,
                UI_RADII["control"],
                fill=fill,
                outline=outline,
            )

        def redraw() -> None:
            canvas.delete("all")
            border = colors["accent"] if canvas.focus_get() == canvas else state["border"]
            rounded_rect(state["bg"], border)
            current_label = label()
            text_fill = colors["accent"] if current_label in {"-", "+"} else colors["text"]
            canvas.text_item = canvas.create_text(
                max(width, canvas.winfo_width()) / 2,
                max(38, canvas.winfo_height()) / 2,
                text=current_label,
                fill=text_fill,
                font=UI_FONTS["button"],
            )

        def activate(_event=None) -> str:
            command()
            state["bg"] = colors["zoom_button_bg"]
            redraw()
            return "break"

        canvas.bind("<Configure>", lambda _event: redraw())
        canvas.bind("<Enter>", lambda _event: (state.update(bg=colors["zoom_button_hover"]), redraw()))
        canvas.bind("<Leave>", lambda _event: (state.update(bg=colors["zoom_button_bg"]), redraw()))
        canvas.bind("<ButtonPress-1>", lambda _event: (state.update(bg=colors["zoom_button_pressed"]), redraw(), "break")[-1])
        canvas.bind("<ButtonRelease-1>", activate)
        canvas.bind("<Return>", activate)
        canvas.bind("<space>", activate)
        canvas.bind("<FocusIn>", lambda _event: redraw())
        canvas.bind("<FocusOut>", lambda _event: redraw())
        if hasattr(text, "trace_add"):
            text.trace_add("write", lambda *_args: redraw())
        redraw()
        return canvas

    def _add_processing_mode_option(
        self,
        parent,
        text: str,
        value: str,
        column: int,
    ) -> None:
        button = self._create_toggle_button(
            parent,
            text=text,
            value=value,
            variable=self.processing_mode,
            command=self._set_processing_mode,
            width=82,
            height=34,
        )
        button.grid(row=0, column=column, sticky="w", padx=(0, 6))

    def _set_processing_mode(self) -> None:
        self._commit_active_setting_entry()
        self._sync_processing_mode_controls()
        self.schedule_preview_update()

    def toggle_solid_advanced_edges(self) -> None:
        self.show_solid_advanced_edges.set(not self.show_solid_advanced_edges.get())
        self._sync_solid_advanced_edges()

    def _sync_solid_advanced_edges(self) -> None:
        if self.show_solid_advanced_edges.get():
            self.solid_advanced_frame.grid(
                row=5,
                column=0,
                columnspan=3,
                sticky="ew",
                pady=(0, 4),
            )
        else:
            self.solid_advanced_frame.grid_remove()
        if hasattr(self, "solid_advanced_toggle"):
            self.solid_advanced_toggle.redraw_disclosure()
        self._update_settings_scroll_region()

    def _update_settings_scroll_region(self, _event=None) -> None:
        if hasattr(self, "settings_canvas"):
            self.settings_canvas.configure(
                scrollregion=self.settings_canvas.bbox("all") or (0, 0, 0, 0),
            )

    def _bind_settings_scroll_events(self) -> None:
        def bind_recursive(widget) -> None:
            widget.bind("<MouseWheel>", self._on_settings_mousewheel, add="+")
            widget.bind("<Button-4>", self._on_settings_mousewheel, add="+")
            widget.bind("<Button-5>", self._on_settings_mousewheel, add="+")
            for child in widget.winfo_children():
                bind_recursive(child)

        self.settings_canvas.bind("<MouseWheel>", self._on_settings_mousewheel, add="+")
        self.settings_canvas.bind("<Button-4>", self._on_settings_mousewheel, add="+")
        self.settings_canvas.bind("<Button-5>", self._on_settings_mousewheel, add="+")
        bind_recursive(self.settings_body)

    def _on_settings_mousewheel(self, event) -> str | None:
        if not hasattr(self, "settings_canvas"):
            return None
        scroll_region = self.settings_canvas.bbox("all")
        if not scroll_region:
            return None
        content_height = scroll_region[3] - scroll_region[1]
        if content_height <= self.settings_canvas.winfo_height():
            return None
        if getattr(event, "num", None) == 4 or getattr(event, "delta", 0) > 0:
            direction = -1
        else:
            direction = 1
        self.settings_canvas.yview_scroll(direction, "units")
        return "break"

    def _sync_processing_mode_controls(self) -> None:
        if self.processing_mode.get() == PROCESSING_MODE_SOLID:
            self.black_settings_frame.grid_remove()
            self.solid_settings_frame.grid(row=1, column=0, sticky="ew")
            self._sync_solid_advanced_edges()
            self.settings_canvas.yview_moveto(0)
            self._update_settings_scroll_region()
            return
        self.solid_settings_frame.grid_remove()
        self.black_settings_frame.grid(row=1, column=0, sticky="ew")
        self.settings_canvas.yview_moveto(0)
        self._update_settings_scroll_region()

    def _set_key_color(self, color: str) -> None:
        self.key_color.set(color)
        self.schedule_preview_update()

    def _active_setting_value_entry(self):
        focused = self.root.focus_get()
        if focused in self.slider_entry_committers:
            self.active_setting_entry = focused
            return focused
        if self.active_setting_entry in self.slider_entry_committers:
            return self.active_setting_entry
        return None

    def _commit_active_setting_entry(self) -> None:
        entry = self._active_setting_value_entry()
        committer = self.slider_entry_committers.get(entry)
        if committer is not None:
            committer()

    def _is_setting_entry_click_target(self, widget) -> bool:
        if widget in self.slider_entry_committers:
            return True
        for shell in self.slider_entry_shells_by_label.values():
            if widget is shell:
                return True
        return False

    def _commit_setting_entry_on_click(self, event) -> None:
        entry = self._active_setting_value_entry()
        if entry is not None and not self._is_setting_entry_click_target(event.widget):
            self._commit_active_setting_entry()

    def _build_file_list_context_menu(self) -> None:
        self.file_list_context_menu = self.tk.Menu(self.root, tearoff=False)
        self.file_list_context_menu.add_command(
            label="保存并导出此图",
            command=self.process_selected_file,
        )
        self.file_list_context_menu.add_command(
            label="移除此图",
            command=self.remove_selected_file,
        )
        self.file_list_context_menu.add_separator()
        self.file_list_context_menu.add_command(
            label="打开原图所在文件夹",
            command=self.open_selected_file_folder,
        )

    def _build_preview_context_menu(self) -> None:
        self.preview_context_menu = self.tk.Menu(self.root, tearoff=False)
        self.preview_context_menu.add_command(
            label="保存并导出当前图",
            command=self.process_selected_file,
        )
        self.preview_context_menu.add_command(
            label="打开原图所在文件夹",
            command=self.open_selected_file_folder,
        )
        self.preview_context_menu.add_command(
            label="打开输出文件夹",
            command=self.open_output_dir,
        )
        self.preview_context_menu.add_separator()
        self.preview_context_menu.add_command(
            label="移除当前图",
            command=self.remove_selected_file,
        )

    def _show_file_list_context_menu(self, event) -> str:
        if self.file_list.size() > 0:
            index = self.file_list.nearest(event.y)
            if 0 <= index < self.file_list.size():
                self.file_list.selection_clear(0, self.tk.END)
                self.file_list.selection_set(index)
                self.file_list.activate(index)
                self._update_preview_position()
        self.file_list_context_menu.tk_popup(event.x_root, event.y_root)
        self.file_list_context_menu.grab_release()
        return "break"

    def _show_preview_context_menu(self, event) -> str:
        self.preview_context_menu.tk_popup(event.x_root, event.y_root)
        self.preview_context_menu.grab_release()
        return "break"

    def _on_preview_canvas_configure(self, _event=None) -> None:
        self._redraw_preview_backdrop()
        self._center_preview_message()
        if self.preview_display_image is None:
            return
        if self.preview_fit_mode:
            self.fit_preview_to_canvas()
        else:
            self._draw_preview_canvas()

    def _set_preview_message(self, text: str) -> None:
        self.preview_message_text = text
        if self.preview_image_item is not None:
            self.preview_canvas.delete(self.preview_image_item)
            self.preview_image_item = None
        self.preview_display_image = None
        self.preview_photo = None
        if self.preview_text_item is None:
            self.preview_text_item = self.preview_canvas.create_text(
                0,
                0,
                text=text,
                anchor="center",
                font=UI_FONTS["base"],
                fill=UI_COLORS["muted"],
            )
        else:
            self.preview_canvas.itemconfigure(
                self.preview_text_item,
                text=text,
                state="normal",
            )
        self._redraw_preview_backdrop()
        self._center_preview_message()

    def _center_preview_message(self) -> None:
        if self.preview_text_item is None:
            return
        width = max(1, self.preview_canvas.winfo_width())
        height = max(1, self.preview_canvas.winfo_height())
        self.preview_canvas.coords(self.preview_text_item, width / 2, height / 2)

    def _redraw_preview_backdrop(self) -> None:
        if self.preview_backdrop_item is None:
            return
        width = max(2, self.preview_canvas.winfo_width())
        height = max(2, self.preview_canvas.winfo_height())
        inset = 1
        self.preview_canvas.coords(
            self.preview_backdrop_item,
            *self._rounded_rect_points(
                inset,
                inset,
                width - inset,
                height - inset,
                UI_RADII["panel"] + 2,
            ),
        )
        self.preview_canvas.tag_lower(self.preview_backdrop_item)
        if self.preview_display_image is None:
            self._draw_preview_empty_material(width, height)
        else:
            self._clear_preview_empty_material()

    def _clear_preview_empty_material(self) -> None:
        if not self.preview_empty_checker_items:
            return
        for item in self.preview_empty_checker_items:
            self.preview_canvas.delete(item)
        self.preview_empty_checker_items = []

    def _draw_preview_empty_material(self, width: int, height: int) -> None:
        self._clear_preview_empty_material()
        inset = 16
        if width <= inset * 2 or height <= inset * 2:
            return
        cell = 34
        colors = (UI_COLORS["surface"], UI_COLORS["preview_stage_bg"])
        for y in range(inset, height - inset, cell):
            for x in range(inset, width - inset, cell):
                fill = colors[((x - inset) // cell + (y - inset) // cell) % 2]
                item = self.preview_canvas.create_rectangle(
                    x,
                    y,
                    min(x + cell, width - inset),
                    min(y + cell, height - inset),
                    fill=fill,
                    outline=fill,
                )
                self.preview_empty_checker_items.append(item)
                self.preview_canvas.tag_raise(item, self.preview_backdrop_item)
        if self.preview_text_item is not None:
            self.preview_canvas.tag_raise(self.preview_text_item)

    def _fit_zoom_for_preview(self) -> float:
        if self.preview_display_image is None:
            return 1.0
        canvas_width = max(1, self.preview_canvas.winfo_width())
        canvas_height = max(1, self.preview_canvas.winfo_height())
        image_width, image_height = self.preview_display_image.size
        available_width = max(1, canvas_width - 24)
        available_height = max(1, canvas_height - 24)
        return min(available_width / image_width, available_height / image_height, 1.0)

    def fit_preview_to_canvas(self) -> None:
        if self.preview_display_image is None:
            return
        self.preview_fit_mode = True
        self.preview_pan = (0, 0)
        self.preview_zoom.set(round(max(0.05, self._fit_zoom_for_preview()), 4))
        self._draw_preview_canvas()

    def set_preview_actual_size(self) -> None:
        if self.preview_display_image is None:
            return
        self.preview_fit_mode = False
        self.preview_pan = (0, 0)
        self.preview_zoom.set(1.0)
        self._draw_preview_canvas()

    def zoom_preview(self, factor: float, center: tuple[int, int] | None = None) -> None:
        if self.preview_display_image is None:
            return
        old_zoom = max(0.05, float(self.preview_zoom.get()))
        new_zoom = round(_clamp(old_zoom * factor, 0.05, 8.0), 4)
        if new_zoom == old_zoom:
            return

        canvas_width = max(1, self.preview_canvas.winfo_width())
        canvas_height = max(1, self.preview_canvas.winfo_height())
        center_x, center_y = center if center is not None else (canvas_width // 2, canvas_height // 2)
        canvas_center_x = canvas_width / 2
        canvas_center_y = canvas_height / 2
        pan_x, pan_y = self.preview_pan
        ratio = new_zoom / old_zoom
        self.preview_pan = (
            round(center_x - canvas_center_x - (center_x - canvas_center_x - pan_x) * ratio),
            round(center_y - canvas_center_y - (center_y - canvas_center_y - pan_y) * ratio),
        )
        self.preview_fit_mode = False
        self.preview_zoom.set(new_zoom)
        self._draw_preview_canvas()

    def _on_preview_mousewheel(self, event) -> str:
        if getattr(event, "num", None) == 5:
            factor = 1 / 1.15
        elif getattr(event, "num", None) == 4:
            factor = 1.15
        else:
            factor = 1.15 if getattr(event, "delta", 0) > 0 else 1 / 1.15
        self.zoom_preview(factor, center=(event.x, event.y))
        return "break"

    def _begin_preview_pan(self, event) -> str:
        self._commit_active_setting_entry()
        self.preview_canvas.focus_set()
        self.preview_pan_start = (event.x, event.y)
        self.preview_pan_origin = self.preview_pan
        self.preview_canvas.configure(cursor="fleur")
        return "break"

    def _drag_preview_pan(self, event) -> str:
        if self.preview_display_image is None:
            return "break"
        start_x, start_y = self.preview_pan_start
        origin_x, origin_y = self.preview_pan_origin
        self.preview_pan = (origin_x + event.x - start_x, origin_y + event.y - start_y)
        self.preview_fit_mode = False
        self._place_preview_image()
        return "break"

    def _end_preview_pan(self, _event=None) -> str:
        self.preview_canvas.configure(cursor="fleur")
        return "break"

    def _update_preview_zoom_text(self) -> None:
        percent = max(1, int(round(float(self.preview_zoom.get()) * 100)))
        text = f"{percent}%"
        if self.preview_zoom_text.get() != text:
            self.preview_zoom_text.set(text)

    def _place_preview_image(self) -> None:
        if self.preview_image_item is None:
            return
        canvas_width = max(1, self.preview_canvas.winfo_width())
        canvas_height = max(1, self.preview_canvas.winfo_height())
        pan_x, pan_y = self.preview_pan
        self.preview_canvas.coords(
            self.preview_image_item,
            canvas_width / 2 + pan_x,
            canvas_height / 2 + pan_y,
        )

    def _draw_preview_canvas(self) -> None:
        if self.preview_display_image is None:
            self._center_preview_message()
            return
        self._clear_preview_empty_material()
        self._update_preview_zoom_text()
        if self.preview_text_item is not None:
            self.preview_canvas.itemconfigure(self.preview_text_item, state="hidden")

        zoom = max(0.05, float(self.preview_zoom.get()))
        width = max(1, int(round(self.preview_display_image.width * zoom)))
        height = max(1, int(round(self.preview_display_image.height * zoom)))
        if (width, height) == self.preview_display_image.size:
            preview = self.preview_display_image
        else:
            preview = self.preview_display_image.resize(
                (width, height),
                Image.Resampling.LANCZOS,
            )
        self.preview_photo = ImageTk.PhotoImage(preview)
        if self.preview_image_item is None:
            self.preview_image_item = self.preview_canvas.create_image(
                0,
                0,
                image=self.preview_photo,
                anchor="center",
            )
        else:
            self.preview_canvas.itemconfigure(
                self.preview_image_item,
                image=self.preview_photo,
                state="normal",
            )
        self._place_preview_image()

    def _build_toast(self, parent) -> None:
        tk = self.tk
        colors = UI_COLORS
        shell = tk.Frame(
            parent,
            bg=colors["app_bg"],
            bd=0,
            highlightthickness=0,
            padx=10,
            pady=8,
        )
        self.toast_panel = shell
        self._install_rounded_background(
            shell,
            fill=colors["status_bg"],
            outline=colors["border"],
            radius=UI_RADII["input"],
            parent_bg=colors["app_bg"],
        )
        shell.columnconfigure(0, weight=1)
        self.toast_message_label = tk.Label(
            shell,
            text="",
            anchor="w",
            bg=colors["status_bg"],
            fg=colors["text"],
            font=UI_FONTS["small"],
            highlightthickness=0,
            bd=0,
        )
        self.toast_message_label.grid(row=0, column=0, sticky="ew", padx=(2, 10))
        self.toast_close_button = self._create_button(
            shell,
            "x",
            self.hide_toast,
            width=34,
        )
        self.toast_close_button.grid(row=0, column=1)
        shell.place_forget()

    def _on_status_changed(self, *_args) -> None:
        self.show_toast(self.status.get())

    def _get_toast_width(self) -> int:
        root_width = self.root.winfo_width()
        if root_width <= 1:
            root_width = self.root.winfo_reqwidth()
        return max(1, min(520, root_width - 28))

    def _compact_toast_message(self, message: str) -> str:
        if len(message) <= 180:
            return message
        return f"{message[:124].rstrip()}...{message[-48:].lstrip()}"

    def _configure_toast_layout(self) -> int:
        width = self._get_toast_width()
        self.toast_message_label.configure(wraplength=max(120, width - 78), justify="left")
        return width

    def show_toast(self, message: str, duration: int = 3600) -> None:
        if not message:
            return
        if self.toast_after_job is not None:
            self.root.after_cancel(self.toast_after_job)
            self.toast_after_job = None
        toast_width = self._configure_toast_layout()
        self.toast_message_label.configure(text=self._compact_toast_message(message))
        self.toast_panel.place(relx=0, rely=1, x=14, y=-14, anchor="sw", width=toast_width)
        self.toast_panel.lift()
        self.toast_visible = True
        if duration > 0:
            self.toast_after_job = self.root.after(duration, self.hide_toast)

    def hide_toast(self) -> None:
        if self.toast_after_job is not None:
            self.root.after_cancel(self.toast_after_job)
            self.toast_after_job = None
        if hasattr(self, "toast_panel"):
            self.toast_panel.place_forget()
        self.toast_visible = False

    def _add_slider(
        self,
        parent,
        label: str,
        variable,
        low: float,
        high: float,
        row: int,
    ) -> None:
        ttk = self.ttk
        tk = self.tk
        colors = UI_COLORS
        is_integer = variable.__class__.__name__ == "IntVar"

        self._create_label(parent, label).grid(row=row, column=0, sticky="ew", pady=4)
        slider = tk.Canvas(
            parent,
            height=28,
            bg=colors["card_bg"],
            bd=0,
            highlightthickness=0,
            cursor="sb_h_double_arrow",
            takefocus=True,
        )
        self.slider_canvases.append(slider)
        slider.grid(row=row, column=1, sticky="ew", pady=4)

        value_text = tk.StringVar()
        value_entry_shell, value_entry = self._create_entry_shell(
            parent,
            textvariable=value_text,
            width=7,
            justify="right",
        )
        value_entry_shell.grid(row=row, column=2, sticky="e", padx=(8, 0), pady=4)

        def formatted_value() -> str:
            value = variable.get()
            if is_integer:
                return str(int(round(value)))
            return f"{float(value):.2f}"

        def refresh_entry(*_args) -> None:
            if value_entry.focus_get() == value_entry:
                return
            value_text.set(formatted_value())
            draw_slider()

        def remember_entry(_event=None) -> None:
            self.active_setting_entry = value_entry

        def commit_entry(_event=None) -> str:
            remember_entry()
            raw_value = value_text.get().strip()
            try:
                parsed = float(raw_value)
            except ValueError:
                self.status.set(f"{label} 请输入数字。")
                value_text.set(formatted_value())
                return "break"

            clamped = _clamp(parsed, low, high)
            if is_integer:
                variable.set(int(round(clamped)))
            else:
                variable.set(round(clamped, 3))
            value_text.set(formatted_value())
            self.update_preview(reset_view=False)
            return "break"

        variable.trace_add("write", refresh_entry)
        self.slider_value_entries.append(value_entry)
        self.slider_entries_by_label[label] = value_entry
        self.slider_entry_shells_by_label[label] = value_entry_shell
        self.slider_entry_committers[value_entry] = commit_entry
        value_entry.bind("<FocusIn>", remember_entry)
        value_entry.bind("<ButtonPress-1>", remember_entry)
        value_entry.bind("<Return>", commit_entry)
        value_entry.bind("<FocusOut>", commit_entry)

        def value_ratio() -> float:
            return _clamp((float(variable.get()) - low) / (high - low), 0, 1)

        def rounded_rect(
            x1: float,
            y1: float,
            x2: float,
            y2: float,
            radius: float,
            **kwargs,
        ) -> None:
            points = [
                x1 + radius,
                y1,
                x2 - radius,
                y1,
                x2,
                y1,
                x2,
                y1 + radius,
                x2,
                y2 - radius,
                x2,
                y2,
                x2 - radius,
                y2,
                x1 + radius,
                y2,
                x1,
                y2,
                x1,
                y2 - radius,
                x1,
                y1 + radius,
                x1,
                y1,
            ]
            slider.create_polygon(points, smooth=True, splinesteps=12, **kwargs)

        def draw_slider() -> None:
            width = max(slider.winfo_width(), 120)
            height = 28
            pad_x = 10
            track_y = height / 2
            track_h = 6
            left = pad_x
            right = width - pad_x
            handle_x = left + (right - left) * value_ratio()

            slider.delete("all")
            rounded_rect(
                left,
                track_y - track_h / 2,
                right,
                track_y + track_h / 2,
                track_h / 2,
                fill=colors["slider_track"],
                outline="",
            )
            rounded_rect(
                left,
                track_y - track_h / 2,
                max(left + track_h, handle_x),
                track_y + track_h / 2,
                track_h / 2,
                fill=colors["slider_fill"],
                outline="",
            )
            slider.create_oval(
                handle_x - 8,
                track_y - 8,
                handle_x + 8,
                track_y + 8,
                fill=colors["slider_handle"],
                outline=colors["slider_fill"],
                width=2,
            )

        def set_from_ratio(ratio: float) -> None:
            ratio = _clamp(ratio, 0, 1)
            raw = low + (high - low) * ratio
            if is_integer:
                variable.set(int(round(raw)))
            else:
                variable.set(round(raw, 2))
            self.schedule_preview_update()

        def set_from_x(x: int) -> None:
            width = max(slider.winfo_width(), 120)
            pad_x = 10
            set_from_ratio((x - pad_x) / (width - pad_x * 2))

        def nudge(delta: float) -> str:
            set_from_ratio(value_ratio() + delta)
            return "break"

        def begin_slide(event) -> str:
            slider.focus_set()
            set_from_x(event.x)
            return "break"

        def drag_slide(event) -> str:
            set_from_x(event.x)
            return "break"

        slider.bind("<Configure>", lambda _event: draw_slider())
        slider.bind("<Button-1>", begin_slide)
        slider.bind("<B1-Motion>", drag_slide)
        slider.bind("<Left>", lambda _event: nudge(-0.02))
        slider.bind("<Right>", lambda _event: nudge(0.02))
        refresh_entry()

    def reset_settings(self) -> None:
        self.black_point.set(0)
        self.white_point.set(255)
        self.gamma.set(1.0)
        self.mode.set("max")
        self.key_color.set("#00ff00")
        self.color_tolerance.set(24)
        self.color_softness.set(32)
        self.edge_contract.set(1)
        self.alpha_cutoff.set(12)
        self.fringe_cleanup.set(100)
        self.preview_bg.set("checker")
        self.premultiplied_output.set(False)
        self.schedule_preview_update()
        self.status.set("参数已重置。")

    def show_help(self) -> None:
        self.messagebox.showinfo(
            "使用说明",
            "添加图片或文件夹后，在左侧选择素材预览。\n"
            "调整黑场、白场和 Gamma 后，点击右下方开始批量处理。",
        )

    def show_about(self) -> None:
        if self.about_window is not None and self.about_window.winfo_exists():
            self.about_window.lift()
            return

        tk = self.tk
        colors = UI_COLORS
        window = tk.Toplevel(self.root)
        window.title("关于")
        window.configure(bg=colors["card_bg"])
        window.resizable(False, False)
        window.transient(self.root)
        window.grab_set()
        self.about_window = window

        body = tk.Frame(window, bg=colors["card_bg"], padx=18, pady=16)
        body.grid(row=0, column=0, sticky="nsew")
        body.columnconfigure(0, weight=1)

        self.about_title_label = tk.Label(
            body,
            text=APP_NAME,
            bg=colors["card_bg"],
            fg=colors["title_text"],
            font=UI_FONTS["section"],
        )
        self.about_title_label.grid(row=0, column=0, sticky="w")
        self.about_version_label = tk.Label(
            body,
            text=f"版本 {APP_VERSION}",
            bg=colors["card_bg"],
            fg=colors["muted"],
            font=UI_FONTS["small"],
        )
        self.about_version_label.grid(row=1, column=0, sticky="w", pady=(4, 0))
        tk.Label(
            body,
            text="本地透明 PNG 批处理工具",
            bg=colors["card_bg"],
            fg=colors["muted"],
            font=UI_FONTS["small"],
        ).grid(row=2, column=0, sticky="w", pady=(4, 12))

        actions = tk.Frame(body, bg=colors["card_bg"])
        actions.grid(row=3, column=0, sticky="e")
        self.about_update_button = self._create_button(
            actions,
            "检查更新",
            self.check_for_updates,
            width=104,
        )
        self.about_update_button.grid(row=0, column=0, padx=(0, 8))
        self._create_button(actions, "关闭", window.destroy, width=76).grid(
            row=0,
            column=1,
        )

        def on_close() -> None:
            self.about_window = None
            window.destroy()

        window.protocol("WM_DELETE_WINDOW", on_close)
        self.root.update_idletasks()
        x = self.root.winfo_rootx() + max(0, (self.root.winfo_width() - 360) // 2)
        y = self.root.winfo_rooty() + max(0, (self.root.winfo_height() - 180) // 2)
        window.geometry(f"+{x}+{y}")

    def check_for_updates(self) -> None:
        self.status.set("正在检查更新...")

        def worker() -> None:
            try:
                title, message = check_update_status()
            except Exception as exc:
                title = "检查更新失败"
                message = f"当前版本：{APP_VERSION}\n更新检查异常：{exc}"
            self.worker_queue.put(("update_result", (title, message)))

        threading.Thread(target=worker, daemon=True).start()

    def _show_update_result(self, title: str, message: str) -> None:
        self.status.set(title)
        self.messagebox.showinfo(title, message)

    def _update_preview_position(self) -> None:
        if not self.files:
            self.preview_position.set("0 / 0")
            return

        selected = self.file_list.curselection()
        if not selected:
            self.preview_position.set(f"0 / {len(self.files)}")
            return
        index = selected[0]
        self.preview_position.set(f"{index + 1} / {len(self.files)}")

    def _select_file_index(self, index: int) -> None:
        if not self.files:
            self._update_preview_position()
            return

        index = max(0, min(index, len(self.files) - 1))
        self.file_list.selection_clear(0, self.tk.END)
        self.file_list.selection_set(index)
        self.file_list.activate(index)
        self.file_list.see(index)
        self.load_selected_preview()

    def select_previous_file(self) -> None:
        selected = self.file_list.curselection()
        index = selected[0] - 1 if selected else 0
        self._select_file_index(index)

    def select_next_file(self) -> None:
        selected = self.file_list.curselection()
        index = selected[0] + 1 if selected else 0
        self._select_file_index(index)

    def _enable_drag_and_drop(self) -> None:
        if self.drop_file_token is None:
            return

        widgets = [
            self.root,
            self.toolbar,
            self.content,
            self.main_pane,
            self.sidebar,
            self.sidebar_split,
            self.file_list_pane,
            self.file_list_section,
            self.file_list,
            self.settings_pane,
            self.settings_section,
            self.preview_column,
            self.preview_frame,
            self.preview_stage,
            self.preview_surface,
            self.preview_label,
            self.export_section,
            self.toast_panel,
        ]
        self.drop_target_widgets = widgets
        for widget in widgets:
            widget.drop_target_register(self.drop_file_token)
            widget.dnd_bind("<<Drop>>", self._handle_drop)

    def _handle_drop(self, event) -> str:
        paths = parse_dropped_paths(event.data, self.root.tk.splitlist)
        self.add_paths(paths)
        return "break"

    def schedule_preview_update(self, delay: int = 120) -> None:
        if self.preview_source is None:
            self._redraw_preview_backdrop()
            return
        if self.preview_job is not None:
            self.root.after_cancel(self.preview_job)
        self.preview_job = self.root.after(delay, self._run_scheduled_preview_update)

    def _run_scheduled_preview_update(self) -> None:
        self.preview_job = None
        self.update_preview(reset_view=False)

    def settings(self) -> UnmultSettings:
        white_point = max(self.white_point.get(), self.black_point.get() + 1)
        return UnmultSettings(
            black_point=self.black_point.get(),
            white_point=white_point,
            gamma=self.gamma.get(),
            mode=self.mode.get(),
            premultiplied_output=self.premultiplied_output.get(),
            processing_mode=self.processing_mode.get(),
            key_color=self.key_color.get(),
            color_tolerance=self.color_tolerance.get(),
            color_softness=self.color_softness.get(),
            edge_contract=self.edge_contract.get(),
            alpha_cutoff=self.alpha_cutoff.get(),
            fringe_cleanup=self.fringe_cleanup.get(),
        )

    def add_files(self) -> None:
        selected = self.filedialog.askopenfilenames(
            title="选择图片",
            filetypes=(
                ("Image files", "*.png *.jpg *.jpeg *.tif *.tiff *.bmp *.webp"),
                ("All files", "*.*"),
            ),
        )
        self.add_paths([Path(item) for item in selected])

    def add_folder(self) -> None:
        selected = self.filedialog.askdirectory(title="选择图片文件夹")
        if selected:
            self.add_paths([Path(selected)])

    def add_paths(self, paths: Sequence[Path]) -> None:
        found = collect_images(paths, recursive=self.recursive.get())
        known = set(self.files)
        self.files.extend(path for path in found if path not in known)
        self.refresh_file_list()

        if self.files and self.preview_source is None:
            self.file_list.selection_set(0)
            self.load_selected_preview()

        self.status.set(f"已载入 {len(self.files)} 张图片。")

    def clear_files(self) -> None:
        self.files.clear()
        self.file_list_paths.clear()
        self.file_settings.clear()
        self._clear_preview_display()
        self.file_list.delete(0, self.tk.END)
        self._update_preview_position()
        self.status.set("列表已清空。")

    def _settings_copy(self, settings: UnmultSettings) -> UnmultSettings:
        return replace(settings)

    def _mode_label(self, settings: UnmultSettings) -> str:
        if settings.processing_mode == PROCESSING_MODE_SOLID:
            return "纯色"
        return "黑底"

    def _file_list_label(self, path: Path) -> str:
        saved_settings = self.file_settings.get(path)
        if saved_settings is None:
            settings = self.settings()
            return f"[未保存][{self._mode_label(settings)}] {path}"
        return f"[已保存][{self._mode_label(saved_settings)}] {path}"

    def settings_for_file(self, path: Path) -> UnmultSettings:
        settings = self.file_settings.get(path)
        if settings is None:
            return self.settings()
        return self._settings_copy(settings)

    def save_current_settings_to_selected_file(self) -> None:
        path = self.selected_file()
        if path is None:
            self.status.set("请先选择图片。")
            return
        self._commit_active_setting_entry()
        self.file_settings[path] = self._settings_copy(self.settings())
        self.refresh_file_list()
        self.status.set(f"已保存当前参数：{path.name}")

    def apply_current_settings_to_selected_files(self) -> None:
        selected = self.file_list.curselection()
        if not selected:
            self.save_current_settings_to_selected_file()
            return
        self._commit_active_setting_entry()
        settings = self._settings_copy(self.settings())
        applied = 0
        for index in selected:
            if index < len(self.file_list_paths):
                self.file_settings[self.file_list_paths[index]] = self._settings_copy(settings)
                applied += 1
        self.refresh_file_list()
        self.status.set(f"已套用当前参数到 {applied} 张图片。")

    def load_settings_into_ui(self, settings: UnmultSettings) -> None:
        self.black_point.set(settings.black_point)
        self.white_point.set(settings.white_point)
        self.gamma.set(settings.gamma)
        self.mode.set(settings.mode)
        self.processing_mode.set(settings.processing_mode)
        self.key_color.set(settings.key_color)
        self.color_tolerance.set(settings.color_tolerance)
        self.color_softness.set(settings.color_softness)
        self.edge_contract.set(settings.edge_contract)
        self.alpha_cutoff.set(settings.alpha_cutoff)
        self.fringe_cleanup.set(settings.fringe_cleanup)
        self.premultiplied_output.set(settings.premultiplied_output)
        self._sync_processing_mode_controls()
        self._clear_preview_cache()

    def refresh_file_list(self) -> None:
        selected_path = None
        selected = self.file_list.curselection()
        if selected:
            index = selected[0]
            if index < len(self.file_list_paths):
                selected_path = self.file_list_paths[index]

        self.file_list.delete(0, self.tk.END)
        self.file_list_paths = list(self.files)
        for path in self.files:
            self.file_list.insert(self.tk.END, self._file_list_label(path))
        restored_selection = False
        if selected_path is not None:
            for index, path in enumerate(self.files):
                if path == selected_path:
                    self.file_list.selection_set(index)
                    self.file_list.activate(index)
                    self.file_list.see(index)
                    restored_selection = True
                    break
        if selected_path is not None and not restored_selection:
            self._clear_preview_display()
        self._update_preview_position()

    def selected_file_index(self) -> int | None:
        selected = self.file_list.curselection()
        if selected:
            index = selected[0]
        else:
            try:
                index = self.file_list.index("active")
            except self.tk.TclError:
                return None
        if index >= len(self.files):
            return None
        return index

    def selected_file(self) -> Path | None:
        index = self.selected_file_index()
        if index is None:
            return self.files[0] if self.files else None
        return self.files[index]

    def remove_selected_file(self) -> None:
        index = self.selected_file_index()
        if index is None:
            self.status.set("请先选择要移除的图片。")
            return
        removed = self.files.pop(index)
        self.file_settings.pop(removed, None)
        self.refresh_file_list()
        self.status.set(f"已移除：{removed.name}")

    def load_selected_preview(self) -> None:
        path = self.selected_file()
        if path is None:
            return

        try:
            if path in self.file_settings:
                self.load_settings_into_ui(self.file_settings[path])
            with Image.open(path) as image:
                self.preview_source = make_preview_source(image)
            self._clear_preview_cache()
            self.preview_photo = None
            self._set_preview_message(f"正在生成预览：{path.name}")
            self.schedule_preview_update(delay=80)
            self._update_preview_position()
            self.status.set(f"预览：{path.name}")
        except OSError as exc:
            self._clear_preview_display()
            self._update_preview_position()
            self.status.set(f"预览失败：{path.name}")
            self.messagebox.showerror("无法打开图片", f"{path}\n\n{exc}")

    def _clear_preview_display(self) -> None:
        if self.preview_job is not None:
            self.root.after_cancel(self.preview_job)
            self.preview_job = None
        self.preview_source = None
        self.preview_photo = None
        self.preview_display_image = None
        self._clear_preview_cache()
        self._set_preview_message(PREVIEW_EMPTY_TEXT)

    def _clear_preview_cache(self) -> None:
        self.processed_preview_key = None
        self.processed_preview_image = None
        self.composite_preview_key = None
        self.composite_preview_image = None

    def _processed_preview_for(self, settings: UnmultSettings) -> Image.Image:
        if self.preview_source is None:
            raise ValueError("No preview source loaded.")
        key = (id(self.preview_source), settings)
        if key != self.processed_preview_key or self.processed_preview_image is None:
            self.processed_preview_image = process_image(self.preview_source, settings)
            self.processed_preview_key = key
            self.composite_preview_key = None
            self.composite_preview_image = None
        return self.processed_preview_image

    def _composite_preview_for(
        self,
        processed: Image.Image,
        settings: UnmultSettings,
        background: str,
    ) -> Image.Image:
        if self.preview_source is None:
            raise ValueError("No preview source loaded.")
        key = (id(self.preview_source), settings, background)
        if key != self.composite_preview_key or self.composite_preview_image is None:
            self.composite_preview_image = composite_preview(processed, background)
            self.composite_preview_key = key
        return self.composite_preview_image

    def update_preview(self, *, reset_view: bool = True) -> None:
        if self.preview_source is None:
            return
        if self.preview_job is not None:
            self.root.after_cancel(self.preview_job)
            self.preview_job = None

        try:
            settings = self.settings()
            processed = self._processed_preview_for(settings)
            preview = self._composite_preview_for(
                processed,
                settings,
                self.preview_bg.get(),
            )
            self._display_preview_image(preview, reset_view=reset_view)
        except Exception as exc:
            self.status.set(f"预览失败：{exc}")

    def _display_preview_image(self, image: Image.Image, *, reset_view: bool = True) -> None:
        self.preview_display_image = image.copy()
        if reset_view or self.preview_image_item is None:
            self.fit_preview_to_canvas()
        else:
            self._draw_preview_canvas()

    def show_original_preview(self) -> None:
        if self.preview_source is None:
            return
        if self.preview_job is not None:
            self.root.after_cancel(self.preview_job)
            self.preview_job = None
        preview = composite_preview(self.preview_source, self.preview_bg.get())
        self._display_preview_image(preview, reset_view=False)

    def restore_processed_preview(self) -> None:
        if self.preview_source is None:
            return
        self.update_preview(reset_view=False)

    def pick_output_dir(self) -> None:
        selected = self.filedialog.askdirectory(title="选择输出目录")
        if selected:
            self.output_dir.set(selected)

    def open_output_dir(self) -> None:
        output_dir = Path(self.output_dir.get()).expanduser()
        try:
            output_dir.mkdir(parents=True, exist_ok=True)
            open_path_in_file_manager(output_dir)
            self.status.set(f"已打开输出文件夹：{output_dir}")
        except Exception as exc:
            self.status.set("打开输出文件夹失败。")
            self.messagebox.showerror("无法打开输出文件夹", f"{output_dir}\n\n{exc}")

    def open_selected_file_folder(self) -> None:
        path = self.selected_file()
        if path is None:
            self.status.set("请先选择图片。")
            return
        folder = path.parent
        try:
            open_path_in_file_manager(folder)
            self.status.set(f"已打开原图所在文件夹：{folder}")
        except Exception as exc:
            self.status.set("打开原图所在文件夹失败。")
            self.messagebox.showerror("无法打开原图所在文件夹", f"{folder}\n\n{exc}")

    def process_selected_file(self) -> None:
        path = self.selected_file()
        if path is None:
            self.messagebox.showwarning("没有图片", "请先添加并选择一张图片。")
            return
        if self.is_processing:
            self.status.set("处理正在进行中，请稍候。")
            return

        output_dir = Path(self.output_dir.get()).expanduser()
        self.save_current_settings_to_selected_file()
        settings = self.settings_for_file(path)
        suffix = self.suffix.get() or "_unmult"
        overwrite = self.overwrite.get()
        protected_files = list(self.files)
        self.is_processing = True
        self.status.set(f"正在处理：{path.name}")

        def worker() -> None:
            try:
                written = process_images(
                    [path],
                    output_dir,
                    settings,
                    suffix,
                    overwrite,
                    set(),
                    protected_files,
                )
                self.worker_queue.put(
                    ("current_done", f"完成：已输出 {len(written)} 个 PNG 到 {output_dir}")
                )
            except Exception as exc:
                self.worker_queue.put(("error", str(exc)))

        threading.Thread(target=worker, daemon=True).start()

    def start_batch(self) -> None:
        if not self.files:
            self.messagebox.showwarning("没有图片", "请先添加图片或文件夹。")
            return
        if self.is_processing:
            self.status.set("批处理正在进行中，请稍候。")
            return

        output_dir = Path(self.output_dir.get()).expanduser()
        suffix = self.suffix.get() or "_unmult"
        overwrite = self.overwrite.get()
        files = list(self.files)
        self._commit_active_setting_entry()
        batch_settings = {
            image_path: self.settings_for_file(image_path) for image_path in files
        }
        self.is_processing = True
        self.status.set(f"正在处理 0 / {len(files)} ...")

        def worker() -> None:
            try:
                written: list[Path] = []
                failed: list[tuple[Path, str]] = []
                reserved_paths: set[str] = set()
                for index, image_path in enumerate(files, 1):
                    try:
                        settings = batch_settings[image_path]
                        output = process_images(
                            [image_path],
                            output_dir,
                            settings,
                            suffix,
                            overwrite,
                            reserved_paths,
                            files,
                        )
                        written.extend(output)
                    except Exception as exc:
                        failed.append((image_path, str(exc)))
                    self.worker_queue.put(
                        ("progress", f"正在处理 {index} / {len(files)} ...")
                    )
                if failed:
                    message = (
                        f"完成：成功 {len(written)}，失败 {len(failed)}，"
                        f"输出到 {output_dir}"
                    )
                else:
                    message = f"完成：已输出 {len(written)} 个 PNG 到 {output_dir}"
                self.worker_queue.put(("done", message))
            except Exception as exc:
                self.worker_queue.put(("error", str(exc)))

        threading.Thread(target=worker, daemon=True).start()

    def _poll_worker_queue(self) -> None:
        try:
            while True:
                kind, payload = self.worker_queue.get_nowait()
                if kind == "update_result":
                    title, message = payload
                    self._show_update_result(str(title), str(message))
                    continue

                message = str(payload)
                self.status.set(message)
                if kind == "done":
                    self.is_processing = False
                    self.messagebox.showinfo("批处理完成", message)
                elif kind == "current_done":
                    self.is_processing = False
                    self.messagebox.showinfo("当前图片导出完成", message)
                    index = self.selected_file_index()
                    if index is not None and index + 1 < len(self.files):
                        self._select_file_index(index + 1)
                elif kind == "error":
                    self.is_processing = False
                    self.messagebox.showerror("批处理失败", message)
        except queue.Empty:
            pass

        self.worker_poll_job = self.root.after(120, self._poll_worker_queue)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Transparent PNG batch processing tool.")
    parser.add_argument(
        "input",
        nargs="*",
        type=Path,
        help="Input image files or folders.",
    )
    parser.add_argument("-o", "--output", type=Path, default=Path("unmult_output"))
    parser.add_argument("--black-point", type=int, default=0)
    parser.add_argument("--white-point", type=int, default=255)
    parser.add_argument("--gamma", type=float, default=1.0)
    parser.add_argument("--mode", choices=("max", "luma", "average"), default="max")
    parser.add_argument("--suffix", default="_unmult")
    parser.add_argument("--recursive", action="store_true")
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--premultiplied-output", action="store_true")
    parser.add_argument("--gui", action="store_true", help="Open the graphical batch tool.")
    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()

    if args.gui or not args.input:
        UnmultApp().run()
        return 0

    inputs = collect_images(args.input, recursive=args.recursive)
    if not inputs:
        parser.error("No supported images were found.")

    settings = UnmultSettings(
        black_point=args.black_point,
        white_point=args.white_point,
        gamma=args.gamma,
        mode=args.mode,
        premultiplied_output=args.premultiplied_output,
    )
    written = process_images(inputs, args.output, settings, args.suffix, args.overwrite)
    print(f"Processed {len(written)} image(s).")
    for path in written:
        print(path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
