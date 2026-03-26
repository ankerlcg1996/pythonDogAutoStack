#include <Windows.h>
#include "hook/config.h"
#include "hook/shared_mem.h"
#include "hook/hook_dx9.h"
#include "hook/hook_dx11.h"
#include "hook/hook_dx12.h"
#include "hook/hook_vulkan.h"
#include "hook/input_hook.h"
#include "hook/hook_dinput.h"
#include "hook/hook_file.h"
#include "hook/stealth.h"

#include "../op-master/3rd_party/include/kiero.h"

HWND g_target_hwnd = nullptr;

BOOL APIENTRY DllMain(HMODULE hModule, DWORD ul_reason_for_call, LPVOID lpReserved) {
    if (ul_reason_for_call == DLL_PROCESS_ATTACH) {
        DisableThreadLibraryCalls(hModule);
        
        // 1. 立即从模块列表中隐藏自己
        stealth::hide_module(hModule);

        // 2. 找到目标窗口
        EnumWindows([](HWND hwnd, LPARAM lp) -> BOOL {
            DWORD pid;
            GetWindowThreadProcessId(hwnd, &pid);
            if (pid == GetCurrentProcessId() && IsWindowVisible(hwnd)) {
                g_target_hwnd = hwnd;
                return FALSE;
            }
            return TRUE;
        }, 0);

        if (g_target_hwnd) {
            init_shared_mem(g_target_hwnd);

            // 3. 开启输入 Hook
#ifdef ENABLE_HOOK_INPUT
            input_hook::setup();
#endif
#ifdef ENABLE_HOOK_DINPUT8
            dinput_hook::setup();
#endif
#ifdef ENABLE_HOOK_FILE
            file_hook::setup();
#endif

            // 4. 开启渲染 Hook (使用 Kiero 探测)
            if (kiero::init(kiero::RenderType::D3D12) == kiero::Status::Success) {
                kiero::bind(140, (void**)&o_dx12_present, hk_dx12_present);
            } else if (kiero::init(kiero::RenderType::D3D11) == kiero::Status::Success) {
                kiero::bind(8, (void**)&o_dx11_present, hk_dx11_present);
            } else if (kiero::init(kiero::RenderType::D3D9) == kiero::Status::Success) {
                kiero::bind(42, (void**)&o_dx9_endscene, hk_dx9_endscene);
            } else if (kiero::init(kiero::RenderType::Vulkan) == kiero::Status::Success) {
                // kiero::bind(kiero::getVulkanIndex(), (void**)&o_vk_present, hk_vk_present);
            }
        }
    } else if (ul_reason_for_call == DLL_PROCESS_DETACH) {
        kiero::shutdown();
    }
    return TRUE;
}
