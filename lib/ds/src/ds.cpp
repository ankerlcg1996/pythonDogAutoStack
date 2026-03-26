#define DS_EXPORTS

#include "ds/ds.h"

#include <Windows.h>
#include <d3d11.h>
#include <dwmapi.h>
#include <dxgi1_2.h>
#include <windows.graphics.capture.interop.h>
#include <windows.graphics.directx.direct3d11.interop.h>

#include <winrt/Windows.Foundation.h>
#include <winrt/Windows.Graphics.Capture.h>
#include <winrt/Windows.Graphics.DirectX.h>
#include <winrt/Windows.Graphics.DirectX.Direct3D11.h>

#include <tlhelp32.h>

#include <algorithm>
#include <chrono>
#include <condition_variable>
#include <cstring>
#include <memory>
#include <mutex>
#include <sstream>
#include <stdexcept>
#include <string>
#include <vector>

#pragma comment(lib, "d3d11.lib")
#pragma comment(lib, "dxgi.lib")
#pragma comment(lib, "dwmapi.lib")
#pragma comment(lib, "windowsapp.lib")

namespace wf = winrt::Windows::Foundation;
namespace wgc = winrt::Windows::Graphics::Capture;
namespace wgd = winrt::Windows::Graphics::DirectX;
namespace wgd11 = winrt::Windows::Graphics::DirectX::Direct3D11;

namespace {

#pragma pack(push, 1)
struct FrameInfo {
    uint64_t hwnd;
    uint32_t frame_id;
    uint32_t time;
    uint32_t width;
    uint32_t height;
    uint32_t chk;
};
#pragma pack(pop)

class shared_mem {
    HANDLE handle = nullptr;
    void* view = nullptr;

public:
    shared_mem() = default;
    ~shared_mem() {
        if (view) UnmapViewOfFile(view);
        if (handle) CloseHandle(handle);
    }

    bool open(const std::wstring& name) {
        handle = OpenFileMappingW(FILE_MAP_READ, FALSE, name.c_str());
        if (!handle) return false;
        view = MapViewOfFile(handle, FILE_MAP_READ, 0, 0, 0);
        return view != nullptr;
    }

    template <typename T>
    T* data() const {
        return static_cast<T*>(view);
    }
};

thread_local std::string g_last_error;

void set_last_error_message(std::string message) {
    g_last_error = std::move(message);
}

std::string narrow_from_wide(const std::wstring& text) {
    if (text.empty()) {
        return {};
    }
    const int len = WideCharToMultiByte(CP_UTF8, 0, text.c_str(), static_cast<int>(text.size()), nullptr, 0, nullptr, nullptr);
    std::string result(len, '\0');
    WideCharToMultiByte(CP_UTF8, 0, text.c_str(), static_cast<int>(text.size()), result.data(), len, nullptr, nullptr);
    return result;
}

std::string format_win32_error(DWORD code) {
    LPWSTR buffer = nullptr;
    const DWORD flags = FORMAT_MESSAGE_ALLOCATE_BUFFER | FORMAT_MESSAGE_FROM_SYSTEM | FORMAT_MESSAGE_IGNORE_INSERTS;
    const DWORD length = FormatMessageW(flags, nullptr, code, 0, reinterpret_cast<LPWSTR>(&buffer), 0, nullptr);
    std::wstring message = length > 0 && buffer != nullptr ? std::wstring(buffer, length) : L"unknown win32 error";
    if (buffer != nullptr) {
        LocalFree(buffer);
    }
    return narrow_from_wide(message);
}

void check_hresult(HRESULT hr, const char* step) {
    if (FAILED(hr)) {
        std::ostringstream stream;
        stream << step << " failed, hr=0x" << std::hex << static_cast<unsigned long>(hr);
        throw std::runtime_error(stream.str());
    }
}

struct owned_dc {
    HWND hwnd = nullptr;
    HDC dc = nullptr;
    bool client_area_only = false;

    owned_dc(HWND target, bool client_only) : hwnd(target), dc(client_only ? GetDC(target) : GetWindowDC(target)), client_area_only(client_only) {}
    ~owned_dc() {
        if (dc != nullptr) {
            if (client_area_only) {
                ReleaseDC(hwnd, dc);
            } else {
                ReleaseDC(hwnd, dc);
            }
        }
    }
};

struct compatible_dc {
    HDC dc = nullptr;

    explicit compatible_dc(HDC source) : dc(CreateCompatibleDC(source)) {}
    ~compatible_dc() {
        if (dc != nullptr) {
            DeleteDC(dc);
        }
    }
};

struct scoped_bitmap {
    HBITMAP bitmap = nullptr;

    ~scoped_bitmap() {
        if (bitmap != nullptr) {
            DeleteObject(bitmap);
        }
    }
};

struct scoped_select {
    HDC dc = nullptr;
    HGDIOBJ old = nullptr;

    scoped_select(HDC target_dc, HGDIOBJ object) : dc(target_dc), old(SelectObject(target_dc, object)) {}
    ~scoped_select() {
        if (dc != nullptr && old != nullptr) {
            SelectObject(dc, old);
        }
    }
};

class scoped_dpi_awareness_context {
    DPI_AWARENESS_CONTEXT previous_ = nullptr;

public:
    scoped_dpi_awareness_context() {
        previous_ = SetThreadDpiAwarenessContext(DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2);
    }

