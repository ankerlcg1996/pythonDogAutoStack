from __future__ import annotations

import ctypes
import struct
import time
from pathlib import Path
from ctypes import wintypes


HWND = 8917024  # 也可以写成 "0x4f0f18"
CAPTURE_MODE = "all"
TIMEOUT_MS = 2000
CLIENT_AREA_ONLY = False
AUTO_RESOLVE_ROOTOWNER_WHEN_EMPTY = True
ENABLE_WGC_MODES = False  # False 时跳过 windows_graphics_capture


def enable_per_monitor_dpi_awareness() -> None:
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    try:
        user32.SetProcessDpiAwarenessContext.argtypes = [ctypes.c_void_p]
        user32.SetProcessDpiAwarenessContext.restype = wintypes.BOOL
        DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2 = ctypes.c_void_p(-4)
        user32.SetProcessDpiAwarenessContext(DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2)
    except AttributeError:
        pass


class DsCaptureOptions(ctypes.Structure):
    _fields_ = [
        ("timeout_ms", ctypes.c_int32),
        ("mode", ctypes.c_int32),
        ("client_area_only", ctypes.c_int32),
    ]


class DsCaptureFrame(ctypes.Structure):
    _fields_ = [
        ("data", ctypes.POINTER(ctypes.c_uint8)),
        ("width", ctypes.c_int32),
        ("height", ctypes.c_int32),
        ("stride", ctypes.c_int32),
        ("channels", ctypes.c_int32),
        ("backend", ctypes.c_int32),
    ]


MODE_MAP = {
    "print_window_renderfullcontent": 2,
    "print_window_basic": 3,
    "print_window_client_only": 4,
    "bitblt_window_dc_captureblt": 5,
    "bitblt_window_dc": 6,
    "bitblt_client_dc_captureblt": 7,
    "bitblt_client_dc": 8,
    "desktop_duplication_window_region": 9,
}

BACKEND_MAP = {
    0: "unknown",
    1: "windows_graphics_capture",
    2: "print_window_renderfullcontent",
    3: "print_window_basic",
    4: "print_window_client_only",
    5: "bitblt_window_dc_captureblt",
    6: "bitblt_window_dc",
    7: "bitblt_client_dc_captureblt",
    8: "bitblt_client_dc",
    9: "desktop_duplication_window_region",
}

ALL_MODE_PRIORITY = [
    "print_window_renderfullcontent",
    "print_window_basic",
    "print_window_client_only",
    "desktop_duplication_window_region",
    "bitblt_window_dc_captureblt",
    "bitblt_window_dc",
    "bitblt_client_dc_captureblt",
    "bitblt_client_dc",
    "windows_graphics_capture",
]


def normalize_hwnd(hwnd_value: int | str) -> int:
    if isinstance(hwnd_value, int):
        return hwnd_value
    text = str(hwnd_value).strip().lower()
    if text.startswith("0x"):
        return int(text, 16)
    return int(text, 10)


def get_window_rect(user32: ctypes.WinDLL, hwnd: int) -> tuple[int, int, int, int]:
    rect = wintypes.RECT()
    if not user32.GetWindowRect(hwnd, ctypes.byref(rect)):
        return 0, 0, 0, 0
    return rect.left, rect.top, rect.right, rect.bottom


def rect_is_empty(rect: tuple[int, int, int, int]) -> bool:
    left, top, right, bottom = rect
    return right <= left or bottom <= top


def get_hwnd_text(user32: ctypes.WinDLL, hwnd: int) -> tuple[str, str]:
    text_len = user32.GetWindowTextLengthW(hwnd)
    title_buf = ctypes.create_unicode_buffer(text_len + 1)
    user32.GetWindowTextW(hwnd, title_buf, len(title_buf))
    class_buf = ctypes.create_unicode_buffer(256)
    user32.GetClassNameW(hwnd, class_buf, len(class_buf))
    return title_buf.value, class_buf.value


