#include "../lib/ds/include/ds/ds.h"

#include <Windows.h>

#include <filesystem>
#include <fstream>
#include <iostream>
#include <string>

namespace {

constexpr uint64_t kTestHwnd = bitblt;
constexpr int32_t kCaptureMode = static_cast<int32_t>(dogstack::capture_mode::print_window);
constexpr int32_t kTimeoutMs = 2000;
constexpr bool kClientAreaOnly = false;
constexpr wchar_t kOutputDir[] = LR"(D:\pythonProject\pythonDogStackAuto\temp)";

std::wstring capture_mode_name(int32_t mode) {
    switch (static_cast<dogstack::capture_mode>(mode)) {
        case dogstack::capture_mode::windows_graphics_capture:
            return L"wgc";
        case dogstack::capture_mode::print_window:
            return L"print_window";
        case dogstack::capture_mode::bitblt:
            return L"bitblt";
        default:
            return L"unknown";
    }
}

bool write_bmp(const std::filesystem::path& path, const ds_capture_frame& frame) {
    if (frame.data == nullptr || frame.width <= 0 || frame.height <= 0 || frame.channels != 4) {
        return false;
    }

    const uint32_t pixel_bytes = static_cast<uint32_t>(frame.width * 4);
    const uint32_t image_size = pixel_bytes * static_cast<uint32_t>(frame.height);
    const uint32_t file_size = 14 + 40 + image_size;

    BITMAPFILEHEADER file_header{};
    file_header.bfType = 0x4D42;
    file_header.bfOffBits = sizeof(BITMAPFILEHEADER) + sizeof(BITMAPINFOHEADER);
    file_header.bfSize = file_size;

    BITMAPINFOHEADER info_header{};
    info_header.biSize = sizeof(BITMAPINFOHEADER);
    info_header.biWidth = frame.width;
    info_header.biHeight = frame.height;
    info_header.biPlanes = 1;
    info_header.biBitCount = 32;
    info_header.biCompression = BI_RGB;
    info_header.biSizeImage = image_size;

    std::ofstream out(path, std::ios::binary);
    if (!out.is_open()) {
        return false;
    }

    out.write(reinterpret_cast<const char*>(&file_header), sizeof(file_header));
    out.write(reinterpret_cast<const char*>(&info_header), sizeof(info_header));
    for (int row = frame.height - 1; row >= 0; --row) {
        const auto* src = frame.data + static_cast<size_t>(row) * frame.stride;
        out.write(reinterpret_cast<const char*>(src), pixel_bytes);
    }
    return out.good();
}

}  // namespace

int wmain() {
    const std::filesystem::path temp_dir = kOutputDir;
    std::filesystem::create_directories(temp_dir);

    const std::wstring mode_name = capture_mode_name(kCaptureMode);
    const auto output_path = temp_dir / (L"ds_capture_hwnd_" + std::to_wstring(kTestHwnd) + L"_" + mode_name + L".bmp");

    ds_capture_options options{};
    options.timeout_ms = kTimeoutMs;
    options.mode = kCaptureMode;
    options.client_area_only = kClientAreaOnly ? 1 : 0;

    ds_capture_frame frame{};
    const int32_t code = ds_capture_window(kTestHwnd, &options, &frame);
    if (code != 0) {
        char buffer[1024]{};
        ds_get_last_error(buffer, sizeof(buffer));
        std::cerr << "capture failed: " << buffer << "\n";
        return 1;
    }

    const bool ok = write_bmp(output_path, frame);
    std::wcout << L"capture_ok=" << (ok ? L"true" : L"false") << L"\n";
    std::wcout << L"hwnd=" << kTestHwnd << L"\n";
    std::wcout << L"mode=" << mode_name << L"\n";
    std::wcout << L"width=" << frame.width << L"\n";
    std::wcout << L"height=" << frame.height << L"\n";
    std::wcout << L"output=" << output_path << L"\n";
    ds_free_frame(&frame);
    return ok ? 0 : 3;
}