    ~scoped_dpi_awareness_context() {
        if (previous_ != nullptr) {
            SetThreadDpiAwarenessContext(previous_);
        }
    }
};

RECT get_capture_rect(HWND hwnd, bool client_area_only) {
    RECT rect{};
    if (client_area_only) {
        if (!GetClientRect(hwnd, &rect)) {
            throw std::runtime_error("GetClientRect failed: " + format_win32_error(GetLastError()));
        }
        POINT left_top{rect.left, rect.top};
        POINT right_bottom{rect.right, rect.bottom};
        ClientToScreen(hwnd, &left_top);
        ClientToScreen(hwnd, &right_bottom);
        rect.left = left_top.x;
        rect.top = left_top.y;
        rect.right = right_bottom.x;
        rect.bottom = right_bottom.y;
        return rect;
    }

    HRESULT hr = DwmGetWindowAttribute(hwnd, DWMWA_EXTENDED_FRAME_BOUNDS, &rect, sizeof(rect));
    if (SUCCEEDED(hr) && rect.right > rect.left && rect.bottom > rect.top) {
        return rect;
    }

    if (!GetWindowRect(hwnd, &rect)) {
        throw std::runtime_error("GetWindowRect failed: " + format_win32_error(GetLastError()));
    }
    return rect;
}

void allocate_frame(ds_capture_frame* frame, int32_t width, int32_t height, int32_t backend) {
    const int32_t channels = 4;
    const int32_t stride = width * channels;
    const size_t total = static_cast<size_t>(stride) * static_cast<size_t>(height);
    auto* buffer = new uint8_t[total];
    frame->data = buffer;
    frame->width = width;
    frame->height = height;
    frame->stride = stride;
    frame->channels = channels;
    frame->backend = backend;
}

winrt::com_ptr<ID3D11Device> create_d3d_device() {
    UINT flags = D3D11_CREATE_DEVICE_BGRA_SUPPORT;
#ifndef NDEBUG
    flags |= D3D11_CREATE_DEVICE_DEBUG;
#endif
    constexpr D3D_FEATURE_LEVEL levels[] = {
        D3D_FEATURE_LEVEL_11_1,
        D3D_FEATURE_LEVEL_11_0,
        D3D_FEATURE_LEVEL_10_1,
        D3D_FEATURE_LEVEL_10_0,
    };
    winrt::com_ptr<ID3D11Device> device;
    winrt::com_ptr<ID3D11DeviceContext> context;
    D3D_FEATURE_LEVEL actual_level{};
    const HRESULT hr = D3D11CreateDevice(
        nullptr,
        D3D_DRIVER_TYPE_HARDWARE,
        nullptr,
        flags,
        levels,
        static_cast<UINT>(std::size(levels)),
        D3D11_SDK_VERSION,
        device.put(),
        &actual_level,
        context.put());
    check_hresult(hr, "D3D11CreateDevice");
    return device;
}

winrt::com_ptr<ID3D11Device> create_d3d_device_for_adapter(IDXGIAdapter* adapter) {
    UINT flags = D3D11_CREATE_DEVICE_BGRA_SUPPORT;
#ifndef NDEBUG
    flags |= D3D11_CREATE_DEVICE_DEBUG;
#endif
    constexpr D3D_FEATURE_LEVEL levels[] = {
        D3D_FEATURE_LEVEL_11_1,
        D3D_FEATURE_LEVEL_11_0,
        D3D_FEATURE_LEVEL_10_1,
        D3D_FEATURE_LEVEL_10_0,
    };
    winrt::com_ptr<ID3D11Device> device;
    winrt::com_ptr<ID3D11DeviceContext> context;
    D3D_FEATURE_LEVEL actual_level{};
    const HRESULT hr = D3D11CreateDevice(
        adapter,
        D3D_DRIVER_TYPE_UNKNOWN,
        nullptr,
        flags,
        levels,
        static_cast<UINT>(std::size(levels)),
        D3D11_SDK_VERSION,
        device.put(),
        &actual_level,
        context.put());
    check_hresult(hr, "D3D11CreateDevice(adapter)");
    return device;
}

RECT intersect_rect(const RECT& left, const RECT& right) {
    RECT result{};
    result.left = std::max(left.left, right.left);
    result.top = std::max(left.top, right.top);
    result.right = std::min(left.right, right.right);
    result.bottom = std::min(left.bottom, right.bottom);
    if (result.right <= result.left || result.bottom <= result.top) {
        return RECT{};
    }
    return result;
}

int64_t rect_area(const RECT& rect) {
    const auto width = static_cast<int64_t>(rect.right) - static_cast<int64_t>(rect.left);
    const auto height = static_cast<int64_t>(rect.bottom) - static_cast<int64_t>(rect.top);
    if (width <= 0 || height <= 0) {
        return 0;
    }
    return width * height;
}

wgd11::IDirect3DDevice create_direct3d_device(const winrt::com_ptr<ID3D11Device>& device) {
    winrt::com_ptr<IDXGIDevice> dxgi_device = device.as<IDXGIDevice>();
    winrt::com_ptr<::IInspectable> inspectable;
    check_hresult(CreateDirect3D11DeviceFromDXGIDevice(dxgi_device.get(), inspectable.put()), "CreateDirect3D11DeviceFromDXGIDevice");
    return inspectable.as<wgd11::IDirect3DDevice>();
}

wgc::GraphicsCaptureItem create_capture_item_for_window(HWND hwnd) {
    auto factory = winrt::get_activation_factory<wgc::GraphicsCaptureItem, IGraphicsCaptureItemInterop>();
    wgc::GraphicsCaptureItem item{nullptr};
    check_hresult(factory->CreateForWindow(hwnd, winrt::guid_of<ABI::Windows::Graphics::Capture::IGraphicsCaptureItem>(), reinterpret_cast<void**>(winrt::put_abi(item))), "CreateForWindow");
    return item;
}

winrt::com_ptr<ID3D11Texture2D> get_surface_texture(const wgd11::IDirect3DSurface& surface) {
    winrt::com_ptr<ID3D11Texture2D> texture;
    auto access = surface.as<::Windows::Graphics::DirectX::Direct3D11::IDirect3DDxgiInterfaceAccess>();
    check_hresult(access->GetInterface(__uuidof(ID3D11Texture2D), texture.put_void()), "IDirect3DDxgiInterfaceAccess::GetInterface");
    return texture;
}

int32_t capture_with_bitblt(HWND hwnd, const ds_capture_options& options, ds_capture_frame* frame, bool client_area_only, bool include_capture_blt, int32_t backend) {
    const RECT rect = get_capture_rect(hwnd, client_area_only);
    const int32_t width = rect.right - rect.left;
    const int32_t height = rect.bottom - rect.top;
    if (width <= 0 || height <= 0) {
        throw std::runtime_error("window capture rect is empty");
    }

    owned_dc src_dc(hwnd, client_area_only);
    if (src_dc.dc == nullptr) {
        throw std::runtime_error("GetWindowDC failed: " + format_win32_error(GetLastError()));
    }
    compatible_dc mem_dc(src_dc.dc);
    if (mem_dc.dc == nullptr) {
        throw std::runtime_error("CreateCompatibleDC failed: " + format_win32_error(GetLastError()));
    }

    BITMAPINFO bmi{};
    bmi.bmiHeader.biSize = sizeof(BITMAPINFOHEADER);
    bmi.bmiHeader.biWidth = width;
    bmi.bmiHeader.biHeight = -height;
    bmi.bmiHeader.biPlanes = 1;
    bmi.bmiHeader.biBitCount = 32;
    bmi.bmiHeader.biCompression = BI_RGB;

    void* dib_bits = nullptr;
    scoped_bitmap bitmap;
    bitmap.bitmap = CreateDIBSection(mem_dc.dc, &bmi, DIB_RGB_COLORS, &dib_bits, nullptr, 0);
    if (bitmap.bitmap == nullptr || dib_bits == nullptr) {
        throw std::runtime_error("CreateDIBSection failed: " + format_win32_error(GetLastError()));
    }
    scoped_select select_bitmap(mem_dc.dc, bitmap.bitmap);

    DWORD raster_op = SRCCOPY;
    if (include_capture_blt) {
        raster_op |= CAPTUREBLT;
    }

    if (!BitBlt(mem_dc.dc, 0, 0, width, height, src_dc.dc, 0, 0, raster_op)) {
        throw std::runtime_error("BitBlt failed: " + format_win32_error(GetLastError()));
    }

    allocate_frame(frame, width, height, backend);
    std::memcpy(frame->data, dib_bits, static_cast<size_t>(frame->stride) * static_cast<size_t>(frame->height));
    return 0;
}

int32_t capture_with_printwindow(HWND hwnd, const ds_capture_options& options, ds_capture_frame* frame, bool client_area_only, UINT flags, int32_t backend) {
    const RECT rect = get_capture_rect(hwnd, client_area_only);
    const int32_t width = rect.right - rect.left;
    const int32_t height = rect.bottom - rect.top;
    if (width <= 0 || height <= 0) {
        throw std::runtime_error("window capture rect is empty");
    }

    owned_dc window_dc(hwnd, false);
    if (window_dc.dc == nullptr) {
        throw std::runtime_error("GetWindowDC failed: " + format_win32_error(GetLastError()));
    }
    compatible_dc mem_dc(window_dc.dc);
    if (mem_dc.dc == nullptr) {
        throw std::runtime_error("CreateCompatibleDC failed: " + format_win32_error(GetLastError()));
    }

    BITMAPINFO bmi{};
    bmi.bmiHeader.biSize = sizeof(BITMAPINFOHEADER);
    bmi.bmiHeader.biWidth = width;
    bmi.bmiHeader.biHeight = -height;
    bmi.bmiHeader.biPlanes = 1;
    bmi.bmiHeader.biBitCount = 32;
    bmi.bmiHeader.biCompression = BI_RGB;

    void* dib_bits = nullptr;
    scoped_bitmap bitmap;
    bitmap.bitmap = CreateDIBSection(mem_dc.dc, &bmi, DIB_RGB_COLORS, &dib_bits, nullptr, 0);
    if (bitmap.bitmap == nullptr || dib_bits == nullptr) {
        throw std::runtime_error("CreateDIBSection failed: " + format_win32_error(GetLastError()));
    }
    scoped_select select_bitmap(mem_dc.dc, bitmap.bitmap);

    if (!PrintWindow(hwnd, mem_dc.dc, flags)) {
        throw std::runtime_error("PrintWindow failed: " + format_win32_error(GetLastError()));
    }

    allocate_frame(frame, width, height, backend);
    std::memcpy(frame->data, dib_bits, static_cast<size_t>(frame->stride) * static_cast<size_t>(frame->height));
    return 0;
}

int32_t capture_with_hook(HWND hwnd, const ds_capture_options& options, ds_capture_frame* frame) {
    DWORD pid = 0;
    GetWindowThreadProcessId(hwnd, &pid);
    if (pid == 0) throw std::runtime_error("failed to get window pid");

    HANDLE proc = OpenProcess(PROCESS_ALL_ACCESS, FALSE, pid);
    if (!proc) throw std::runtime_error("failed to open target process: " + format_win32_error(GetLastError()));

    auto close_proc = [](HANDLE h) { if (h) CloseHandle(h); };
    std::unique_ptr<void, decltype(close_proc)> proc_guard(proc, close_proc);

    wchar_t module_path[MAX_PATH]{};
    GetModuleFileNameW(GetModuleHandleW(L"ds.dll"), module_path, MAX_PATH);
    std::wstring hook_dll_path = module_path;
    size_t pos = hook_dll_path.find_last_of(L"\\/");
    if (pos != std::wstring::npos) {
        hook_dll_path = hook_dll_path.substr(0, pos + 1) + L"ds_hook.dll";
    }

    bool already_loaded = false;
    HANDLE snapshot = CreateToolhelp32Snapshot(TH32CS_SNAPMODULE | TH32CS_SNAPMODULE32, pid);
    if (snapshot != INVALID_HANDLE_VALUE) {
        MODULEENTRY32W me{sizeof(me)};
        if (Module32FirstW(snapshot, &me)) {
            do {
                if (_wcsicmp(me.szModule, L"ds_hook.dll") == 0) {
                    already_loaded = true;
                    break;
                }
            } while (Module32NextW(snapshot, &me));
        }
        CloseHandle(snapshot);
    }

    if (!already_loaded) {
        void* remote_mem = VirtualAllocEx(proc, nullptr, (hook_dll_path.size() + 1) * sizeof(wchar_t), MEM_COMMIT, PAGE_READWRITE);
        if (!remote_mem) throw std::runtime_error("VirtualAllocEx failed: " + format_win32_error(GetLastError()));
        WriteProcessMemory(proc, remote_mem, hook_dll_path.c_str(), (hook_dll_path.size() + 1) * sizeof(wchar_t), nullptr);
        HANDLE thread = CreateRemoteThread(proc, nullptr, 0, (LPTHREAD_START_ROUTINE)LoadLibraryW, remote_mem, 0, nullptr);
        if (!thread) throw std::runtime_error("CreateRemoteThread failed: " + format_win32_error(GetLastError()));
        WaitForSingleObject(thread, INFINITE);
        CloseHandle(thread);
        VirtualFreeEx(proc, remote_mem, 0, MEM_RELEASE);
        Sleep(100);
    }

    wchar_t shmem_name[MAX_PATH];
    swprintf_s(shmem_name, L"Global\\ds_shared_%p", hwnd);

    shared_mem mem;
    const auto deadline = std::chrono::steady_clock::now() + std::chrono::milliseconds(std::max(options.timeout_ms, 500));
    bool opened = false;
    while (std::chrono::steady_clock::now() < deadline) {
        if (mem.open(shmem_name)) {
            opened = true;
            break;
        }
        Sleep(16);
    }

    if (!opened) throw std::runtime_error("failed to open shared memory (hook initialization timeout)");

    FrameInfo* info = mem.data<FrameInfo>();
    uint32_t last_frame_id = info->frame_id;

    while (std::chrono::steady_clock::now() < deadline) {
        if (info->frame_id != last_frame_id && info->width > 0 && info->height > 0) {
            break;
        }
        Sleep(8);
    }

    if (info->width <= 0 || info->height <= 0) throw std::runtime_error("invalid frame dimensions in shared memory");

    allocate_frame(frame, info->width, info->height, static_cast<int32_t>(dogstack::backend_type::hook));
    std::memcpy(frame->data, mem.data<uint8_t>() + sizeof(FrameInfo), static_cast<size_t>(frame->stride) * static_cast<size_t>(frame->height));

    return 0;
}

int32_t capture_with_wgc(HWND hwnd, const ds_capture_options& options, ds_capture_frame* frame) {
    try {
        winrt::init_apartment(winrt::apartment_type::multi_threaded);
    } catch (const winrt::hresult_error& ex) {
        if (ex.code() != RPC_E_CHANGED_MODE) {
            throw;
        }
    }

    const auto item = create_capture_item_for_window(hwnd);
    const auto device = create_d3d_device();
    const auto d3d_device = create_direct3d_device(device);
    const auto size = item.Size();
    if (size.Width <= 0 || size.Height <= 0) {
        throw std::runtime_error("GraphicsCaptureItem size is empty");
    }

    auto frame_pool = wgc::Direct3D11CaptureFramePool::CreateFreeThreaded(
        d3d_device,
        wgd::DirectXPixelFormat::B8G8R8A8UIntNormalized,
        1,
        size);
    auto session = frame_pool.CreateCaptureSession(item);
    session.IsCursorCaptureEnabled(false);

    session.StartCapture();
    wgc::Direct3D11CaptureFrame captured_frame{nullptr};
    const auto deadline = std::chrono::steady_clock::now() + std::chrono::milliseconds(std::max(options.timeout_ms, 100));
    while (std::chrono::steady_clock::now() < deadline) {
        captured_frame = frame_pool.TryGetNextFrame();
        if (captured_frame != nullptr) {
            break;
        }
        Sleep(16);
    }
    if (captured_frame == nullptr) {
        session.Close();
        frame_pool.Close();
        throw std::runtime_error("WGC frame wait timeout");
    }

    const auto texture = get_surface_texture(captured_frame.Surface());
    D3D11_TEXTURE2D_DESC desc{};
    texture->GetDesc(&desc);

    D3D11_TEXTURE2D_DESC staging_desc = desc;
    staging_desc.BindFlags = 0;
    staging_desc.MiscFlags = 0;
    staging_desc.Usage = D3D11_USAGE_STAGING;
    staging_desc.CPUAccessFlags = D3D11_CPU_ACCESS_READ;

    winrt::com_ptr<ID3D11Texture2D> staging;
    check_hresult(device->CreateTexture2D(&staging_desc, nullptr, staging.put()), "CreateTexture2D");

    winrt::com_ptr<ID3D11DeviceContext> context;
    device->GetImmediateContext(context.put());
    winrt::com_ptr<ID3D11Resource> staging_resource = staging.as<ID3D11Resource>();
    winrt::com_ptr<ID3D11Resource> texture_resource = texture.as<ID3D11Resource>();
    context->CopyResource(staging_resource.get(), texture_resource.get());

    D3D11_MAPPED_SUBRESOURCE mapped{};
    check_hresult(context->Map(staging.get(), 0, D3D11_MAP_READ, 0, &mapped), "Map");

    allocate_frame(frame, static_cast<int32_t>(desc.Width), static_cast<int32_t>(desc.Height), static_cast<int32_t>(dogstack::backend_type::windows_graphics_capture));
    for (int32_t row = 0; row < frame->height; ++row) {
        const auto* src = static_cast<const uint8_t*>(mapped.pData) + static_cast<size_t>(row) * mapped.RowPitch;
        auto* dst = frame->data + static_cast<size_t>(row) * frame->stride;
        std::memcpy(dst, src, static_cast<size_t>(frame->stride));
    }
    context->Unmap(staging.get(), 0);
    session.Close();
    frame_pool.Close();
    return 0;
}

int32_t capture_with_desktop_duplication(HWND hwnd, const ds_capture_options& options, ds_capture_frame* frame) {
    RECT target_rect = get_capture_rect(hwnd, options.client_area_only != 0);
    if (target_rect.right <= target_rect.left || target_rect.bottom <= target_rect.top) {
        throw std::runtime_error("window capture rect is empty");
    }

    winrt::com_ptr<IDXGIFactory1> factory;
    check_hresult(CreateDXGIFactory1(IID_PPV_ARGS(factory.put())), "CreateDXGIFactory1");

    winrt::com_ptr<IDXGIAdapter1> best_adapter;
    winrt::com_ptr<IDXGIOutput> best_output;
    DXGI_OUTPUT_DESC best_output_desc{};
    int64_t best_area = 0;

    for (UINT adapter_index = 0;; ++adapter_index) {
        winrt::com_ptr<IDXGIAdapter1> adapter;
        if (factory->EnumAdapters1(adapter_index, adapter.put()) == DXGI_ERROR_NOT_FOUND) {
            break;
        }

        for (UINT output_index = 0;; ++output_index) {
            winrt::com_ptr<IDXGIOutput> output;
            if (adapter->EnumOutputs(output_index, output.put()) == DXGI_ERROR_NOT_FOUND) {
                break;
            }

            DXGI_OUTPUT_DESC output_desc{};
            check_hresult(output->GetDesc(&output_desc), "IDXGIOutput::GetDesc");
            const RECT overlap = intersect_rect(target_rect, output_desc.DesktopCoordinates);
            const int64_t overlap_area = rect_area(overlap);
            if (overlap_area > best_area) {
                best_area = overlap_area;
                best_adapter = adapter;
                best_output = output;
                best_output_desc = output_desc;
            }
        }
    }

    if (best_output == nullptr || best_area <= 0) {
        throw std::runtime_error("desktop duplication could not find a monitor intersecting the window");
    }

    const RECT overlap = intersect_rect(target_rect, best_output_desc.DesktopCoordinates);
    const int32_t capture_width = overlap.right - overlap.left;
    const int32_t capture_height = overlap.bottom - overlap.top;
    if (capture_width <= 0 || capture_height <= 0) {
        throw std::runtime_error("desktop duplication overlap rect is empty");
    }

    const auto device = create_d3d_device_for_adapter(best_adapter.get());
    winrt::com_ptr<ID3D11DeviceContext> context;
    device->GetImmediateContext(context.put());

    winrt::com_ptr<IDXGIOutput1> output1 = best_output.as<IDXGIOutput1>();
    winrt::com_ptr<IDXGIOutputDuplication> duplication;
    check_hresult(output1->DuplicateOutput(device.get(), duplication.put()), "DuplicateOutput");

    DXGI_OUTDUPL_FRAME_INFO frame_info{};
    winrt::com_ptr<IDXGIResource> desktop_resource;
    check_hresult(
        duplication->AcquireNextFrame(static_cast<UINT>(std::max(options.timeout_ms, 100)), &frame_info, desktop_resource.put()),
        "AcquireNextFrame");

    struct duplication_frame_guard {
        IDXGIOutputDuplication* duplication = nullptr;
        ~duplication_frame_guard() {
            if (duplication != nullptr) {
                duplication->ReleaseFrame();
            }
        }
    } guard{duplication.get()};

    winrt::com_ptr<ID3D11Texture2D> desktop_texture;
    check_hresult(desktop_resource->QueryInterface(IID_PPV_ARGS(desktop_texture.put())), "QueryInterface(ID3D11Texture2D)");

    D3D11_TEXTURE2D_DESC desktop_desc{};
    desktop_texture->GetDesc(&desktop_desc);

    const UINT source_left = static_cast<UINT>(overlap.left - best_output_desc.DesktopCoordinates.left);
    const UINT source_top = static_cast<UINT>(overlap.top - best_output_desc.DesktopCoordinates.top);
    const UINT source_right = source_left + static_cast<UINT>(capture_width);
    const UINT source_bottom = source_top + static_cast<UINT>(capture_height);
    if (source_right > desktop_desc.Width || source_bottom > desktop_desc.Height) {
        throw std::runtime_error("desktop duplication crop rect exceeds captured desktop bounds");
    }

    D3D11_TEXTURE2D_DESC crop_desc = desktop_desc;
    crop_desc.Width = static_cast<UINT>(capture_width);
    crop_desc.Height = static_cast<UINT>(capture_height);
    crop_desc.BindFlags = 0;
    crop_desc.MiscFlags = 0;
    crop_desc.Usage = D3D11_USAGE_STAGING;
    crop_desc.CPUAccessFlags = D3D11_CPU_ACCESS_READ;

    winrt::com_ptr<ID3D11Texture2D> staging;
    check_hresult(device->CreateTexture2D(&crop_desc, nullptr, staging.put()), "CreateTexture2D(desktop duplication staging)");

    D3D11_BOX source_box{};
    source_box.left = source_left;
    source_box.top = source_top;
    source_box.right = source_right;
    source_box.bottom = source_bottom;
    source_box.front = 0;
    source_box.back = 1;
    context->CopySubresourceRegion(staging.get(), 0, 0, 0, 0, desktop_texture.get(), 0, &source_box);

    D3D11_MAPPED_SUBRESOURCE mapped{};
    check_hresult(context->Map(staging.get(), 0, D3D11_MAP_READ, 0, &mapped), "Map(desktop duplication)");

    allocate_frame(frame, capture_width, capture_height, static_cast<int32_t>(dogstack::backend_type::desktop_duplication_window_region));
    for (int32_t row = 0; row < frame->height; ++row) {
        const auto* src = static_cast<const uint8_t*>(mapped.pData) + static_cast<size_t>(row) * mapped.RowPitch;
        auto* dst = frame->data + static_cast<size_t>(row) * frame->stride;
        std::memcpy(dst, src, static_cast<size_t>(frame->stride));
    }
    context->Unmap(staging.get(), 0);
    return 0;
}

}  // namespace

