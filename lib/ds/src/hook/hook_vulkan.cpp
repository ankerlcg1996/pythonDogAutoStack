#include "hook_vulkan.h"
#include "shared_mem.h"

#ifdef ENABLE_HOOK_VULKAN
#include <vulkan/vulkan.h>
#include <map>
#include <mutex>
#include <vector>

namespace {
    struct VulkanSwapchainData {
        VkDevice device;
        VkPhysicalDevice physicalDevice;
        uint32_t width, height;
        VkFormat format;
        std::vector<VkImage> images;
        
        VkBuffer stagingBuffer;
        VkDeviceMemory stagingMemory;
        void* mappedPtr;
        VkCommandPool commandPool;
        VkCommandBuffer commandBuffer;
        VkFence copyFence;
        uint32_t queueFamilyIndex;
        bool resourcesReady = false;
    };

    std::map<VkSwapchainKHR, VulkanSwapchainData*> g_vk_ctx;
    std::mutex g_vk_mutex;

    // 原始函数指针
    typedef VkResult (VKAPI_PTR *PFN_vkCreateSwapchainKHR)(VkDevice, const VkSwapchainCreateInfoKHR*, const VkAllocationCallbacks*, VkSwapchainKHR*);
    typedef VkResult (VKAPI_PTR *PFN_vkGetSwapchainImagesKHR)(VkDevice, VkSwapchainKHR, uint32_t*, VkImage*);
    
    PFN_vkCreateSwapchainKHR o_vkCreateSwapchainKHR = nullptr;
    PFN_vkGetSwapchainImagesKHR o_vkGetSwapchainImagesKHR = nullptr;

    uint32_t findMemoryType(VkPhysicalDevice physicalDevice, uint32_t typeFilter, VkMemoryPropertyFlags properties) {
        VkPhysicalDeviceMemoryProperties memProperties;
        vkGetPhysicalDeviceMemoryProperties(physicalDevice, &memProperties);
        for (uint32_t i = 0; i < memProperties.memoryTypeCount; i++) {
            if ((typeFilter & (1 << i)) && (memProperties.memoryTypes[i].propertyFlags & properties) == properties) {
                return i;
            }
        }
        return 0;
    }

    void init_capture_resources(VulkanSwapchainData* ctx) {
        VkDeviceSize bufferSize = ctx->width * ctx->height * 4;
        
        // 创建 Staging Buffer
        VkBufferCreateInfo bufferInfo = { VK_STRUCTURE_TYPE_BUFFER_CREATE_INFO };
        bufferInfo.size = bufferSize;
        bufferInfo.usage = VK_BUFFER_USAGE_TRANSFER_DST_BIT;
        vkCreateBuffer(ctx->device, &bufferInfo, nullptr, &ctx->stagingBuffer);

        VkMemoryRequirements memReqs;
        vkGetBufferMemoryRequirements(ctx->device, ctx->stagingBuffer, &memReqs);
        VkMemoryAllocateInfo allocInfo = { VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO };
        allocInfo.allocationSize = memReqs.size;
        allocInfo.memoryTypeIndex = findMemoryType(ctx->physicalDevice, memReqs.memoryTypeBits, VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT | VK_MEMORY_PROPERTY_HOST_COHERENT_BIT);
        vkAllocateMemory(ctx->device, &allocInfo, nullptr, &ctx->stagingMemory);
        vkBindBufferMemory(ctx->device, ctx->stagingBuffer, ctx->stagingMemory, 0);
        vkMapMemory(ctx->device, ctx->stagingMemory, 0, bufferSize, 0, &ctx->mappedPtr);

        // 创建命令池和 Fence
        VkCommandPoolCreateInfo poolInfo = { VK_STRUCTURE_TYPE_COMMAND_POOL_CREATE_INFO };
        poolInfo.queueFamilyIndex = ctx->queueFamilyIndex;
        poolInfo.flags = VK_COMMAND_POOL_CREATE_RESET_COMMAND_BUFFER_BIT;
        vkCreateCommandPool(ctx->device, &poolInfo, nullptr, &ctx->commandPool);

        VkCommandBufferAllocateInfo cbAllocInfo = { VK_STRUCTURE_TYPE_COMMAND_BUFFER_ALLOCATE_INFO };
        cbAllocInfo.commandPool = ctx->commandPool;
        cbAllocInfo.level = VK_COMMAND_BUFFER_LEVEL_PRIMARY;
        cbAllocInfo.commandBufferCount = 1;
        vkAllocateCommandBuffers(ctx->device, &cbAllocInfo, &ctx->commandBuffer);

        VkFenceCreateInfo fenceInfo = { VK_STRUCTURE_TYPE_FENCE_CREATE_INFO };
        fenceInfo.flags = VK_FENCE_CREATE_SIGNALED_BIT;
        vkCreateFence(ctx->device, &fenceInfo, nullptr, &ctx->copyFence);

        ctx->resourcesReady = true;
    }
}

