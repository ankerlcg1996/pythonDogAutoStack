from __future__ import annotations

import argparse
import ctypes
import struct
import time
from dataclasses import dataclass
from pathlib import Path
from ctypes import wintypes


class CaptureError(RuntimeError):
    """截图失败异常。

    当窗口截图失败、返回空白帧、参数非法或底层 `ds.dll`
    调用异常时，统一抛出此异常，便于业务层统一处理。
    """


class _DsCaptureOptions(ctypes.Structure):
    """ds.dll 截图配置结构体。"""

    _fields_ = [
        ("timeout_ms", ctypes.c_int32),
        ("mode", ctypes.c_int32),
        ("client_area_only", ctypes.c_int32),
    ]


class _DsCaptureFrame(ctypes.Structure):
    """ds.dll 返回的原始截图帧结构体。"""

    _fields_ = [
        ("data", ctypes.POINTER(ctypes.c_uint8)),
        ("width", ctypes.c_int32),
        ("height", ctypes.c_int32),
        ("stride", ctypes.c_int32),
        ("channels", ctypes.c_int32),
        ("backend", ctypes.c_int32),
    ]


@dataclass(slots=True)
class WindowBounds:
    """窗口边界信息。"""

    left: int
    top: int
    right: int
    bottom: int

    @property
    def width(self) -> int:
        """返回窗口宽度。"""
        return self.right - self.left

    @property
    def height(self) -> int:
        """返回窗口高度。"""
        return self.bottom - self.top


@dataclass(slots=True)
class CaptureResult:
    """落地图像后的截图结果。"""

    hwnd: int
    capture_hwnd: int
    requested_mode: str | None
    used_mode: str
    backend: str
    width: int
    height: int
    elapsed_ms: float
    bounds: WindowBounds
    crop_box: tuple[int, int, int, int]
    output_path: Path


@dataclass(slots=True)
class CaptureFrame:
    """内存截图结果。

    该对象直接保存裁剪后的 `BGRA` 原始字节，可继续用于找图、OCR、
    留证图绘制等后续流程，避免中间截图落盘。
    """

    hwnd: int
    capture_hwnd: int
    requested_mode: str | None
    used_mode: str
    backend: str
    width: int
    height: int
    elapsed_ms: float
    bounds: WindowBounds
    crop_box: tuple[int, int, int, int]
    bgra_bytes: bytes


MODE_MAP = {
    "windows_graphics_capture": 1,
    "print_window_renderfullcontent": 2,
    "print_window_basic": 3,
    "print_window_client_only": 4,
    "bitblt_window_dc_captureblt": 5,
    "bitblt_window_dc": 6,
    "bitblt_client_dc_captureblt": 7,
    "bitblt_client_dc": 8,
    "desktop_duplication_window_region": 9,
    "hook": 10,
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
    10: "hook",
}

DEFAULT_MODE_PRIORITY = [
    "print_window_renderfullcontent",
    "print_window_basic",
    "print_window_client_only",
    "desktop_duplication_window_region",
    "bitblt_window_dc_captureblt",
    "bitblt_window_dc",
    "bitblt_client_dc_captureblt",
    "bitblt_client_dc",
]


def enable_per_monitor_dpi_awareness() -> None:
    """启用 Per-Monitor DPI Aware V2。

    目的:
        让当前进程读取到真实窗口尺寸，避免 DPI 虚拟化导致截图不全。
    """
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    try:
        user32.SetProcessDpiAwarenessContext.argtypes = [ctypes.c_void_p]
        user32.SetProcessDpiAwarenessContext.restype = wintypes.BOOL
        dpi_context = ctypes.c_void_p(-4)
        user32.SetProcessDpiAwarenessContext(dpi_context)
    except AttributeError:
        pass


def normalize_hwnd(hwnd_value: int | str) -> int:
    """标准化窗口句柄。

    Args:
        hwnd_value: 原始句柄值，支持整数、十进制字符串或十六进制字符串。

    Returns:
        解析后的整数句柄。
    """
    if isinstance(hwnd_value, int):
        return hwnd_value
    text = str(hwnd_value).strip().lower()
    if text.startswith("0x"):
        return int(text, 16)
    return int(text, 10)


