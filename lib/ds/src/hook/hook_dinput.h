#pragma once
#include "config.h"

#ifdef ENABLE_HOOK_DINPUT8
#define DIRECTINPUT_VERSION 0x0800
#include <dinput.h>

namespace dinput_hook {
    void setup();
    void shutdown();
}
#endif