VkResult STDMETHODCALLTYPE hk_vk_present(VkQueue queue, const VkPresentInfoKHR* pPresentInfo) {
    if (pPresentInfo && pPresentInfo->swapchainCount > 0) {
        std::lock_guard<std::mutex> lock(g_vk_mutex);
        VkSwapchainKHR sw = pPresentInfo->pSwapchains[0];
        uint32_t imgIndex = pPresentInfo->pImageIndices[0];

        if (g_vk_ctx.count(sw)) {
            auto* ctx = g_vk_ctx[sw];
            if (!ctx->resourcesReady) init_capture_resources(ctx);

            vkWaitForFences(ctx->device, 1, &ctx->copyFence, VK_TRUE, UINT64_MAX);
            vkResetFences(ctx->device, 1, &ctx->copyFence);

            VkCommandBufferBeginInfo beginInfo = { VK_STRUCTURE_TYPE_COMMAND_BUFFER_BEGIN_INFO };
            vkBeginCommandBuffer(ctx->commandBuffer, &beginInfo);

            // 图像布局转换: Present -> Transfer Src
            VkImageMemoryBarrier barrier = { VK_STRUCTURE_TYPE_IMAGE_MEMORY_BARRIER };
            barrier.oldLayout = VK_IMAGE_LAYOUT_PRESENT_SRC_KHR;
            barrier.newLayout = VK_IMAGE_LAYOUT_TRANSFER_SRC_OPTIMAL;
            barrier.srcAccessMask = VK_ACCESS_MEMORY_READ_BIT;
            barrier.dstAccessMask = VK_ACCESS_TRANSFER_READ_BIT;
            barrier.image = ctx->images[imgIndex];
            barrier.subresourceRange = { VK_IMAGE_ASPECT_COLOR_BIT, 0, 1, 0, 1 };
            vkCmdPipelineBarrier(ctx->commandBuffer, VK_PIPELINE_STAGE_BOTTOM_OF_PIPE_BIT, VK_PIPELINE_STAGE_TRANSFER_BIT, 0, 0, nullptr, 0, nullptr, 1, &barrier);

            VkBufferImageCopy region = {};
            region.imageSubresource = { VK_IMAGE_ASPECT_COLOR_BIT, 0, 0, 1 };
            region.imageExtent = { ctx->width, ctx->height, 1 };
            vkCmdCopyImageToBuffer(ctx->commandBuffer, ctx->images[imgIndex], VK_IMAGE_LAYOUT_TRANSFER_SRC_OPTIMAL, ctx->stagingBuffer, 1, &region);

            // 还原布局: Transfer Src -> Present
            barrier.oldLayout = VK_IMAGE_LAYOUT_TRANSFER_SRC_OPTIMAL;
            barrier.newLayout = VK_IMAGE_LAYOUT_PRESENT_SRC_KHR;
            barrier.srcAccessMask = VK_ACCESS_TRANSFER_READ_BIT;
            barrier.dstAccessMask = VK_ACCESS_MEMORY_READ_BIT;
            vkCmdPipelineBarrier(ctx->commandBuffer, VK_PIPELINE_STAGE_TRANSFER_BIT, VK_PIPELINE_STAGE_TOP_OF_PIPE_BIT, 0, 0, nullptr, 0, nullptr, 1, &barrier);

            vkEndCommandBuffer(ctx->commandBuffer);

            VkSubmitInfo submitInfo = { VK_STRUCTURE_TYPE_SUBMIT_INFO };
            submitInfo.commandBufferCount = 1;
            submitInfo.pCommandBuffers = &ctx->commandBuffer;
            vkQueueSubmit(queue, 1, &submitInfo, ctx->copyFence);

            if (ctx->mappedPtr) {
                copy_to_shared_mem((uint8_t*)ctx->mappedPtr, ctx->width, ctx->height, ctx->width * 4);
            }
        }
    }
    return o_vk_present(queue, pPresentInfo);
}

#endif
