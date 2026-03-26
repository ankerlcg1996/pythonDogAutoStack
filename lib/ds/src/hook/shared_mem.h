#pragma once
#include <Windows.h>
#include <string>
#include <stdint.h>

#pragma pack(push, 1)
struct FrameInfo {
    uint64_t hwnd;
    uint32_t frame_id;
    uint32_t time;
    uint32_t width;
    uint32_t height;
    uint32_t chk;
};
#pragma pack(pop)

class shared_mem_writer {
    HANDLE handle = nullptr;
    void* view = nullptr;
    size_t current_size = 0;

public:
    shared_mem_writer() = default;
    ~shared_mem_writer() { close(); }

    void close();
    bool open(const std::wstring& name, size_t size);

    template <typename T>
    T* data() const { return static_cast<T*>(view); }
};

extern shared_mem_writer g_shmem;
extern std::wstring g_shmem_name;

void init_shared_mem(HWND hwnd);
void copy_to_shared_mem(const uint8_t* src, uint32_t width, uint32_t height, uint32_t pitch);
