#pragma once
#include "config.h"
#include <commdlg.h>
#include <shlobj.h>
#include <shobjidl.h> // IFileDialog

#ifdef ENABLE_HOOK_FILE

namespace file_hook {
    void setup();
    void shutdown();
    void set_override_path(const wchar_t* path);
}

#endif
