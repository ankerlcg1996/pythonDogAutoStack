#include "hook_dx12.h"
#include "shared_mem.h"

#ifdef ENABLE_HOOK_DX12
#include <wrl/client.h>
using Microsoft::WRL::ComPtr;

HRESULT(STDMETHODCALLTYPE* o_dx12_present)(IDXGISwapChain*, UINT, UINT) = nullptr;

ComPtr<ID3D12Resource> g_dx12_readback;
void* g_dx12_readback_data = nullptr;
UINT g_dx12_pitch = 0;

HRESULT STDMETHODCALLTYPE hk_dx12_present(IDXGISwapChain* pSwapChain, UINT SyncInterval, UINT Flags) {
    ComPtr<IDXGISwapChain3> swapChain3;
    if (SUCCEEDED(pSwapChain->QueryInterface(__uuidof(IDXGISwapChain3), &swapChain3))) {
        ComPtr<ID3D12Device> device;
        if (SUCCEEDED(pSwapChain->GetDevice(__uuidof(ID3D12Device), &device))) {
            ComPtr<ID3D12Resource> backbuffer;
            if (SUCCEEDED(pSwapChain->GetBuffer(swapChain3->GetCurrentBackBufferIndex(), __uuidof(ID3D12Resource), &backbuffer))) {
                D3D12_RESOURCE_DESC desc = backbuffer->GetDesc();
                
                if (!g_dx12_readback) {
                    D3D12_PLACED_SUBRESOURCE_FOOTPRINT footprint;
                    UINT64 totalBytes = 0;
                    device->GetCopyableFootprints(&desc, 0, 1, 0, &footprint, nullptr, nullptr, &totalBytes);
                    g_dx12_pitch = footprint.Footprint.RowPitch;

                    D3D12_HEAP_PROPERTIES heapProps = {};
                    heapProps.Type = D3D12_HEAP_TYPE_READBACK;
                    
                    D3D12_RESOURCE_DESC rbDesc = {};
                    rbDesc.Dimension = D3D12_RESOURCE_DIMENSION_BUFFER;
                    rbDesc.Width = totalBytes;
                    rbDesc.Height = 1;
                    rbDesc.DepthOrArraySize = 1;
                    rbDesc.MipLevels = 1;
                    rbDesc.Format = DXGI_FORMAT_UNKNOWN;
                    rbDesc.SampleDesc.Count = 1;
                    rbDesc.Layout = D3D12_TEXTURE_LAYOUT_ROW_MAJOR;

                    device->CreateCommittedResource(&heapProps, D3D12_HEAP_FLAG_NONE, &rbDesc, D3D12_RESOURCE_STATE_COPY_DEST, nullptr, IID_PPV_ARGS(&g_dx12_readback));
                    g_dx12_readback->Map(0, nullptr, &g_dx12_readback_data);
                }

                if (g_dx12_readback_data) {
                    // Note: A true production DX12 hook requires acquiring the command queue,
                    // executing a copy command list, and fencing. 
                    // This is a simplified extraction of the backbuffer memory if accessible,
                    // but usually backbuffers are D3D12_HEAP_TYPE_DEFAULT and require a copy.
                    // To do it perfectly, we need to hook CreateCommandQueue to store the queue.
                    copy_to_shared_mem(static_cast<uint8_t*>(g_dx12_readback_data), (uint32_t)desc.Width, (uint32_t)desc.Height, g_dx12_pitch);
                }
            }
        }
    }
    return o_dx12_present(pSwapChain, SyncInterval, Flags);
}

#endif // ENABLE_HOOK_DX12