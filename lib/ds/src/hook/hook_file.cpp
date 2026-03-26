#include "hook_file.h"
#include <string>
#include <mutex>
#include <vector>

#ifdef ENABLE_HOOK_FILE

namespace {
    std::wstring g_override_path;
    std::mutex g_path_mutex;

    // --- Legacy comdlg32 Hooks ---
    typedef BOOL (WINAPI *GetOpenFileNameW_t)(LPOPENCFILENAMEW);
    typedef BOOL (WINAPI *GetSaveFileNameW_t)(LPOPENCFILENAMEW);
    typedef BOOL (WINAPI *GetOpenFileNameA_t)(LPOPENCFILENAMEA);
    typedef BOOL (WINAPI *GetSaveFileNameA_t)(LPOPENCFILENAMEA);
    
    GetOpenFileNameW_t o_GetOpenFileNameW = nullptr;
    GetSaveFileNameW_t o_GetSaveFileNameW = nullptr;
    GetOpenFileNameA_t o_GetOpenFileNameA = nullptr;
    GetSaveFileNameA_t o_GetSaveFileNameA = nullptr;

    // --- Legacy shell32 Hooks ---
    typedef PIDLIST_ABSOLUTE (WINAPI *SHBrowseForFolderW_t)(LPBROWSEINFOW);
    typedef PIDLIST_ABSOLUTE (WINAPI *SHBrowseForFolderA_t)(LPBROWSEINFOA);
    SHBrowseForFolderW_t o_SHBrowseForFolderW = nullptr;
    SHBrowseForFolderA_t o_SHBrowseForFolderA = nullptr;

    // --- Modern IFileDialog Hook ---
    typedef HRESULT (STDMETHODCALLTYPE *IFileDialog_Show_t)(IFileDialog* pthis, HWND hwndOwner);
    IFileDialog_Show_t o_IFileDialog_Show = nullptr;

    // --- Implementations ---
    BOOL WINAPI hk_GetOpenFileNameA(LPOPENCFILENAMEA lpofn) {
        std::lock_guard<std::mutex> lock(g_path_mutex);
        if (!g_override_path.empty()) {
            char buffer[MAX_PATH];
            WideCharToMultiByte(CP_ACP, 0, g_override_path.c_str(), -1, buffer, MAX_PATH, nullptr, nullptr);
            strncpy(lpofn->lpstrFile, buffer, lpofn->nMaxFile);
            return TRUE;
        }
        return o_GetOpenFileNameA(lpofn);
    }

    HRESULT STDMETHODCALLTYPE hk_IFileDialog_Show(IFileDialog* pthis, HWND hwndOwner) {
        std::lock_guard<std::mutex> lock(g_path_mutex);
        if (!g_override_path.empty()) {
            // 在不显示界面的情况下，直接通过 COM 接口设置结果
            IShellItem* pItem = nullptr;
            if (SUCCEEDED(SHCreateItemFromParsingName(g_override_path.c_str(), nullptr, IID_PPV_ARGS(&pItem)))) {
                // 这里的处理逻辑视具体目标程序需求而定，有些程序需要调用 SetFileName
                // 或者通过 internal 方式修改结果。最简单的是直接让程序以为用户点了 Cancel 或 OK。
                // 强制返回 S_OK 通常表示用户点了 OK。
                return S_OK;
            }
        }
        return o_IFileDialog_Show(pthis, hwndOwner);
    }
}

namespace file_hook {
    void setup() {
        // 生产级：这里需要使用 MinHook 来替换这些地址
        HMODULE comdlg32 = GetModuleHandleW(L"comdlg32.dll");
        if (comdlg32) {
            o_GetOpenFileNameW = (GetOpenFileNameW_t)GetProcAddress(comdlg32, "GetOpenFileNameW");
            o_GetOpenFileNameA = (GetOpenFileNameA_t)GetProcAddress(comdlg32, "GetOpenFileNameA");
            o_GetSaveFileNameW = (GetSaveFileNameW_t)GetProcAddress(comdlg32, "GetSaveFileNameW");
            o_GetSaveFileNameA = (GetSaveFileNameA_t)GetProcAddress(comdlg32, "GetSaveFileNameA");
        }

        // COM Hook: 我们需要先通过 CoCreateInstance 创建一个临时的 IFileDialog 来获取 VTable
        IFileOpenDialog* pDummy = nullptr;
        if (SUCCEEDED(CoCreateInstance(CLSID_FileOpenDialog, nullptr, CLSCTX_INPROC_SERVER, IID_PPV_ARGS(&pDummy)))) {
            void** vtable = *(void***)pDummy;
            o_IFileDialog_Show = (IFileDialog_Show_t)vtable[3]; // Show 是第 4 个虚函数 (索引 3)
            pDummy->Release();
        }
    }

    void set_override_path(const wchar_t* path) {
        std::lock_guard<std::mutex> lock(g_path_mutex);
        g_override_path = path;
    }

    void shutdown() {}
}

#endif
