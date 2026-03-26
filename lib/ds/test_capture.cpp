#include "include/ds/ds.h"

#include <Windows.h>

#include <fstream>
#include <iostream>
#include <string>
#include <vector>

namespace {

bool write_bmp(const std::wstring& path, const ds_capture_frame& frame) {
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

int wmain(int argc, wchar_t* argv[]) {
    if (argc < 3) {
        std::wcerr << L"usage: test_capture <hwnd> <output.bmp> [mode]\n";
        return 2;
    }

    const uint64_t hwnd_value =8917024;
    ds_capture_options options{};
    options.timeout_ms = 2000;
    options.mode = 9;
    options.client_area_only = 0;

    ds_capture_frame frame{};
    const int32_t code = ds_capture_window(hwnd_value, &options, &frame);
    if (code != 0) {
        char buffer[1024]{};
        ds_get_last_error(buffer, sizeof(buffer));
        std::cerr << "capture failed: " << buffer << "\n";
        return 1;
    }

    const bool ok = write_bmp(argv[2], frame);
    std::wcout << L"capture_ok=" << (ok ? L"true" : L"false") << L"\n";
    std::wcout << L"width=" << frame.width << L"\n";
    std::wcout << L"height=" << frame.height << L"\n";
    std::wcout << L"stride=" << frame.stride << L"\n";
    std::wcout << L"backend=" << frame.backend << L"\n";
    ds_free_frame(&frame);
    return ok ? 0 : 3;
}