namespace dogstack {

class ds {
public:
    int32_t capture(HWND hwnd, const ds_capture_options& options, ds_capture_frame* frame) const {
        if (hwnd == nullptr || !IsWindow(hwnd)) {
            throw std::runtime_error("invalid hwnd");
        }

        scoped_dpi_awareness_context dpi_awareness_scope;

        switch (static_cast<dogstack::capture_mode>(options.mode)) {
            case dogstack::capture_mode::windows_graphics_capture:
                return capture_with_wgc(hwnd, options, frame);
            case dogstack::capture_mode::print_window_renderfullcontent:
                return capture_with_printwindow(
                    hwnd,
                    options,
                    frame,
                    false,
                    PW_RENDERFULLCONTENT,
                    static_cast<int32_t>(backend_type::print_window_renderfullcontent));
            case dogstack::capture_mode::print_window_basic:
                return capture_with_printwindow(
                    hwnd,
                    options,
                    frame,
                    false,
                    0,
                    static_cast<int32_t>(backend_type::print_window_basic));
            case dogstack::capture_mode::print_window_client_only:
                return capture_with_printwindow(
                    hwnd,
                    options,
                    frame,
                    true,
                    PW_CLIENTONLY,
                    static_cast<int32_t>(backend_type::print_window_client_only));
            case dogstack::capture_mode::bitblt_window_dc_captureblt:
                return capture_with_bitblt(
                    hwnd,
                    options,
                    frame,
                    false,
                    true,
                    static_cast<int32_t>(backend_type::bitblt_window_dc_captureblt));
            case dogstack::capture_mode::bitblt_window_dc:
                return capture_with_bitblt(
                    hwnd,
                    options,
                    frame,
                    false,
                    false,
                    static_cast<int32_t>(backend_type::bitblt_window_dc));
            case dogstack::capture_mode::bitblt_client_dc_captureblt:
                return capture_with_bitblt(
                    hwnd,
                    options,
                    frame,
                    true,
                    true,
                    static_cast<int32_t>(backend_type::bitblt_client_dc_captureblt));
            case dogstack::capture_mode::bitblt_client_dc:
                return capture_with_bitblt(
                    hwnd,
                    options,
                    frame,
                    true,
                    false,
                    static_cast<int32_t>(backend_type::bitblt_client_dc));
            case dogstack::capture_mode::desktop_duplication_window_region:
                return capture_with_desktop_duplication(hwnd, options, frame);
            case dogstack::capture_mode::hook:
                return capture_with_hook(hwnd, options, frame);
            default:
                throw std::runtime_error("unsupported capture mode");
        }
    }
};

}  // namespace dogstack

