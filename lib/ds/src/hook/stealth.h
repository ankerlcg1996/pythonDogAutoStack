#pragma once
#include <Windows.h>

namespace stealth {
    // 注入后调用此函数，将自己从模块列表中抹除
    void hide_module(HMODULE hModule);
}
