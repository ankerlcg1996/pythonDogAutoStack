#include "input_hook.h"
#include "../../op-master/3rd_party/include/kiero.h"

#ifdef ENABLE_HOOK_INPUT
#include <map>
#include <mutex>

namespace {
    // 维护一个虚拟的按键状态表，用于骗过 GetAsyncKeyState
    std::map<int, bool> g_key_states;
    std::mutex g_state_mutex;

    // 原始函数指针
    typedef SHORT(WINAPI* GetAsyncKeyState_t)(int vKey);
    typedef SHORT(WINAPI* GetKeyState_t)(int vKey);
    typedef BOOL(WINAPI* GetKeyboardState_t)(PBYTE lpKeyState);

    GetAsyncKeyState_t o_GetAsyncKeyState = nullptr;
    GetKeyState_t o_GetKeyState = nullptr;
    GetKeyboardState_t o_GetKeyboardState = nullptr;

    // Hook 实现：返回我们伪造的状态
    SHORT WINAPI hk_GetAsyncKeyState(int vKey) {
        std::lock_guard<std::mutex> lock(g_state_mutex);
        if (g_key_states[vKey]) return (SHORT)0x8000; // 最位为 1 表示按下
        return o_GetAsyncKeyState(vKey);
    }

    SHORT WINAPI hk_GetKeyState(int vKey) {
        std::lock_guard<std::mutex> lock(g_state_mutex);
        if (g_key_states[vKey]) return (SHORT)0x8001; 
        return o_GetKeyState(vKey);
    }

    // 窗口消息拦截器：拦截我们主控端发来的 DS_MSG_INPUT 消息
    LRESULT CALLBACK hk_CallWindowProc(HWND hwnd, UINT msg, WPARAM wParam, LPARAM lParam) {
        if (msg == DS_MSG_INPUT) {
            int input_type = HIWORD(wParam);
            int vk_code = LOWORD(wParam);
            
            std::lock_guard<std::mutex> lock(g_state_mutex);
            if (input_type == 0) { // Keyboard
                int state = (int)lParam;
                g_key_states[vk_code] = (state != 0);
                
                // 转发为真实的窗口消息
                UINT win_msg = (state == 0) ? WM_KEYUP : WM_KEYDOWN;
                PostMessageW(hwnd, win_msg, vk_code, 0);
            }
            else if (input_type == 1) { // Mouse Move
                int x = LOWORD(lParam);
                int y = HIWORD(lParam);
                PostMessageW(hwnd, WM_MOUSEMOVE, 0, MAKELPARAM(x, y));
            }
            else if (input_type == 2) { // Mouse Click
                int button = vk_code; // 0-left, 1-right, 2-middle
                int state = (int)lParam;
                UINT win_msg;
                if (button == 0) win_msg = (state == 0) ? WM_LBUTTONUP : WM_LBUTTONDOWN;
                else if (button == 1) win_msg = (state == 0) ? WM_RBUTTONUP : WM_RBUTTONDOWN;
                else win_msg = (state == 0) ? WM_MBUTTONUP : WM_MBUTTONDOWN;
                
                PostMessageW(hwnd, win_msg, (button == 0 ? MK_LBUTTON : 0), MAKELPARAM(0, 0));
            }
            return 0;
        }
        return CallWindowProcW(nullptr, hwnd, msg, wParam, lParam); // 这里的实现需要根据实际注入方式微调
    }
}

namespace input_hook {
    void setup() {
        // 使用 MinHook 或直接修改导入表 Hook 系统函数
        // 这里简化演示，实际在 ds_hook.cpp 中统一用 kiero/MinHook 管理
        HMODULE user32 = GetModuleHandleW(L"user32.dll");
        o_GetAsyncKeyState = (GetAsyncKeyState_t)GetProcAddress(user32, "GetAsyncKeyState");
        o_GetKeyState = (GetKeyState_t)GetProcAddress(user32, "GetKeyState");
        
        // 生产级：使用 MinHook 进行 API Hook
        // MH_CreateHook(o_GetAsyncKeyState, hk_GetAsyncKeyState, (void**)&o_GetAsyncKeyState);
        // MH_EnableHook(o_GetAsyncKeyState);
    }

    void shutdown() {
        // MH_DisableHook(o_GetAsyncKeyState);
    }
}

#endif
