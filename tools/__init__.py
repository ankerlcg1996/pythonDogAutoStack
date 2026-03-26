try:
    from tools.action import ActionExecutionResult, ActionTool, click_at, double_click_at, drag_to, focus_window, move_mouse_to, right_click_at, scroll
except Exception:  # pragma: no cover - optional dependency surface
    ActionExecutionResult = None
    ActionTool = None
    click_at = None
    double_click_at = None
    drag_to = None
    focus_window = None
    move_mouse_to = None
    right_click_at = None
    scroll = None

try:
    from tools.assertion import AssertionCheckResult, AssertionTool
except Exception:  # pragma: no cover - optional dependency surface
    AssertionCheckResult = None
    AssertionTool = None

try:
    from tools.browser import BrowserLaunchConfig, DrissionPageBrowserTool
except Exception:  # pragma: no cover - optional dependency surface
    BrowserLaunchConfig = None
    DrissionPageBrowserTool = None

try:
    from tools.captcha import CaptchaResult, DDDDOCRTool, SlideMatchResult, classify_captcha, classify_captcha_file, classify_captcha_window, match_slide_captcha
except Exception:  # pragma: no cover - optional dependency surface
    CaptchaResult = None
    DDDDOCRTool = None
    SlideMatchResult = None
    classify_captcha = None
    classify_captcha_file = None
    classify_captcha_window = None
    match_slide_captcha = None

try:
    from tools.cache import OCRRegionCache, RegionCache, TemplateSearchCache, ToolCache
except Exception:  # pragma: no cover - optional dependency surface
    OCRRegionCache = None
    RegionCache = None
    TemplateSearchCache = None
    ToolCache = None

try:
    from tools.clipboard import ClipboardTool
except Exception:  # pragma: no cover - optional dependency surface
    ClipboardTool = None

try:
    from tools.config import ConfigTool
except Exception:  # pragma: no cover - optional dependency surface
    ConfigTool = None

try:
    from tools.evidence import EvidenceTool
except Exception:  # pragma: no cover - optional dependency surface
    EvidenceTool = None

try:
    from tools.image import CaptureError, CaptureResult, WindowBounds, capture_window_to_bmp
except Exception:  # pragma: no cover - optional dependency surface
    CaptureError = None
    CaptureResult = None
    WindowBounds = None
    capture_window_to_bmp = None

try:
    from tools.input import InputActionResult, InputTool, hotkey, input_text, key_down, key_up, press_key, send_text
except Exception:  # pragma: no cover - optional dependency surface
    InputActionResult = None
    InputTool = None
    hotkey = None
    input_text = None
    key_down = None
    key_up = None
    press_key = None
    send_text = None

try:
    from tools.logger import LoggerTool
except Exception:  # pragma: no cover - optional dependency surface
    LoggerTool = None

try:
    from tools.matcher import MatchCandidate, MatcherTool
except Exception:  # pragma: no cover - optional dependency surface
    MatchCandidate = None
    MatcherTool = None

try:
    from tools.ocr import OCRBox, OCRSearchResult, OCRTextMatch, RapidOCRTool, find_str, find_strAry
except Exception:  # pragma: no cover - optional dependency surface
    OCRBox = None
    OCRSearchResult = None
    OCRTextMatch = None
    RapidOCRTool = None
    find_str = None
    find_strAry = None

try:
    from tools.process import ProcessInfo, ProcessLaunchResult, ProcessTool
except Exception:  # pragma: no cover - optional dependency surface
    ProcessInfo = None
    ProcessLaunchResult = None
    ProcessTool = None

try:
    from tools.recorder import RecordedEvent, RecorderSession, RecorderTool
except Exception:  # pragma: no cover - optional dependency surface
    RecordedEvent = None
    RecorderSession = None
    RecorderTool = None

try:
    from tools.resolution import ResolutionInfo, ResolutionTool
except Exception:  # pragma: no cover - optional dependency surface
    ResolutionInfo = None
    ResolutionTool = None

