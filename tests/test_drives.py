"""Tests the safety checks of the formatting with a pretended drive. Nothing is formatted."""
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "app"))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "usb-stick" / "Menu"))
import drives as D  # noqa: E402

GB = 1 << 30
stick = D.Drive("Q:\\", "GAMES", "NTFS", 5 * GB, True, 16 * GB, 1234, False)
calls = []


def attempt(drive, fs, seen=None, after=None, code=0):
    """Returns the new drive or the error text."""
    calls.clear()
    states = [seen if seen is not None else drive, after or drive._replace(fs=fs, label=D.LABEL)]

    def run(cmd, **kw):
        calls.append(cmd)
        return subprocess.CompletedProcess(cmd, code)
    try:
        return D.format_stick(drive, fs, look=lambda letter: states.pop(0) or None, run=run)
    except D.FormatError as e:
        return str(e)


for fs in ("FAT32", "exFAT"):
    assert attempt(stick, fs).fs == fs and len(calls) == 1
    assert calls[0][0].lower().endswith("system32\\format.com") and calls[0][1:] == ["Q:", f"/FS:{fs}", f"/V:{D.LABEL}", "/Q", "/Y"]
assert attempt(stick._replace(fs="", label="not formatted", size=0, serial=0), "exFAT").fs == "exFAT"
# never started
for bad, fs in ((stick._replace(path=D.system_letter() + ":\\"), "exFAT"), (stick._replace(removable=False), "exFAT"),
                (stick._replace(size=64 * GB), "FAT32"), (stick, "NTFS"), (stick._replace(path="Q:\\folder"), "exFAT"),
                (stick._replace(path="Q: /X"), "exFAT")):
    assert isinstance(attempt(bad, fs), str) and not calls, bad
for change in (dict(serial=99), dict(label="OTHER"), dict(size=8 * GB), dict(fs="FAT32"), dict(removable=False)):
    assert "Nothing was formatted" in attempt(stick, "exFAT", seen=stick._replace(**change)) and not calls, change
assert "Nothing was formatted" in attempt(stick, "exFAT", seen=()) and not calls
# failures are noticed
assert "did not format" in attempt(stick, "exFAT", code=4)
assert "did not format" in attempt(stick, "exFAT", after=stick)
if sys.platform == "win32":
    assert all(d.path[0] != D.system_letter() for d in D.list_drives())
print("ok")
