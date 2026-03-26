from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from tools.image import CaptureError, ImageMatchResult, build_result_summary_lines, find_image_in_window


HWND = 8917024  # 也可以写成 "0x4f0f18"
IMAGE_PATH = Path(__file__).resolve().parent / "image" / "img.png"
CAPTURE_MODE: str | None = None  # None 时自动回退截图模式
SEARCH_MODE = "multi_resolution"  # multi_resolution / same_resolution
X1: int | None = None
Y1: int | None = None
X2: int | None = None
Y2: int | None = None
SIMILARITY = 0.7
MIN_SCALE = 1.0 / 3.0
MAX_SCALE = 3.0
SCALE_STEP = 0.1
TIMEOUT_MS = 3000
INTERVAL_MS = 200
CLIENT_AREA_ONLY = False
OUT_RESULT_IMAGE: Path | None = Path(__file__).resolve().parent.parent / "temp" / "RESULT.png"


def run_match() -> ImageMatchResult:
    if not IMAGE_PATH.exists():
        raise FileNotFoundError(f"模板图片不存在:{IMAGE_PATH}")
    return find_image_in_window(
        hwnd=HWND,
        template_path=IMAGE_PATH,
        mode=CAPTURE_MODE,
        search_mode=SEARCH_MODE,
        x1=X1,
        y1=Y1,
        x2=X2,
        y2=Y2,
        similarity=SIMILARITY,
        min_scale=MIN_SCALE,
        max_scale=MAX_SCALE,
        scale_step=SCALE_STEP,
        timeout_ms=TIMEOUT_MS,
        interval_ms=INTERVAL_MS,
        client_area_only=CLIENT_AREA_ONLY,
        out_result_iamge=OUT_RESULT_IMAGE,
    )


def test_aircv_match_hardcoded() -> None:
    result = run_match()
    assert result.success, result.reason


def main() -> int:
    try:
        result = run_match()
    except FileNotFoundError as exc:
        print("匹配成功=False")
        print(f"错误={exc}")
        return 2
    except CaptureError as exc:
        print("匹配成功=False")
        print(f"错误={exc}")
        return 1
    except Exception as exc:
        print("匹配成功=False")
        print(f"错误={type(exc).__name__}:{exc}")
        return 1

    for line in build_result_summary_lines(result):
        print(line)
    if not result.success:
        print(f"失败原因={result.reason}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
