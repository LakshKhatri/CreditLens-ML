"""Test-only synthetic input to an isolated hidden launcher console."""
import ctypes
from ctypes import wintypes as w
import sys

kernel = ctypes.WinDLL("kernel32", use_last_error=True)
kernel.AttachConsole.argtypes = [w.DWORD]
kernel.AttachConsole.restype = w.BOOL
kernel.CreateFileW.argtypes = [w.LPCWSTR, w.DWORD, w.DWORD, ctypes.c_void_p, w.DWORD, w.DWORD, w.HANDLE]
kernel.CreateFileW.restype = w.HANDLE
kernel.SetConsoleCtrlHandler.argtypes = [ctypes.c_void_p, w.BOOL]
kernel.GenerateConsoleCtrlEvent.argtypes = [w.DWORD, w.DWORD]
kernel.CloseHandle.argtypes = [w.HANDLE]

class Char(ctypes.Union):
    _fields_ = [("unicode", w.WCHAR), ("ascii", ctypes.c_char)]
class Key(ctypes.Structure):
    _fields_ = [("down", w.BOOL), ("repeat", w.WORD), ("vk", w.WORD),
                ("scan", w.WORD), ("char", Char), ("modifiers", w.DWORD)]
class Event(ctypes.Union):
    _fields_ = [("key", Key), ("padding", ctypes.c_byte * 16)]
class Record(ctypes.Structure):
    _fields_ = [("kind", w.WORD), ("event", Event)]

kernel.FreeConsole()
if not kernel.AttachConsole(int(sys.argv[1])):
    raise ctypes.WinError(ctypes.get_last_error())
try:
    if not kernel.SetConsoleCtrlHandler(None, True):
        raise ctypes.WinError(ctypes.get_last_error())
    if sys.argv[2] == "CtrlC":
        if not kernel.GenerateConsoleCtrlEvent(0, 0):
            raise ctypes.WinError(ctypes.get_last_error())
    else:
        handle = kernel.CreateFileW("CONIN$", 0xC0000000, 3, None, 3, 0, None)
        if handle == w.HANDLE(-1).value:
            raise ctypes.WinError(ctypes.get_last_error())
        try:
            records = (Record * 2)()
            for index, down in enumerate((True, False)):
                records[index].kind = 1
                records[index].event.key = Key(down, 1, 0x51, 0, Char(unicode="q"), 0)
            count = w.DWORD()
            kernel.WriteConsoleInputW.argtypes = [w.HANDLE, ctypes.POINTER(Record), w.DWORD, ctypes.POINTER(w.DWORD)]
            if not kernel.WriteConsoleInputW(handle, records, 2, ctypes.byref(count)) or count.value != 2:
                raise ctypes.WinError(ctypes.get_last_error())
        finally:
            kernel.CloseHandle(handle)
finally:
    kernel.FreeConsole()
print(f"Injected {sys.argv[2]} into isolated launcher console.")
