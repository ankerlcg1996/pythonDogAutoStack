#include "hook_dinput.h"
#include <mutex>
#include <map>

#ifdef ENABLE_HOOK_DINPUT8

namespace {
    std::mutex g_di_mutex;
    std::map<int, bool> g_di_key_states; // 模拟按键状态

    typedef HRESULT (STDMETHODCALLTYPE *GetDeviceState_t)(IDirectInputDevice8W*, DWORD, LPVOID);
    GetDeviceState_t o_GetDeviceState = nullptr;

    HRESULT STDMETHODCALLTYPE hk_GetDeviceState(IDirectInputDevice8W* pthis, DWORD cbData, LPVOID lpvData) {
        HRESULT hr = o_GetDeviceState(pthis, cbData, lpvData);
        if (SUCCEEDED(hr)) {
            std::lock_guard<std::mutex> lock(g_di_mutex);
            // 如果是键盘数据 (256字节数组)
            if (cbData == 256) {
                BYTE* keys = (BYTE*)lpvData;
                for (auto const& [vk, pressed] : g_di_key_states) {
                    // DInput 使用 ScanCode，此处需做简单的映射转换或直接支持 ScanCode
                    // 示例：强制修改某个键的状态
                    keys[vk] = pressed ? 0x80 : 0x00;
                }
            }
        }
        return hr;
    }
}

namespace dinput_hook {
    void setup() {
        // 通过创建一个虚拟设备来获取 VTable 索引，或者直接使用已知偏移
        // 生产级：使用 MinHook
    }
    void shutdown() {}
}

#endif
