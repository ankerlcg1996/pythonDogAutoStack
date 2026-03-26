#pragma once
#include "config.h"

#ifdef ENABLE_HOOK_DX11
#include <d3d11.h>
#include <dxgi.h>

extern HRESULT(STDMETHODCALLTYPE* o_dx11_present)(IDXGISwapChain*, UINT, UINT);
HRESULT STDMETHODCALLTYPE hk_dx11_present(IDXGISwapChain* pSwapChain, UINT SyncInterval, UINT Flags);

#endif // ENABLE_HOOK_DX11