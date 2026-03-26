#include <ntddk.h>
#include <ntddkbd.h>

// 键盘过滤器结构体
typedef struct _DEVICE_EXTENSION {
    PDEVICE_OBJECT LowerDevice;
} DEVICE_EXTENSION, *PDEVICE_EXTENSION;

// 键盘输入数据包处理函数
NTSTATUS KeyboardReadCompletion(PDEVICE_OBJECT DeviceObject, PIRP Irp, PVOID Context) {
    UNREFERENCED_PARAMETER(DeviceObject);
    UNREFERENCED_PARAMETER(Context);

    if (NT_SUCCESS(Irp->IoStatus.Status)) {
        PKEYBOARD_INPUT_DATA data = (PKEYBOARD_INPUT_DATA)Irp->AssociatedIrp.SystemBuffer;
        ULONG num_keys = (ULONG)Irp->IoStatus.Information / sizeof(KEYBOARD_INPUT_DATA);

        for (ULONG i = 0; i < num_keys; i++) {
            // 这里就是键盘 HOOK 的地方
            // data[i].MakeCode 是扫描码
            // 我们可以修改它，或者记录它
            DbgPrint("Key pressed: %X\n", data[i].MakeCode);
        }
    }

    if (Irp->PendingReturned)
        IoMarkIrpPending(Irp);

    return Irp->IoStatus.Status;
}

// 驱动模拟键盘输入的方法：构造一个 IRP 并发送
// 或者更简单地，直接调用 kbdclass 导出的服务回调（生产级推荐）
void InjectKeyboardKey(USHORT scan_code, BOOLEAN down) {
    KEYBOARD_INPUT_DATA data;
    data.MakeCode = scan_code;
    data.Flags = down ? KEY_MAKE : KEY_BREAK;
    // 调用导出的 ServiceCallback (需要先定位该函数地址)
}
