# GEMINI.md - Project Context

## Project Overview
`ds` (dogstack) is a high-performance native Windows screenshot library designed as a backend for `pythonDogStackAuto`. It provides explicit control over window capture strategies, favoring predictability over automatic fallbacks.

### Key Technologies
- **C++20**: Primary implementation language.
- **WinRT / Windows.Graphics.Capture**: Modern, high-performance capture backend.
- **DirectX 11**: Used for processing frames from the WinRT capture engine.
- **GDI (PrintWindow / BitBlt)**: Legacy backends for compatibility with older windows or specific capture requirements.
- **Universal Hook Capture**: OBS-style injection capture that hooks DirectX (DX9/DX11) to capture hardware-accelerated windows without being affected by occlusion.
- **CMake**: Build system for the C++ components.
- **OP (Operator & Open)**: A comprehensive Windows automation library vendored in `op-master/`, providing OCR, input simulation, and advanced image processing.

## Architecture & Structure
The project consists of two main components for the Hook mode:
- `ds.dll`: The main library that performs DLL injection and reads frame data from shared memory.
- `ds_hook.dll`: The injection component that uses **Kiero** to hook DirectX (DX9/DX11) and write textures to shared memory.
- `op-master/`: Vendored `libop` source, used for Kiero and other automation primitives.

### Capture Backends
1. **Windows.Graphics.Capture (WGC)**: Modern, hardware-accelerated.
2. **PrintWindow**: Uses the `PrintWindow` API, often effective for background capture.
3. **BitBlt**: Standard GDI capture.
4. **Universal Hook Capture (Hook)**: Injects `ds_hook.dll` into target process. Supports DX9/DX11. 无视遮挡，支持硬件加速程序。

### Universal Hook Capture Flow
1. `ds.dll` identifies the target window's PID.
2. `ds.dll` injects `ds_hook.dll` into the target process via `CreateRemoteThread`.
3. `ds_hook.dll` hooks `IDXGISwapChain::Present` (DX11) or `IDirect3DDevice9::EndScene` (DX9).
4. `ds_hook.dll` copies GPU textures to a named shared memory region (`Global\ds_shared_<HWND>`).
5. `ds.dll` reads the pixels directly from the shared memory.

## Building and Running

### Requirements
- Visual Studio 2022 (with C++ and WinRT/Windows SDK).
- CMake 3.21+.

### Build Commands
The project provides a helper script for building on Windows:
```powershell
powershell -ExecutionPolicy Bypass -File .\build_ds.ps1
```

Alternatively, manual CMake commands:
```bash
cmake -S . -B build -A x64
cmake --build build --config Release
```

### Testing
To test capture for a specific window:
```bash
.\build\Release\test_capture.exe <HWND> <output_path.bmp> [mode]
```
Modes: `1` (WGC), `2` (PrintWindow), `3` (BitBlt), `9` (Hook).

## Development Conventions
- **Explicit Backends**: Do not implement auto-fallback in the C++ layer; let the Python caller decide based on success/failure.
- **Memory Management**: Frames are allocated with `new[]` in C++ and MUST be freed by the caller using `ds_free_frame`.
- **Error Handling**: Use `ds_get_last_error` to retrieve the thread-local error message if a capture function returns a non-zero code.
- **API Stability**: Maintain the `extern "C"` interface to ensure compatibility with `ctypes` bindings in the parent `pythonDogStackAuto` project.
