#pragma once
#include "config.h"

#ifdef ENABLE_HOOK_DX12
#include <d3d12.h>
#include <dxgi1_4.h>

extern HRESULT(STDMETHODCALLTYPE* o_dx12_present)(IDXGISwapChain*, UINT, UINT);
HRESULT STDMETHODCALLTYPE hk_dx12_present(IDXGISwapChain* pSwapChain, UINT SyncInterval, UINT Flags);

#endif // ENABLE_HOOK_DX12