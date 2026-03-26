#pragma once
#include "config.h"

#ifdef ENABLE_HOOK_DX9
#include <d3d9.h>

extern HRESULT(STDMETHODCALLTYPE* o_dx9_endscene)(IDirect3DDevice9*);
HRESULT STDMETHODCALLTYPE hk_dx9_endscene(IDirect3DDevice9* pDevice);

#endif // ENABLE_HOOK_DX9