def _bind_user32() -> ctypes.WinDLL:
    """加载并声明 user32 所需函数签名。

    Returns:
        已绑定参数与返回值的 `user32` 动态库句柄。
    """
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    user32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
    user32.GetWindowRect.restype = wintypes.BOOL
    user32.GetClientRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
    user32.GetClientRect.restype = wintypes.BOOL
    user32.ClientToScreen.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.POINT)]
    user32.ClientToScreen.restype = wintypes.BOOL
    user32.GetAncestor.argtypes = [wintypes.HWND, ctypes.c_uint]
    user32.GetAncestor.restype = wintypes.HWND
    return user32


def _bind_dwmapi() -> ctypes.WinDLL:
    """加载并声明 dwmapi 所需函数签名。

    Returns:
        已绑定参数与返回值的 `dwmapi` 动态库句柄。
    """
    dwmapi = ctypes.WinDLL("dwmapi", use_last_error=True)
    dwmapi.DwmGetWindowAttribute.argtypes = [wintypes.HWND, ctypes.c_uint, ctypes.c_void_p, ctypes.c_uint]
    dwmapi.DwmGetWindowAttribute.restype = ctypes.c_long
    return dwmapi


def get_window_bounds(hwnd: int, *, client_area_only: bool = False) -> WindowBounds:
    """获取窗口真实边界。

    Args:
        hwnd: 目标窗口句柄。
        client_area_only: 为 `True` 时仅返回客户区边界。

    Returns:
        窗口或客户区的屏幕绝对边界。
    """
    user32 = _bind_user32()
    if client_area_only:
        rect = wintypes.RECT()
        if not user32.GetClientRect(hwnd, ctypes.byref(rect)):
            raise CaptureError("GetClientRect failed")
        left_top = wintypes.POINT(rect.left, rect.top)
        right_bottom = wintypes.POINT(rect.right, rect.bottom)
        if not user32.ClientToScreen(hwnd, ctypes.byref(left_top)):
            raise CaptureError("ClientToScreen(left_top) failed")
        if not user32.ClientToScreen(hwnd, ctypes.byref(right_bottom)):
            raise CaptureError("ClientToScreen(right_bottom) failed")
        return WindowBounds(left_top.x, left_top.y, right_bottom.x, right_bottom.y)

    rect = wintypes.RECT()
    dwmapi = _bind_dwmapi()
    hr = dwmapi.DwmGetWindowAttribute(hwnd, 9, ctypes.byref(rect), ctypes.sizeof(rect))
    if hr == 0 and rect.right > rect.left and rect.bottom > rect.top:
        return WindowBounds(rect.left, rect.top, rect.right, rect.bottom)

    if not user32.GetWindowRect(hwnd, ctypes.byref(rect)):
        raise CaptureError("GetWindowRect failed")
    return WindowBounds(rect.left, rect.top, rect.right, rect.bottom)


def resolve_capture_hwnd(hwnd: int) -> int:
    """解析实际用于截图的句柄。

    Args:
        hwnd: 输入窗口句柄。

    Returns:
        可用于截图的最终句柄。若原句柄无有效尺寸，则尝试回退到根所有者窗口。
    """
    user32 = _bind_user32()
    bounds = get_window_bounds(hwnd)
    if bounds.width > 0 and bounds.height > 0:
        return hwnd

    ga_rootowner = 3
    candidate = user32.GetAncestor(hwnd, ga_rootowner)
    if not candidate:
        return hwnd
    candidate_bounds = get_window_bounds(int(candidate))
    if candidate_bounds.width <= 0 or candidate_bounds.height <= 0:
        return hwnd
    return int(candidate)


def _resolve_dll_path(dll_path: str | Path | None = None) -> Path:
    """解析 ds.dll 路径。

    Args:
        dll_path: 用户显式传入的 dll 路径。

    Returns:
        可用的 `ds.dll` 绝对路径。
    """
    if dll_path:
        path = Path(dll_path).expanduser().resolve()
        if not path.exists():
            raise FileNotFoundError(path)
        return path

    project_root = Path(__file__).resolve().parents[2]
    candidates = [
        project_root / "lib" / "ds" / "build" / "Release" / "ds.dll",
        project_root / "lib" / "ds" / "build" / "Debug" / "ds.dll",
    ]
    for path in candidates:
        if path.exists():
            return path
    raise FileNotFoundError("ds.dll not found")


