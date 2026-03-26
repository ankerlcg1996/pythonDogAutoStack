from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from tools.image.capture import CaptureError
from tools.ocr import OCRSearchResult, build_ocr_result_summary_lines, find_str, find_strAry


HWND = 8917024
TARGET_TEXT = "结束游戏"
CAPTURE_MODE: str | None = None
X1: int | None = None
Y1: int | None = None
X2: int | None = None
Y2: int | None = None
SIMILARITY = 0.6
TIMEOUT_MS = 3000
INTERVAL_MS = 200
CLIENT_AREA_ONLY = False
OUTPUT_DIR = PROJECT_ROOT / "temp"

RESIZE_SCALES = [1.0, 0.9, 0.8, 0.7, 0.6, 0.5, 0.4, 0.3, 0.2, 0.1]
CASE_NAME = "原图缩放测速"


def _scale_tag(resize_scale: float) -> str:
    return str(resize_scale).replace(".", "_")


def _print_result(prefix: str, resize_scale: float, result: OCRSearchResult) -> None:
    print(f"测试项目={prefix}")
    print(f"测试方案={CASE_NAME}")
    print(f"OCR缩放比例={resize_scale:.1f}")
    for line in build_ocr_result_summary_lines(result):
        print(line)
    if not result.success:
        print(f"失败原因={result.reason}")
    print("-" * 60)


def _print_speed_summary(results: list[tuple[str, float, OCRSearchResult]]) -> None:
    print("测速汇总开始")
    for method_name in ("find_str", "find_strAry"):
        method_results = [item for item in results if item[0] == method_name]
        method_results.sort(key=lambda item: item[1], reverse=True)
        print(f"方法={method_name}")
        for _, resize_scale, result in method_results:
            print(
                f"缩放比例={resize_scale:.1f} | 耗时毫秒={result.elapsed_ms:.1f} | "
                f"命中={result.success} | OCR结果数量={len(result.all_results)} | 命中数量={len(result.matches)}"
            )
    print("测速汇总结束")
    print("=" * 60)


def _run_find_str(resize_scale: float) -> OCRSearchResult:
    output_path = OUTPUT_DIR / f"ocr_find_str_scale_{_scale_tag(resize_scale)}.png"
    return find_str(
        hwnd=HWND,
        target_text=TARGET_TEXT,
        mode=CAPTURE_MODE,
        x1=X1,
        y1=Y1,
        x2=X2,
        y2=Y2,
        similarity=SIMILARITY,
        resize_scale=resize_scale,
        binary_mode=None,
        timeout_ms=TIMEOUT_MS,
        interval_ms=INTERVAL_MS,
        client_area_only=CLIENT_AREA_ONLY,
        out_result_iamge=output_path,
    )


def _run_find_str_ary(resize_scale: float) -> OCRSearchResult:
    output_path = OUTPUT_DIR / f"ocr_find_strAry_all_scale_{_scale_tag(resize_scale)}.png"
    return find_strAry(
        hwnd=HWND,
        target_texts=None,
        mode=CAPTURE_MODE,
        x1=X1,
        y1=Y1,
        x2=X2,
        y2=Y2,
        similarity=SIMILARITY,
        resize_scale=resize_scale,
        binary_mode=None,
        timeout_ms=TIMEOUT_MS,
        interval_ms=INTERVAL_MS,
        client_area_only=CLIENT_AREA_ONLY,
        out_result_iamge=output_path,
    )


def run_cases() -> list[tuple[str, float, OCRSearchResult]]:
    results: list[tuple[str, float, OCRSearchResult]] = []
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    for resize_scale in RESIZE_SCALES:
        results.append(("find_str", resize_scale, _run_find_str(resize_scale)))
        results.append(("find_strAry", resize_scale, _run_find_str_ary(resize_scale)))
    return results


def test_ocr_find_hardcoded() -> None:
    results = run_cases()
    find_str_results = [item for item in results if item[0] == "find_str"]
    find_str_ary_results = [item for item in results if item[0] == "find_strAry"]
    assert any(result.success for _, _, result in find_str_results), "find_str 所有缩放比例均未命中目标文本"
    assert all(result.success for _, _, result in find_str_ary_results), "find_strAry 存在缩放比例未返回 OCR 结果"


def main() -> int:
    try:
        results = run_cases()
    except CaptureError as exc:
        print("执行成功=False")
        print(f"错误={exc}")
        return 1
    except Exception as exc:
        print("执行成功=False")
        print(f"错误={type(exc).__name__}:{exc}")
        return 1

    for method_name, resize_scale, result in results:
        _print_result(method_name, resize_scale, result)
    _print_speed_summary(results)

    find_str_results = [item for item in results if item[0] == "find_str"]
    find_str_ary_results = [item for item in results if item[0] == "find_strAry"]
    if not any(result.success for _, _, result in find_str_results):
        return 1
    if not all(result.success for _, _, result in find_str_ary_results):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
