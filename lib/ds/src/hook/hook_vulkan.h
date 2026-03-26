#pragma once
#include "config.h"

#ifdef ENABLE_HOOK_VULKAN
#define VK_USE_PLATFORM_WIN32_KHR
#include <vulkan/vulkan.h>

extern VkResult(STDMETHODCALLTYPE* o_vk_present)(VkQueue, const VkPresentInfoKHR*);
VkResult STDMETHODCALLTYPE hk_vk_present(VkQueue queue, const VkPresentInfoKHR* pPresentInfo);

#endif // ENABLE_HOOK_VULKAN