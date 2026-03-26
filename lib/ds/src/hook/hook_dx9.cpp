#include "hook_dx9.h"
#include "shared_mem.h"

#ifdef ENABLE_HOOK_DX9

HRESULT(STDMETHODCALLTYPE* o_dx9_endscene)(IDirect3DDevice9*) = nullptr;

HRESULT STDMETHODCALLTYPE hk_dx9_endscene(IDirect3DDevice9* pDevice) {
    IDirect3DSurface9* pBackBuffer = nullptr;
    if (SUCCEEDED(pDevice->GetBackBuffer(0, 0, D3DBACKBUFFER_TYPE_MONO, &pBackBuffer))) {
        D3DSURFACE_DESC desc;
        pBackBuffer->GetDesc(&desc);

        IDirect3DSurface9* pStagingSurface = nullptr;
        if (SUCCEEDED(pDevice->CreateOffscreenPlainSurface(desc.Width, desc.Height, desc.Format, D3DPOOL_SYSTEMMEM, &pStagingSurface, nullptr))) {
            if (SUCCEEDED(pDevice->GetRenderTargetData(pBackBuffer, pStagingSurface))) {
                D3DLOCKED_RECT locked;
                if (SUCCEEDED(pStagingSurface->LockRect(&locked, nullptr, D3DLOCK_READONLY))) {
                    copy_to_shared_mem(static_cast<uint8_t*>(locked.pBits), desc.Width, desc.Height, locked.Pitch);
                    pStagingSurface->UnlockRect();
                }
            }
            pStagingSurface->Release();
        }
        pBackBuffer->Release();
    }
    return o_dx9_endscene(pDevice);
}

#endif // ENABLE_HOOK_DX9