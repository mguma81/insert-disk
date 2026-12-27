"""Builds a menu from made-up, empty files in a temporary folder and checks the result."""
import shutil
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

STICK = Path(__file__).resolve().parent.parent / "usb-stick"
GAMES = ("A/Arkanoid.adf", "A/Another World/Another World A.adf", "A/Another World/Another World B.adf",
         "Z/Zool (AGA).adf", "0-9/1943.adf", "L/Lotus (Disk 1 of 2).adf")


def disk_file(img, name):
    """Contents of a file in the root of an AmigaDOS OFS image."""
    long = lambda block, i: struct.unpack_from(">I", img, block * 512 + 4 * i)[0]
    for i in range(6, 78):
        block = long(880, i)
        while block:
            pos = block * 512 + 432
            if img[pos + 1:pos + 1 + img[pos]] == name:
                size, out, ext = long(block, 81), b"", block
                while ext:
                    for j in range(long(ext, 2)):
                        out += img[long(ext, 77 - j) * 512 + 24:][:488]
                    ext = long(ext, 126)
                return out[:size]
            block = long(block, 124)
    raise AssertionError(f"{name} is not on the disk")


def run(root):
    r = subprocess.run([sys.executable, str(root / "Menu/menu.py"), str(root)], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    return r.stdout


with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp) / "stick"
    shutil.copytree(STICK, root)
    for name in GAMES:
        p = root / "ADF" / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.touch()
    out = run(root)
    assert "Amiga 500: 4 games" in out and "Amiga 1200: 5 games" in out, out
    for m in ("a500", "a1200"):
        img = (root / f"ADF/menu-{m}.adf").read_bytes()
        assert len(img) == 901120 and img[:4] == b"DOS\0"
        total = 0
        for (v,) in struct.iter_unpack(">I", img[:1024]):
            total += v
            total = (total & 0xFFFFFFFF) + (total >> 32)
        assert total == 0xFFFFFFFF, "boot block checksum"
        prg = (root / f"ADF/menu-{m}.prg").read_bytes()
        assert disk_file(img, b"menu") == prg and f"GAMES:menu-{m}.prg".encode() in disk_file(img, b"start")
        assert b"GAMES:A/Another World/" in prg and (b"Zool" in prg) == (m == "a1200")
    fav = root / "Favourites/favourites.dat"
    assert fav.read_bytes()[:4] == b"FAV1" and len(fav.read_bytes()) == 2048 and (root / "Saves").is_dir()
    # changes in games.txt and existing favourites survive the next run
    games = root / "Menu/games.txt"
    text = games.read_text("utf-8-sig")
    assert "| both | ADF/A/Arkanoid.adf" in text and "| A1200 | ADF/Z/Zool (AGA).adf" in text, text
    games.write_text(text.replace("| Arkanoid |", "| My Arkanoid |"), "utf-8-sig")
    fav.write_bytes(b"FAV1" + bytes(2043) + b"\1")
    run(root)
    assert "| My Arkanoid |" in games.read_text("utf-8-sig") and fav.read_bytes()[-1] == 1
print("ok")
