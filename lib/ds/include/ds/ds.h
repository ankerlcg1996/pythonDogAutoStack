#pragma once

#include <Windows.h>
#include <stdint.h>

#ifdef DS_EXPORTS
#define DS_API __declspec(dllexport)
#else
#define DS_API __declspec(dllimport)
#endif

namespace dogstack {

enum class backend_type : int32_t {
    unknown = 0,
    windows_graphics_capture = 1,
    print_window_renderfullcontent = 2,
    print_window_basic = 3,
    print_window_client_only = 4,
    bitblt_window_dc_captureblt = 5,
    bitblt_window_dc = 6,
    bitblt_client_dc_captureblt = 7,
    bitblt_client_dc = 8,
    desktop_duplication_window_region = 9,
    hook = 10,
};

enum class capture_mode : int32_t {
    windows_graphics_capture = 1,
    print_window_renderfullcontent = 2,
    print_window_basic = 3,
    print_window_client_only = 4,
    bitblt_window_dc_captureblt = 5,
    bitblt_window_dc = 6,
    bitblt_client_dc_captureblt = 7,
    bitblt_client_dc = 8,
    desktop_duplication_window_region = 9,
    hook = 10,
};

class ds;

}  // namespace dogstack

extern "C" {

struct ds_capture_options {
    int32_t timeout_ms;
    int32_t mode;
    int32_t client_area_only;
};

struct ds_capture_frame {
    uint8_t* data;
    int32_t width;
    int32_t height;
    int32_t stride;
    int32_t channels;
    int32_t backend;
};

DS_API int32_t ds_capture_window(uint64_t hwnd_value, const ds_capture_options* options, ds_capture_frame* out_frame);
DS_API void ds_free_frame(ds_capture_frame* frame);
DS_API int32_t ds_get_last_error(char* buffer, int32_t buffer_size);

// 键盘操作：state: 1 按下, 0 弹起, 2 点击 (按下+弹起)
DS_API int32_t ds_send_key(uint64_t hwnd_value, int32_t vk_code, int32_t state);

// 鼠标点击：button: 0 左键, 1 右键, 2 中键; state: 1 按下, 0 弹起, 2 点击
DS_API int32_t ds_mouse_click(uint64_t hwnd_value, int32_t x, int32_t y, int32_t button, int32_t state);

// 鼠标移动
DS_API int32_t ds_mouse_move(uint64_t hwnd_value, int32_t x, int32_t y);

// --- 驱动级 API ---
DS_API int32_t ds_kernel_read_memory(uint32_t pid, uint64_t address, void* buffer, uint32_t size);
DS_API int32_t ds_kernel_hide_process(uint32_t pid);

// --- 自动化增强 API ---
DS_API int32_t ds_set_file_override(uint64_t hwnd_value, const wchar_t* path);

// --- 内存搜索 API (CE 样式) ---
typedef int32_t scan_handle;
DS_API scan_handle ds_mem_start_scan(uint32_t pid, int32_t value_type);
DS_API int32_t ds_mem_next_scan(scan_handle handle, int32_t compare_type, double value);
DS_API int32_t ds_mem_get_results_count(scan_handle handle);
DS_API int32_t ds_mem_copy_results(scan_handle handle, uint64_t* out_addresses, int32_t max_count);
DS_API void ds_mem_close_scan(scan_handle handle);

}
