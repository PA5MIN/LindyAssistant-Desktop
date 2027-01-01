"""Move MCP configuration from a private pipe to a local Windows clipboard."""
from ctypes import WinDLL, c_void_p, c_size_t, memmove
from ctypes.wintypes import BOOL, DWORD, HANDLE, HWND, LPCWSTR, UINT
import sys
import time


def bind(dll, name, result, *args):
    func = getattr(dll, name)
    func.restype, func.argtypes = result, args
    return func


user = WinDLL("user32")
kernel = WinDLL("kernel32")
allocate = bind(kernel, "GlobalAlloc", HANDLE, UINT, c_size_t)
lock = bind(kernel, "GlobalLock", c_void_p, HANDLE)
unlock = bind(kernel, "GlobalUnlock", BOOL, HANDLE)
free = bind(kernel, "GlobalFree", HANDLE, HANDLE)
open_clipboard = bind(user, "OpenClipboard", BOOL, HWND)
close = bind(user, "CloseClipboard", BOOL)
empty = bind(user, "EmptyClipboard", BOOL)
register = bind(user, "RegisterClipboardFormatW", UINT, LPCWSTR)
put = bind(user, "SetClipboardData", HANDLE, UINT, HANDLE)
sequence = bind(user, "GetClipboardSequenceNumber", DWORD)


def publish(kind, data):
    handle = allocate(2, len(data))
    if not kind or not handle:
        raise OSError()
    try:
        ptr = lock(handle)
        if not ptr:
            raise OSError()
        memmove(ptr, data, len(data))
        unlock(handle)
        if not put(kind, handle):
            raise OSError()
    except BaseException:
        free(handle)
        raise


def main():
    hwnd, action = sys.argv[1:]
    value = sys.stdin.buffer.read().decode("utf-8")
    for _ in range(20):
        if open_clipboard(int(hwnd)):
            break
        time.sleep(0.025)
    else:
        return 1
    try:
        if action == "clear":
            return int(sequence() == int(value) and not empty())
        if action != "copy" or not value or not empty():
            return 1
        try:
            publish(register("ExcludeClipboardContentFromMonitorProcessing"), bytes(4))
            publish(13, (value + "\0").encode("utf-16-le"))
            stamp = sequence()
            if not stamp:
                raise OSError()
            print(stamp)
        except BaseException:
            empty()
            raise
    finally:
        close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