def resolve_capture_hwnd(user32: ctypes.WinDLL, hwnd: int) -> int:
    rect = get_window_rect(user32, hwnd)
    if not AUTO_RESOLVE_ROOTOWNER_WHEN_EMPTY or not rect_is_empty(rect):
        return hwnd

    GA_ROOTOWNER = 3
    candidate = user32.GetAncestor(hwnd, GA_ROOTOWNER)
    if not candidate:
        return hwnd

    candidate_rect = get_window_rect(user32, candidate)
    if rect_is_empty(candidate_rect):
        return hwnd

    title, class_name = get_hwnd_text(user32, hwnd)
    candidate_title, candidate_class = get_hwnd_text(user32, candidate)
    print(
        "resolve_hwnd="
        f"input({hwnd}, title={title!r}, class={class_name!r}, rect={rect}) -> "
        f"rootowner({candidate}, title={candidate_title!r}, class={candidate_class!r}, rect={candidate_rect})"
    )
    return int(candidate)


def read_last_error(native: ctypes.CDLL) -> str:
    size = native.ds_get_last_error(None, 0)
    if size <= 0:
        return ""
    buffer = ctypes.create_string_buffer(size + 1)
    native.ds_get_last_error(buffer, size + 1)
    return buffer.value.decode("utf-8", errors="replace").strip()


def write_bmp(path: Path, width: int, height: int, stride: int, bgra_bytes: bytes) -> None:
    pixel_bytes = width * 4
    image_size = pixel_bytes * height
    file_size = 14 + 40 + image_size
    file_header = struct.pack("<2sIHHI", b"BM", file_size, 0, 0, 54)
    info_header = struct.pack("<IIIHHIIIIII", 40, width, height, 1, 32, 0, image_size, 3780, 3780, 0, 0)

    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("wb") as file:
        file.write(file_header)
        file.write(info_header)
        for row in range(height - 1, -1, -1):
            start = row * stride
            file.write(bgra_bytes[start : start + pixel_bytes])


