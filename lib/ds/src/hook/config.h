#pragma once

// 渲染引擎 Hook
#define ENABLE_HOOK_DX9
#define ENABLE_HOOK_DX11
#define ENABLE_HOOK_DX12
#define ENABLE_HOOK_VULKAN 

// 输入 Hook
#define ENABLE_HOOK_INPUT
#define ENABLE_HOOK_DINPUT8 // 新增：DirectInput 8 支持

// 文件对话框 Hook
#define ENABLE_HOOK_FILE

#include <Windows.h>

extern HWND g_target_hwnd;
#define DS_MSG_INPUT (WM_USER + 0x1337)
#define DS_MSG_SET_FILE_PATH (WM_USER + 0x1338)
