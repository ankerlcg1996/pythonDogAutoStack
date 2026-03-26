#include "shared_mem.h"
#include "config.h"

shared_mem_writer g_shmem;
std::wstring g_shmem_name;

void shared_mem_writer::close() {
    if (view) UnmapViewOfFile(view);
    if (handle) CloseHandle(handle);
    view = nullptr;
    handle = nullptr;
    current_size = 0;
}

bool shared_mem_writer::open(const std::wstring& name, size_t size) {
    if (handle && current_size == size) return true;
    close();
    handle = CreateFileMappingW(INVALID_HANDLE_VALUE, nullptr, PAGE_READWRITE, 0, static_cast<DWORD>(size), name.c_str());
    if (!handle) return false;
    view = MapViewOfFile(handle, FILE_MAP_ALL_ACCESS, 0, 0, size);
    current_size = size;
    return view != nullptr;
}

void init_shared_mem(HWND hwnd) {
    wchar_t buffer[MAX_PATH];
    swprintf_s(buffer, L"Global\\ds_shared_%p", hwnd);
    g_shmem_name = buffer;
}

void copy_to_shared_mem(const uint8_t* src, uint32_t width, uint32_t height, uint32_t pitch) {
    size_t total_size = sizeof(FrameInfo) + static_cast<size_t>(width) * height * 4;
    if (g_shmem.open(g_shmem_name, total_size)) {
        FrameInfo* info = g_shmem.data<FrameInfo>();
        info->hwnd = reinterpret_cast<uint64_t>(g_target_hwnd);
        info->width = width;
        info->height = height;
        info->time = GetTickCount();
        info->frame_id++;
        
        uint8_t* dst = g_shmem.data<uint8_t>() + sizeof(FrameInfo);
        uint32_t dst_pitch = width * 4;
        for (uint32_t y = 0; y < height; ++y) {
            memcpy(dst + y * dst_pitch, src + y * pitch, dst_pitch);
        }
    }
}