def _load_native(dll_path: str | Path | None = None) -> ctypes.CDLL:
    """加载 ds.dll 并绑定导出函数。

    Args:
        dll_path: 可选的 dll 路径。

    Returns:
        已完成函数签名绑定的动态库对象。
    """
    native = ctypes.CDLL(str(_resolve_dll_path(dll_path)))
    native.ds_capture_window.argtypes = [
        ctypes.c_uint64,
        ctypes.POINTER(_DsCaptureOptions),
        ctypes.POINTER(_DsCaptureFrame),
    ]
    native.ds_capture_window.restype = ctypes.c_int32
    native.ds_free_frame.argtypes = [ctypes.POINTER(_DsCaptureFrame)]
    native.ds_free_frame.restype = None
    native.ds_get_last_error.argtypes = [ctypes.c_char_p, ctypes.c_int32]
    native.ds_get_last_error.restype = ctypes.c_int32
    return native


def _read_last_error(native: ctypes.CDLL) -> str:
    """读取 ds.dll 最近一次错误信息。

    Args:
        native: 已加载的 ds.dll 句柄。

    Returns:
        UTF-8 解码后的错误文本。
    """
    size = native.ds_get_last_error(None, 0)
    if size <= 0:
        return ""
    buffer = ctypes.create_string_buffer(size + 1)
    native.ds_get_last_error(buffer, size + 1)
    return buffer.value.decode("utf-8", errors="replace").strip()


def _sample_frame_stats(width: int, height: int, stride: int, bgra_bytes: bytes) -> tuple[int, int, int, int]:
    """对截图帧做稀疏采样统计。

    Args:
        width: 图像宽度。
        height: 图像高度。
        stride: 每行字节跨度。
        bgra_bytes: 原始 BGRA 字节流。

    Returns:
        采样总数、近白像素数、近黑像素数、颜色种类数。
    """
    sample_cols = min(width, 64)
    sample_rows = min(height, 64)
    if sample_cols <= 0 or sample_rows <= 0:
        return 0, 0, 0, 0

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


def _is_blank_frame(width: int, height: int, stride: int, bgra_bytes: bytes) -> tuple[bool, str]:
    """判断截图是否为黑屏或白屏空白帧。

    Args:
        width: 图像宽度。
        height: 图像高度。
        stride: 每行字节跨度。
        bgra_bytes: 原始 BGRA 字节流。

    Returns:
        第一项表示是否为空白帧，第二项为诊断原因。
    """
    total, white, black, unique_colors = _sample_frame_stats(width, height, stride, bgra_bytes)
    if total <= 0:
        return True, "empty_sample"

    white_ratio = white / total
    black_ratio = black / total
    if white_ratio >= 0.98 and unique_colors <= 2:
        return True, f"uniform_white_like sample_white_ratio={white_ratio:.3f} unique_colors={unique_colors}"
    if black_ratio >= 0.98 and unique_colors <= 2:
        return True, f"uniform_black_like sample_black_ratio={black_ratio:.3f} unique_colors={unique_colors}"
    return False, ""


def _normalize_crop_box(
    width: int,
    height: int,
    x1: int | None,
    y1: int | None,
    x2: int | None,
    y2: int | None,
) -> tuple[int, int, int, int]:
    """标准化裁剪区域。

    Args:
        width: 原图宽度。
        height: 原图高度。
        x1: 裁剪左边界。
        y1: 裁剪上边界。
        x2: 裁剪右边界。
        y2: 裁剪下边界。

    Returns:
        合法化后的 `(left, top, right, bottom)` 裁剪框。
    """
    left = 0 if x1 is None else max(0, int(x1))
    top = 0 if y1 is None else max(0, int(y1))
    right = width if x2 is None else min(width, int(x2))
    bottom = height if y2 is None else min(height, int(y2))
    if right <= left or bottom <= top:
        raise CaptureError(f"invalid crop box: {(left, top, right, bottom)}")
    return left, top, right, bottom