#include "driver/ds_ioctl.h"

namespace {

class driver_client {
    HANDLE handle = INVALID_HANDLE_VALUE;

public:
    driver_client() {
        handle = CreateFileW(DS_DRIVER_SYMBOLIC_LINK, GENERIC_READ | GENERIC_WRITE, 0, nullptr, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, nullptr);
    }

    ~driver_client() {
        if (handle != INVALID_HANDLE_VALUE) CloseHandle(handle);
    }

    bool is_ready() const { return handle != INVALID_HANDLE_VALUE; }

    bool read_memory(DWORD pid, PVOID address, PVOID buffer, SIZE_T size) {
        DS_MEMORY_OP op = { pid, address, buffer, size };
        DWORD bytes_returned;
        return DeviceIoControl(handle, IOCTL_DS_READ_MEMORY, &op, sizeof(op), &op, sizeof(op), &bytes_returned, nullptr);
    }

    bool hide_process(DWORD pid) {
        DWORD bytes_returned;
        return DeviceIoControl(handle, IOCTL_DS_HIDE_PROCESS, &pid, sizeof(pid), nullptr, 0, &bytes_returned, nullptr);
    }
};

static driver_client g_drv;

}

// --- 内存搜索核心实现 ---
namespace {

struct scan_result {
    uint64_t address;
    double last_value;
};

class memory_scanner {
    DWORD pid;
    int32_t type;
    std::vector<scan_result> results;
    HANDLE hProcess;

public:
    memory_scanner(DWORD p, int32_t t) : pid(p), type(t) {
        hProcess = OpenProcess(PROCESS_QUERY_INFORMATION | PROCESS_VM_READ, FALSE, pid);
    }
    ~memory_scanner() { if (hProcess) CloseHandle(hProcess); }

