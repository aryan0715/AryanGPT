"""Read the macOS VM pressure signal without shelling out per token."""

import ctypes
import sys

_libc = ctypes.CDLL(None) if sys.platform == "darwin" else None


def level():
    if _libc is None:
        return 0
    value = ctypes.c_int()
    size = ctypes.c_size_t(ctypes.sizeof(value))
    rc = _libc.sysctlbyname(
        b"kern.memorystatus_vm_pressure_level",
        ctypes.byref(value),
        ctypes.byref(size),
        None,
        0,
    )
    return value.value if rc == 0 else 0