try:
    from tools.task import TaskSnapshot, TaskTool
except Exception:  # pragma: no cover - optional dependency surface
    TaskSnapshot = None
    TaskTool = None

try:
    from tools.uia import UIAutomationTool
except Exception:  # pragma: no cover - optional dependency surface
    UIAutomationTool = None
    UIAControlInfo = None
else:
    from tools.uia import UIAControlInfo

try:
    from tools.vision import AirCVMatcher, OpenCVMatcher
except Exception:  # pragma: no cover - optional dependency surface
    AirCVMatcher = None
    OpenCVMatcher = None

try:
    from tools.waiter import WaitResult, WaiterTool
except Exception:  # pragma: no cover - optional dependency surface
    WaitResult = None
    WaiterTool = None

try:
    from tools.window import (
        WindowInfo,
        WindowRect,
        WindowTool,
        enum_windows,
        enum_windows_by_pid,
        find_hwnd,
        find_window_by_control_id,
        find_windows,
        get_window_rect,
        get_window_style,
        get_window_value,
        is_window_visible,
        mark_window_position,
        maximize_window,
        minimize_window,
        restore_window,
        set_topmost,
        set_window_style,
        set_window_value,
        unset_topmost,
    )
except Exception:  # pragma: no cover - optional dependency surface
    WindowInfo = None
    WindowRect = None
    WindowTool = None
    enum_windows = None
    enum_windows_by_pid = None
    find_hwnd = None
    find_window_by_control_id = None
    find_windows = None
    get_window_rect = None
    get_window_style = None
    get_window_value = None
    is_window_visible = None
    mark_window_position = None
    maximize_window = None
    minimize_window = None
    restore_window = None
    set_topmost = None
    set_window_style = None
    set_window_value = None
    unset_topmost = None

__all__ = [
    "__version__",
    "AirCVMatcher",
    "ActionExecutionResult",
    "ActionTool",
    "AssertionCheckResult",
    "AssertionTool",
    "BrowserLaunchConfig",
    "CaptchaResult",
    "ClipboardTool",
    "ConfigTool",
    "CaptureError",
    "CaptureResult",
    "DDDDOCRTool",
    "DrissionPageBrowserTool",
    "EvidenceTool",
    "InputActionResult",
    "InputTool",
    "LoggerTool",
    "MatchCandidate",
    "MatcherTool",
    "OCRBox",
    "OCRRegionCache",
    "OCRSearchResult",
    "OCRTextMatch",
    "OpenCVMatcher",
    "ProcessInfo",
    "ProcessLaunchResult",
    "ProcessTool",
    "RapidOCRTool",
    "RecordedEvent",
    "RecorderSession",
    "RecorderTool",
    "RegionCache",
    "ResolutionInfo",
    "ResolutionTool",
    "SlideMatchResult",
    "TaskSnapshot",
    "TaskTool",
    "TemplateSearchCache",
    "ToolCache",
    "UIAControlInfo",
    "UIAutomationTool",
    "WaitResult",
    "WaiterTool",
    "WindowInfo",
    "WindowRect",
    "WindowTool",
    "WindowBounds",
    "capture_window_to_bmp",
    "classify_captcha",
    "classify_captcha_file",
    "classify_captcha_window",
    "click_at",
    "double_click_at",
    "drag_to",
    "enum_windows",
    "enum_windows_by_pid",
    "find_hwnd",
    "find_str",
    "find_strAry",
    "find_window_by_control_id",
    "find_windows",
    "get_window_rect",
    "get_window_style",
    "get_window_value",
    "hotkey",
    "input_text",
    "is_window_visible",
    "key_down",
    "key_up",
    "mark_window_position",
    "maximize_window",
    "minimize_window",
    "move_mouse_to",
    "match_slide_captcha",
    "press_key",
    "focus_window",
    "right_click_at",
    "restore_window",
    "scroll",
    "send_text",
    "set_topmost",
    "set_window_style",
    "set_window_value",
    "unset_topmost",
]

__version__ = "0.1.0"