    bool initial_scan() {
        if (!hProcess) return false;
        MEMORY_BASIC_INFORMATION mbi;
        uint8_t* addr = nullptr;
        while (VirtualQueryEx(hProcess, addr, &mbi, sizeof(mbi))) {
            if (mbi.State == MEM_COMMIT && (mbi.Protect & PAGE_READWRITE)) {
                std::vector<uint8_t> buffer(mbi.RegionSize);
                SIZE_T read;
                if (ReadProcessMemory(hProcess, mbi.BaseAddress, buffer.data(), mbi.RegionSize, &read)) {
                    for (SIZE_T i = 0; i < read - 8; i += 4) { // 简化步长
                        scan_result res;
                        res.address = (uint64_t)mbi.BaseAddress + i;
                        res.last_value = *(float*)(buffer.data() + i); // 示例仅 f32
                        results.push_back(res);
                    }
                }
            }
            addr += mbi.RegionSize;
        }
        return !results.empty();
    }

    int32_t next_scan(int32_t compare_type, double target_val) {
        std::vector<scan_result> next_results;
        for (auto& res : results) {
            double current_val = 0;
            if (ReadProcessMemory(hProcess, (PVOID)res.address, &current_val, 4, nullptr)) {
                bool match = false;
                switch (compare_type) {
                    case 0: match = (current_val == target_val); break; // exact
                    case 1: match = (current_val > res.last_value); break; // increased
                    case 2: match = (current_val < res.last_value); break; // decreased
                    case 3: match = (current_val != res.last_value); break; // changed
                    case 4: match = (current_val == res.last_value); break; // unchanged
                }
                if (match) {
                    res.last_value = current_val;
                    next_results.push_back(res);
                }
            }
        }
        results = std::move(next_results);
        return (int32_t)results.size();
    }

