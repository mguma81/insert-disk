"""Builds "Insert Disk.exe" (Windows).  Usage:  pip install pillow pyinstaller  and then  python app/build.py [output folder]"""
import hashlib
import shutil
import sys
import tempfile
from pathlib import Path

import PyInstaller.__main__

HOME = Path(__file__).resolve().parent.parent
out = Path(sys.argv[1] if len(sys.argv) > 1 else HOME / "dist").resolve()
OWN = ("Amiga *.cfg", "Amiga *.adf", "ADF/000-insert-*.adf", "Menu/*.py", "Menu/*.bat", "Menu/genres.txt", "Menu/font.txt")

with tempfile.TemporaryDirectory() as tmp:
    stick = Path(tmp) / "usb-stick"             # only the project's own files, never games lying around here
    for pattern in OWN:
        for p in (HOME / "usb-stick").glob(pattern):
            target = stick / p.relative_to(HOME / "usb-stick")
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(p, target)
    PyInstaller.__main__.run([
        str(HOME / "app" / "insert_disk.py"), "--name", "Insert Disk", "--onefile", "--windowed", "--noconfirm", "--noupx", "--clean",
        "--paths", str(HOME / "usb-stick" / "Menu"), "--paths", str(HOME / "app"), "--add-data", f"{stick};usb-stick", "--add-data", f"{HOME / 'app' / 'icon.png'};app",
        "--icon", str(HOME / "app" / "icon.ico"), "--version-file", str(HOME / "app" / "version.txt"),
        "--distpath", str(out), "--workpath", str(Path(tmp) / "work"), "--specpath", tmp, "--log-level", "WARN"])
exe = out / "Insert Disk.exe"
text = f"{hashlib.sha256(exe.read_bytes()).hexdigest()}  {exe.name}\n"
(out / "SHA256.txt").write_text(text, newline="\n")
print(f"{exe} ({exe.stat().st_size >> 20} MB)\n{text}")
