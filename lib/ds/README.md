# ds (dogstack)

`ds` is a native Windows screenshot library for `pythonDogStackAuto`.

## Target

- Input: `HWND`
- Output: `BGRA` raw frame buffer
- Capture modes are explicit and selected by the caller
- Available modes: `Windows.Graphics.Capture`, `PrintWindow`, `BitBlt`

## Why This Design

This follows the same practical direction as OBS window capture on modern Windows:

1. Expose each backend as an explicit mode instead of hiding backend choice in auto fallback.
2. Keep the API flat so Python can bind through `ctypes` without extra compile steps.
3. Allow workflow code to choose stable or aggressive capture strategy per window/process.

## Build

Requirements:

- Visual Studio 2022 with C++ desktop workload
- Windows 10/11 SDK with WinRT capture headers
- `cmake` 3.21+

Build:

```powershell
cd D:\pythonProject\pythonDogStackAuto
cmake -S lib/ds -B lib/ds/build
cmake --build lib/ds/build --config Release
```

Or use the helper script:

```powershell
powershell -ExecutionPolicy Bypass -File D:\pythonProject\pythonDogStackAuto\lib\ds\build_ds.ps1
```

Expected output:

```text
lib/ds/build/Release/ds.dll
```

## Python Usage

```python
from tools.window import DsWindowCapture

capture = DsWindowCapture()
frame = capture.capture(hwnd, mode="print_window")
image = frame.bgr
```

## Notes

- Some protected windows, elevated windows, and exclusive GPU surfaces may still fail.
- The caller should choose the mode explicitly and handle failures per mode.