def _crop_bgra(width: int, height: int, stride: int, bgra_bytes: bytes, crop_box: tuple[int, int, int, int]) -> tuple[int, int, bytes]:
    """从 BGRA 原始字节中裁剪指定区域。

    Args:
        width: 原图宽度。
        height: 原图高度。
        stride: 每行字节跨度。
        bgra_bytes: 原始 BGRA 字节流。
        crop_box: 裁剪区域。

    Returns:
        裁剪后的宽度、高度和 BGRA 字节流。
    """
    left, top, right, bottom = crop_box
    cropped_width = right - left
    cropped_height = bottom - top
    row_size = cropped_width * 4
    rows: list[bytes] = []
    for y in range(top, bottom):
        start = y * stride + left * 4
        rows.append(bgra_bytes[start : start + row_size])
    return cropped_width, cropped_height, b"".join(rows)


def _write_bmp(path: Path, width: int, height: int, bgra_bytes: bytes) -> None:
    """将 BGRA 字节写入 BMP 文件。

    Args:
        path: 输出 BMP 路径。
        width: 图像宽度。
        height: 图像高度。
        bgra_bytes: 原始 BGRA 字节流。
    """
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
            start = row * pixel_bytes
            file.write(bgra_bytes[start : start + pixel_bytes])


def capture_window(
    *,
    hwnd: int | str,
    mode: str | None = None,
    x1: int | None = None,
    y1: int | None = None,
    x2: int | None = None,
    y2: int | None = None,
    timeout_ms: int = 2000,
    client_area_only: bool = False,
    dll_path: str | Path | None = None,
) -> CaptureFrame:
    """截图窗口到内存。

    Args:
        hwnd: 目标窗口句柄。
        mode: 截图模式，留空时按回退优先级自动尝试。
        x1: 裁剪左边界，基于截图结果坐标系。
        y1: 裁剪上边界，基于截图结果坐标系。
        x2: 裁剪右边界，基于截图结果坐标系。
        y2: 裁剪下边界，基于截图结果坐标系。
        timeout_ms: 单次截图超时，单位毫秒。
        client_area_only: 是否只截取客户区。
        dll_path: 可选的 ds.dll 路径。

    Returns:
        裁剪后的内存截图结果对象。
    """
    enable_per_monitor_dpi_awareness()
    native = _load_native(dll_path)
    input_hwnd = normalize_hwnd(hwnd)
    capture_hwnd = resolve_capture_hwnd(input_hwnd)
    bounds = get_window_bounds(capture_hwnd, client_area_only=client_area_only)

    if mode:
        if mode not in MODE_MAP:
            raise CaptureError(f"unsupported mode: {mode}")
        modes = [mode]
    else:
        modes = list(DEFAULT_MODE_PRIORITY)

    last_error = "all capture modes failed"
    for mode_name in modes:
        options = _DsCaptureOptions(
            timeout_ms=max(int(timeout_ms), 100),
            mode=MODE_MAP[mode_name],
            client_area_only=1 if client_area_only else 0,
        )
        native_frame = _DsCaptureFrame()
        started_at = time.perf_counter()
        result = native.ds_capture_window(capture_hwnd, ctypes.byref(options), ctypes.byref(native_frame))
        elapsed_ms = (time.perf_counter() - started_at) * 1000
        if result != 0:
            last_error = _read_last_error(native) or f"{mode_name} failed, code={result}"
            continue

        try:
            total = native_frame.stride * native_frame.height
            raw = ctypes.string_at(native_frame.data, total)
            is_blank, blank_reason = _is_blank_frame(native_frame.width, native_frame.height, native_frame.stride, raw)
            if is_blank:
                last_error = f"{mode_name} blank_frame_detected {blank_reason}"
                continue

            crop_box = _normalize_crop_box(native_frame.width, native_frame.height, x1, y1, x2, y2)
            cropped_width, cropped_height, cropped_bytes = _crop_bgra(
                native_frame.width,
                native_frame.height,
                native_frame.stride,
                raw,
                crop_box,
            )
            return CaptureFrame(
                hwnd=input_hwnd,
                capture_hwnd=capture_hwnd,
                requested_mode=mode,
                used_mode=mode_name,
                backend=BACKEND_MAP.get(native_frame.backend, "unknown"),
                width=cropped_width,
                height=cropped_height,
                elapsed_ms=elapsed_ms,
                bounds=bounds,
                crop_box=crop_box,
                bgra_bytes=cropped_bytes,
            )
        finally:
            native.ds_free_frame(ctypes.byref(native_frame))

    raise CaptureError(last_error)


