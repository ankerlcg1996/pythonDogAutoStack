#include "hook_dx11.h"
#include "shared_mem.h"

#ifdef ENABLE_HOOK_DX11

HRESULT(STDMETHODCALLTYPE* o_dx11_present)(IDXGISwapChain*, UINT, UINT) = nullptr;

HRESULT STDMETHODCALLTYPE hk_dx11_present(IDXGISwapChain* pSwapChain, UINT SyncInterval, UINT Flags) {
    ID3D11Texture2D* pBackBuffer = nullptr;
    if (SUCCEEDED(pSwapChain->GetBuffer(0, __uuidof(ID3D11Texture2D), (LPVOID*)&pBackBuffer))) {
        D3D11_TEXTURE2D_DESC desc;
        pBackBuffer->GetDesc(&desc);

        ID3D11Device* pDevice = nullptr;
        pSwapChain->GetDevice(__uuidof(ID3D11Device), (void**)&pDevice);

        if (pDevice) {
            ID3D11DeviceContext* pContext = nullptr;
            pDevice->GetImmediateContext(&pContext);

            if (pContext) {
                D3D11_TEXTURE2D_DESC staging_desc = desc;
                staging_desc.BindFlags = 0;
                staging_desc.MiscFlags = 0;
                staging_desc.Usage = D3D11_USAGE_STAGING;
                staging_desc.CPUAccessFlags = D3D11_CPU_ACCESS_READ;

                ID3D11Texture2D* pStagingTexture = nullptr;
                if (SUCCEEDED(pDevice->CreateTexture2D(&staging_desc, nullptr, &pStagingTexture))) {
                    pContext->CopyResource(pStagingTexture, pBackBuffer);
                    D3D11_MAPPED_SUBRESOURCE mapped;
                    if (SUCCEEDED(pContext->Map(pStagingTexture, 0, D3D11_MAP_READ, 0, &mapped))) {
                        copy_to_shared_mem(static_cast<uint8_t*>(mapped.pData), desc.Width, desc.Height, mapped.RowPitch);
                        pContext->Unmap(pStagingTexture, 0);
                    }
                    pStagingTexture->Release();
                }
                pContext->Release();
            }
            pDevice->Release();
        }
        pBackBuffer->Release();
    }
    return o_dx11_present(pSwapChain, SyncInterval, Flags);
}

#endif // ENABLE_HOOK_DX11