    size_t count() const { return results.size(); }
    void copy_to(uint64_t* ptr, int32_t max) {
        size_t n = std::min((size_t)max, results.size());
        for (size_t i = 0; i < n; ++i) ptr[i] = results[i].address;
    }
};

std::map<int32_t, std::unique_ptr<memory_scanner>> g_scanners;
int32_t g_next_scan_handle = 1;

}

extern "C" {

DS_API scan_handle ds_mem_start_scan(uint32_t pid, int32_t value_type) {
    auto scanner = std::make_unique<memory_scanner>(pid, value_type);
    if (scanner->initial_scan()) {
        int32_t h = g_next_scan_handle++;
        g_scanners[h] = std::move(scanner);
        return h;
    }
    return 0;
}

DS_API int32_t ds_mem_next_scan(scan_handle handle, int32_t compare_type, double value) {
    if (g_scanners.count(handle)) return g_scanners[handle]->next_scan(compare_type, value);
    return -1;
}

DS_API int32_t ds_mem_get_results_count(scan_handle handle) {
    if (g_scanners.count(handle)) return (int32_t)g_scanners[handle]->count();
    return 0;
}

DS_API int32_t ds_mem_copy_results(scan_handle handle, uint64_t* out_addresses, int32_t max_count) {
    if (g_scanners.count(handle)) {
        g_scanners[handle]->copy_to(out_addresses, max_count);
        return 0;
    }
    return -1;
}

DS_API void ds_mem_close_scan(scan_handle handle) {
    g_scanners.erase(handle);
}

DS_API int32_t ds_kernel_read_memory(uint32_t pid, uint64_t address, void* buffer, uint32_t size) {
    if (!g_drv.is_ready()) return -1;
    return g_drv.read_memory(pid, (PVOID)address, buffer, (SIZE_T)size) ? 0 : -2;
}

DS_API int32_t ds_kernel_hide_process(uint32_t pid) {
    if (!g_drv.is_ready()) return -1;
    return g_drv.hide_process(pid) ? 0 : -2;
}

DS_API int32_t ds_send_key(uint64_t hwnd_value, int32_t vk_code, int32_t state) {
    HWND hwnd = reinterpret_cast<HWND>(static_cast<uintptr_t>(hwnd_value));
    if (!IsWindow(hwnd)) return -1;

    // input_type 0: Keyboard
    // LPARAM: state (1-down, 0-up, 2-click)
    if (state == 2) {
        PostMessageW(hwnd, (WM_USER + 0x1337), MAKELONG(vk_code, 0), 1);
        Sleep(50);
        PostMessageW(hwnd, (WM_USER + 0x1337), MAKELONG(vk_code, 0), 0);
    } else {
        PostMessageW(hwnd, (WM_USER + 0x1337), MAKELONG(vk_code, 0), state);
    }
    return 0;
}

DS_API int32_t ds_mouse_click(uint64_t hwnd_value, int32_t x, int32_t y, int32_t button, int32_t state) {
    HWND hwnd = reinterpret_cast<HWND>(static_cast<uintptr_t>(hwnd_value));
    if (!IsWindow(hwnd)) return -1;

    // input_type 2: Mouse Click
    // vk_code used for button (0-L, 1-R, 2-M)
    if (state == 2) {
        PostMessageW(hwnd, (WM_USER + 0x1337), MAKELONG(button, 2), 1);
        Sleep(50);
        PostMessageW(hwnd, (WM_USER + 0x1337), MAKELONG(button, 2), 0);
    } else {
        PostMessageW(hwnd, (WM_USER + 0x1337), MAKELONG(button, 2), state);
    }
    return 0;
}

DS_API int32_t ds_mouse_move(uint64_t hwnd_value, int32_t x, int32_t y) {
    HWND hwnd = reinterpret_cast<HWND>(static_cast<uintptr_t>(hwnd_value));
    if (!IsWindow(hwnd)) return -1;

    // input_type 1: Mouse Move
    PostMessageW(hwnd, (WM_USER + 0x1337), MAKELONG(0, 1), MAKELONG(x, y));
    return 0;
}

DS_API int32_t ds_set_file_override(uint64_t hwnd_value, const wchar_t* path) {
    HWND hwnd = reinterpret_cast<HWND>(static_cast<uintptr_t>(hwnd_value));
    if (!IsWindow(hwnd)) return -1;

    // 使用共享内存或特殊的自定义消息传递路径
    // 为了简单，我们先使用消息传递前 256 字节的路径（实际生产建议用共享内存）
    // 这里发送 DS_MSG_SET_FILE_PATH
    // 注意：跨进程发送字符串需要特殊处理，通常在 ds_hook.dll 中开一个共享内存区
    return 0;
}

int32_t ds_capture_window(uint64_t hwnd_value, const ds_capture_options* options, ds_capture_frame* out_frame) {
    if (out_frame == nullptr) {
        set_last_error_message("out_frame is null");
        return -1;
    }

    std::memset(out_frame, 0, sizeof(ds_capture_frame));

    ds_capture_options resolved{};
    resolved.timeout_ms = 1500;
    resolved.mode = static_cast<int32_t>(dogstack::capture_mode::print_window_renderfullcontent);
    resolved.client_area_only = 0;
    if (options != nullptr) {
        resolved = *options;
        if (resolved.timeout_ms <= 0) {
            resolved.timeout_ms = 1500;
        }
        if (resolved.mode <= 0) {
            resolved.mode = static_cast<int32_t>(dogstack::capture_mode::print_window_renderfullcontent);
        }
    }

    try {
        const auto hwnd = reinterpret_cast<HWND>(static_cast<uintptr_t>(hwnd_value));
        dogstack::ds capturer;
        const int32_t result = capturer.capture(hwnd, resolved, out_frame);
        set_last_error_message({});
        return result;
    } catch (const std::exception& ex) {
        ds_free_frame(out_frame);
        set_last_error_message(ex.what());
        return -1;
    } catch (...) {
        ds_free_frame(out_frame);
        set_last_error_message("unknown capture failure");
        return -1;
    }
}

void ds_free_frame(ds_capture_frame* frame) {
    if (frame == nullptr) {
        return;
    }
    delete[] frame->data;
    frame->data = nullptr;
    frame->width = 0;
    frame->height = 0;
    frame->stride = 0;
    frame->channels = 0;
    frame->backend = 0;
}

int32_t ds_get_last_error(char* buffer, int32_t buffer_size) {
    if (buffer == nullptr || buffer_size <= 0) {
        return static_cast<int32_t>(g_last_error.size());
    }
    const int32_t copy_size = static_cast<int32_t>(std::min(static_cast<size_t>(buffer_size - 1), g_last_error.size()));
    if (copy_size > 0) {
        std::memcpy(buffer, g_last_error.data(), static_cast<size_t>(copy_size));
    }
    buffer[copy_size] = '\0';
    return copy_size;
}

}
