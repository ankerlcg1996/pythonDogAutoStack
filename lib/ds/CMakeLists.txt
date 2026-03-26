cmake_minimum_required(VERSION 3.21)

project(ds LANGUAGES CXX)

add_library(ds SHARED
    src/ds.cpp
)

add_library(ds_hook SHARED
    src/ds_hook.cpp
    src/hook/shared_mem.cpp
    src/hook/hook_dx9.cpp
    src/hook/hook_dx11.cpp
    src/hook/hook_dx12.cpp
    src/hook/hook_vulkan.cpp
    src/hook/input_hook.cpp
    src/hook/hook_dinput.cpp
    src/hook/hook_file.cpp
    src/hook/stealth.cpp
    op-master/3rd_party/src/kiero.cpp
)

target_include_directories(ds
    PUBLIC
        ${CMAKE_CURRENT_SOURCE_DIR}/include
)

target_include_directories(ds_hook
    PRIVATE
        ${CMAKE_CURRENT_SOURCE_DIR}/src/hook
        ${CMAKE_CURRENT_SOURCE_DIR}/op-master/3rd_party/include
)

target_compile_features(ds PUBLIC cxx_std_20)
target_compile_features(ds_hook PUBLIC cxx_std_20)

# 如果安装了 Vulkan SDK，自动链接它
if(DEFINED ENV{VULKAN_SDK})
    target_include_directories(ds_hook PRIVATE "$ENV{VULKAN_SDK}/Include")
    target_link_libraries(ds_hook PRIVATE "$ENV{VULKAN_SDK}/Lib/vulkan-1.lib")
endif()

target_compile_definitions(ds
    PRIVATE
        WIN32_LEAN_AND_MEAN
        NOMINMAX
)

target_compile_definitions(ds_hook
    PRIVATE
        WIN32_LEAN_AND_MEAN
        NOMINMAX
)

target_link_libraries(ds
    PRIVATE
        d3d11
        dxgi
        dwmapi
        windowsapp
)

target_link_libraries(ds_hook
    PRIVATE
        d3d11
        d3d9
        dxgi
        d3d12
)

if(MSVC)
    target_compile_options(ds PRIVATE /W4 /EHsc)
    target_compile_options(ds_hook PRIVATE /W4 /EHsc)
endif()