def capture_window_to_bmp(
    *,
    hwnd: int | str,
    mode: str | None = None,
    x1: int | None = None,
    y1: int | None = None,
    x2: int | None = None,
    y2: int | None = None,
    timeout_ms: int = 2000,
    client_area_only: bool = False,
    output_path: str | Path | None = None,
    dll_path: str | Path | None = None,
) -> CaptureResult:
    """截图窗口并保存为 BMP 文件。

    Args:
        hwnd: 目标窗口句柄。
        mode: 截图模式，留空时自动回退。
        x1: 裁剪左边界。
        y1: 裁剪上边界。
        x2: 裁剪右边界。
        y2: 裁剪下边界。
        timeout_ms: 单次截图超时，单位毫秒。
        client_area_only: 是否只截取客户区。
        output_path: 输出 BMP 路径；为空时自动生成到 `temp` 目录。
        dll_path: 可选的 ds.dll 路径。

    Returns:
        包含输出路径的截图结果对象。
    """
    frame = capture_window(
        hwnd=hwnd,
        mode=mode,
        x1=x1,
        y1=y1,
        x2=x2,
        y2=y2,
        timeout_ms=timeout_ms,
        client_area_only=client_area_only,
        dll_path=dll_path,
    )
    target_path = (
        Path(output_path).expanduser().resolve()
        if output_path
        else Path(__file__).resolve().parents[2]
        / "temp"
        / f"capture_hwnd_{frame.capture_hwnd}_{frame.used_mode}_{frame.crop_box[0]}_{frame.crop_box[1]}_{frame.crop_box[2]}_{frame.crop_box[3]}.bmp"
    )
    _write_bmp(target_path, frame.width, frame.height, frame.bgra_bytes)
    return CaptureResult(
        hwnd=frame.hwnd,
        capture_hwnd=frame.capture_hwnd,
        requested_mode=frame.requested_mode,
        used_mode=frame.used_mode,
        backend=frame.backend,
        width=frame.width,
        height=frame.height,
        elapsed_ms=frame.elapsed_ms,
        bounds=frame.bounds,
        crop_box=frame.crop_box,
        output_path=target_path,
    )


def build_arg_parser() -> argparse.ArgumentParser:
    """构建截图命令行参数解析器。

    Returns:
        已配置好的命令行解析器。
    """
    parser = argparse.ArgumentParser(description="Capture a window to BMP with ds.dll")
    parser.add_argument("--hwnd", required=True, help="window handle, supports decimal or hex")
    parser.add_argument("--mode", "--model", dest="mode", default=None, help="capture mode, empty means fallback")
    parser.add_argument("--x1", type=int, default=None, help="crop left, relative to captured image")
    parser.add_argument("--y1", type=int, default=None, help="crop top, relative to captured image")
    parser.add_argument("--x2", type=int, default=None, help="crop right, relative to captured image")
    parser.add_argument("--y2", type=int, default=None, help="crop bottom, relative to captured image")
    parser.add_argument("--timeout-ms", type=int, default=2000, help="capture timeout in milliseconds")
    parser.add_argument("--client-area-only", action="store_true", help="capture client area only")
    parser.add_argument("--output", default=None, help="output bmp path")
    return parser


def main() -> None:
    """截图命令行入口。

    负责解析参数、执行截图并输出文本结果。
    """
    parser = build_arg_parser()
    args = parser.parse_args()
    result = capture_window_to_bmp(
        hwnd=args.hwnd,
        mode=args.mode,
        x1=args.x1,
        y1=args.y1,
        x2=args.x2,
        y2=args.y2,
        timeout_ms=args.timeout_ms,
        client_area_only=args.client_area_only,
        output_path=args.output,
    )
    print("capture_ok=True")
    print(f"input_hwnd={result.hwnd}")
    print(f"capture_hwnd={result.capture_hwnd}")
    print(f"mode={result.used_mode}")
    print(f"backend={result.backend}")
    print(f"window_bounds=({result.bounds.left},{result.bounds.top},{result.bounds.right},{result.bounds.bottom})")
    print(f"crop_box={result.crop_box}")
    print(f"width={result.width}")
    print(f"height={result.height}")
    print(f"elapsed_ms={result.elapsed_ms:.1f}")
    print(f"output={result.output_path}")


if __name__ == "__main__":
    main()