def sample_frame_stats(width: int, height: int, stride: int, bgra_bytes: bytes) -> tuple[int, int, int, int]:
    sample_cols = min(width, 64)
    sample_rows = min(height, 64)
    if sample_cols <= 0 or sample_rows <= 0:
        return 0, 0, 0

    step_x = max(width // sample_cols, 1)
    step_y = max(height // sample_rows, 1)
    white = 0
    black = 0
    total = 0
    colors: set[tuple[int, int, int]] = set()

    for y in range(0, height, step_y):
        row_start = y * stride
        for x in range(0, width, step_x):
            pixel_start = row_start + x * 4
            b = bgra_bytes[pixel_start]
            g = bgra_bytes[pixel_start + 1]
            r = bgra_bytes[pixel_start + 2]
            colors.add((r, g, b))
            if r >= 250 and g >= 250 and b >= 250:
                white += 1
            elif r <= 5 and g <= 5 and b <= 5:
                black += 1
            total += 1
            if total >= 4096:
                return total, white, black, len(colors)

    return total, white, black, len(colors)


def is_blank_frame(width: int, height: int, stride: int, bgra_bytes: bytes) -> tuple[bool, str]:
    total, white, black, unique_colors = sample_frame_stats(width, height, stride, bgra_bytes)
    if total <= 0:
        return True, "empty_sample"

    white_ratio = white / total
    black_ratio = black / total
    if white_ratio >= 0.98 and unique_colors <= 2:
        return True, f"uniform_white_like sample_white_ratio={white_ratio:.3f} unique_colors={unique_colors}"
    if black_ratio >= 0.98 and unique_colors <= 2:
        return True, f"uniform_black_like sample_black_ratio={black_ratio:.3f} unique_colors={unique_colors}"
    return False, ""


def try_capture(native: ctypes.CDLL, project_root: Path, mode_name: str) -> bool:
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    user32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
    user32.GetWindowRect.restype = wintypes.BOOL
    user32.GetAncestor.argtypes = [wintypes.HWND, ctypes.c_uint]
    user32.GetAncestor.restype = wintypes.HWND
    user32.GetWindowTextLengthW.argtypes = [wintypes.HWND]
    user32.GetWindowTextLengthW.restype = ctypes.c_int
    user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    user32.GetWindowTextW.restype = ctypes.c_int
    user32.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    user32.GetClassNameW.restype = ctypes.c_int

    input_hwnd = normalize_hwnd(HWND)
    hwnd = resolve_capture_hwnd(user32, input_hwnd)
    options = DsCaptureOptions(
        timeout_ms=max(int(TIMEOUT_MS), 100),
        mode=MODE_MAP[mode_name],
        client_area_only=1 if CLIENT_AREA_ONLY else 0,
    )
    frame = DsCaptureFrame()
    started_at = time.perf_counter()
    result = native.ds_capture_window(hwnd, ctypes.byref(options), ctypes.byref(frame))
    elapsed_ms = (time.perf_counter() - started_at) * 1000
    if result != 0:
        print(f"capture_ok=False mode={mode_name} elapsed_ms={elapsed_ms:.1f} error={read_last_error(native) or result}")
        return False

    try:
        total = frame.stride * frame.height
        raw = ctypes.string_at(frame.data, total)
        is_blank, blank_reason = is_blank_frame(frame.width, frame.height, frame.stride, raw)
        if is_blank:
            print(
                f"capture_ok=False mode={mode_name} elapsed_ms={elapsed_ms:.1f} "
                f"error=blank_frame_detected {blank_reason}"
            )
            return False
        output_path = project_root / "temp" / f"py_ds_capture_hwnd_{hwnd}_{mode_name}.bmp"
        write_bmp(output_path, frame.width, frame.height, frame.stride, raw)
        print("capture_ok=True")
        print(f"input_hwnd={input_hwnd}")
        print(f"capture_hwnd={hwnd}")
        print(f"mode={mode_name}")
        print(f"backend={BACKEND_MAP.get(frame.backend, 'unknown')}")
        print(f"width={frame.width}")
        print(f"height={frame.height}")
        print(f"elapsed_ms={elapsed_ms:.1f}")
        print(f"output={output_path}")
        return True
    finally:
        native.ds_free_frame(ctypes.byref(frame))


def main() -> None:
    enable_per_monitor_dpi_awareness()

    if CAPTURE_MODE != "all" and CAPTURE_MODE not in MODE_MAP:
        raise ValueError(f"unsupported CAPTURE_MODE: {CAPTURE_MODE}")

    project_root = Path(__file__).resolve().parents[1]
    dll_path = project_root / "lib" / "ds" / "build" / "Release" / "ds.dll"
    if not dll_path.exists():
        raise FileNotFoundError(f"ds.dll not found: {dll_path}")

    native = ctypes.CDLL(str(dll_path))
    native.ds_capture_window.argtypes = [
        ctypes.c_uint64,
        ctypes.POINTER(DsCaptureOptions),
        ctypes.POINTER(DsCaptureFrame),
    ]
    native.ds_capture_window.restype = ctypes.c_int32
    native.ds_free_frame.argtypes = [ctypes.POINTER(DsCaptureFrame)]
    native.ds_free_frame.restype = None
    native.ds_get_last_error.argtypes = [ctypes.c_char_p, ctypes.c_int32]
    native.ds_get_last_error.restype = ctypes.c_int32

    modes = ALL_MODE_PRIORITY if CAPTURE_MODE == "all" else [CAPTURE_MODE]
    if not ENABLE_WGC_MODES:
        modes = [mode_name for mode_name in modes if not mode_name.startswith("windows_graphics_capture")]
        if not modes:
            raise RuntimeError("all selected modes depend on WGC, but ENABLE_WGC_MODES is False")

    for mode_name in modes:
        if try_capture(native, project_root, mode_name):
            return

    raise RuntimeError("all capture modes failed")


if __name__ == "__main__":
    main()
