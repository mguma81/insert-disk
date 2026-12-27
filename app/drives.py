"""Finds USB sticks and formats them (Windows only).

Formatting erases everything, so format_stick() refuses anything but the very stick the user has confirmed:
only removable drives, never the Windows drive, and only if serial number, name and size are still the same.
"""
import ctypes
import os
import re
import subprocess
from collections import namedtuple

from texts import tr

Drive = namedtuple("Drive", "path label fs free removable size serial gpt")
LABEL = "INSERTDISK"
FAT32_LIMIT = 32 << 30                          # Windows does not make bigger FAT32 volumes reliably


class FormatError(Exception):
    """An error to be shown to the user as it is."""


def kernel():
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.CreateFileW.restype = ctypes.c_void_p
    k.CreateFileW.argtypes = [ctypes.c_wchar_p, ctypes.c_uint32, ctypes.c_uint32, ctypes.c_void_p, ctypes.c_uint32,
                              ctypes.c_uint32, ctypes.c_void_p]
    k.DeviceIoControl.argtypes = [ctypes.c_void_p, ctypes.c_uint32, ctypes.c_void_p, ctypes.c_uint32, ctypes.c_void_p,
                                  ctypes.c_uint32, ctypes.c_void_p, ctypes.c_void_p]
    k.CloseHandle.argtypes = [ctypes.c_void_p]
    return k


def system_letter():
    return (os.environ.get("SystemRoot") or os.environ.get("SystemDrive") or "C:")[:1].upper()


def is_gpt(k, letter):
    """The console finds only sticks with the older MBR partition table. No rights are needed to ask."""
    h = k.CreateFileW(f"\\\\.\\{letter}:", 0, 3, None, 3, 0, None)
    if h in (None, ctypes.c_void_p(-1).value):
        return False
    try:
        out, got = ctypes.create_string_buffer(256), ctypes.c_uint32()
        ok = k.DeviceIoControl(h, 0x00070048, None, 0, out, 256, ctypes.byref(got), None)     # GET_PARTITION_INFO_EX
        return bool(ok) and int.from_bytes(out.raw[:4], "little") == 1
    finally:
        k.CloseHandle(h)


def describe(letter):
    """Drive or None. A stick without a readable format has fs ''."""
    k, path = kernel(), f"{letter}:\\"
    kind = k.GetDriveTypeW(path)
    if letter == system_letter() or kind not in (2, 3):         # removable, fixed
        return None
    label, fs, serial = ctypes.create_unicode_buffer(64), ctypes.create_unicode_buffer(32), ctypes.c_uint32()
    if not k.GetVolumeInformationW(path, label, 64, ctypes.byref(serial), None, None, fs, 32):
        if kind != 2 or ctypes.get_last_error() != 1005:        # 1005: there is a stick, but no known format
            return None
        return Drive(path, "not formatted", "", 0, True, 0, 0, is_gpt(k, letter))
    free, size = ctypes.c_uint64(), ctypes.c_uint64()
    if not k.GetDiskFreeSpaceExW(path, None, ctypes.byref(size), ctypes.byref(free)):
        return None
    return Drive(path, label.value, fs.value, free.value, kind == 2, size.value, serial.value, is_gpt(k, letter))


def list_drives():
    """USB sticks first, then other FAT32 and exFAT drives; never the Windows drive."""
    k = kernel()
    old = k.SetErrorMode(1)                     # no "insert a disk" boxes from Windows
    try:
        mask = k.GetLogicalDrives()
        found = [describe(chr(65 + i)) for i in range(26) if mask >> i & 1]
    finally:
        k.SetErrorMode(old)
    return sorted((d for d in found if d and (d.removable or d.fs.upper() in ("FAT32", "EXFAT"))), key=lambda d: not d.removable)


def why_not(drive, fs):
    """Reason why this drive must not be formatted like this, or ''."""
    if not re.fullmatch(r"[A-Z]:\\", drive.path) or drive.path[0] == system_letter():
        return tr("This drive must not be formatted.")
    if not drive.removable:
        return tr("Only removable USB sticks can be formatted here.")
    if fs not in ("FAT32", "exFAT"):
        return tr("Choose FAT32 or exFAT.")
    if fs == "FAT32" and drive.size > FAT32_LIMIT:
        return tr("This stick is bigger than 32 GB: use exFAT.")
    return ""


def format_stick(drive, fs, look=describe, run=subprocess.run):
    """Quick format with the Windows tool. drive is what the user saw and confirmed."""
    reason = why_not(drive, fs)
    if reason:
        raise FormatError(reason)
    now = look(drive.path[0])
    same = now and (now.removable, now.serial, now.label, now.size, now.fs) == (True, drive.serial, drive.label, drive.size, drive.fs)
    if not same:
        raise FormatError(tr("The stick has been changed or removed. Nothing was formatted. Choose it again."))
    tool = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "format.com")
    try:
        r = run([tool, drive.path[:2], f"/FS:{fs}", f"/V:{LABEL}", "/Q", "/Y"], input=b"\r\n", capture_output=True, timeout=600,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except (OSError, subprocess.TimeoutExpired) as e:
        raise FormatError(tr("Windows could not format the stick.")) from e
    new = look(drive.path[0])
    if r.returncode or not new or new.fs.upper() != fs.upper() or new.label.upper() != LABEL:
        raise FormatError(tr("Windows did not format the stick. Close programs that use it and check that it is not write-protected, "
                             "or press Windows format."))
    return new


def windows_dialog(drive, window=0):
    """Opens the format window of Windows itself, as a second way."""
    if why_not(drive, "exFAT"):
        return
    ctypes.windll.shell32.SHFormatDrive(ctypes.c_void_p(window), ord(drive.path[0]) - 65, 0xFFFF, 0)
