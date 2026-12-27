"""The "Amiga+F8" hint on the original Kickstart insert-disk screen (Amiga 500 and 1200).

Makes the disks 000-insert-a500.adf and 000-insert-a1200.adf. Kickstart reads their boot
sector, which calls Kickstart's own routine that draws the insert-disk screen, adds the text
in an empty place and returns to Kickstart as if the disk was not bootable.
Kickstart then waits for a disk as always.
 - 1.3 (kick34005.A500) reads the disk twice, the text is added the second time,
 - 3.1 (kick40068.A1200) reads it once and keeps the screen pointer in d5 (saved on the stack).
The addresses are valid for these two versions only.

setup_games.py and the Windows program write these disks in the chosen language.
Usage:  python hintdisk.py [main folder]   (also checks the Kickstart files in THEA1200/Kickstarts)
"""
import struct
import sys
from pathlib import Path
import menu as M
import texts

RETURN_ADDR, DRAW, NOT_BOOTABLE = 0xFE85CA, 0xFE8732, 0xFE8600             # Kickstart 1.3
TOP = 184
RETURN_ADDR31, DRAW31, NOT_BOOTABLE31 = 0xF8489E, 0xF849F4, 0xF848B0       # Kickstart 3.1
TOP31, ROWBYTES31 = 34, 70                                          # hires 560 x 145, above the drive


def sector():
    a = M.Asm()
    a.b += b"DOS\0" + bytes(4) + struct.pack(">I", 880)
    # a2 = attempt number (-1, 0, 1...), a4 = this sector, a5 = Kickstart variables, a6 = exec
    a.imm(0x0C00, "l", f"#{RETURN_ADDR}", "(sp)")      # another Kickstart: do not touch anything
    a.bcc("ne", "other")
    a.quick(0, "l", 4, "a7")
    a.move("l", "a2", "d0")
    a.bcc("ne", "back")
    a.one(0x4A00, "l", "4(a5)")                 # the screen is already there
    a.bcc("ne", "back")
    a.one(0x4200, "l", "8(a5)")
    a.jsr(str(DRAW))
    a.one(0x4A00, "l", "4(a5)")                 # library or memory missing
    a.bcc("eq", "back")
    a.one(0x4A00, "l", "8(a5)")
    a.bcc("eq", "back")
    t, font = M.to_screen(texts.tr("Press Amiga+F8: game menu")), M.load_font()
    column = (40 - len(t)) // 2
    a.move("l", "32(a5)", "a1")                 # first bitplane: colour 1, black
    a.lea(f"{TOP * 40 + column}(a1)", 1)
    a.lea("caption(pc)", 0)
    a.moveq(M.CH - 1, 1)
    a.label("scanline")
    a.moveq(len(t) - 1, 0)
    a.label("byte")
    a.move("b", "(a0)+", "(a1)+")
    a.dbra(0, "byte")
    a.lea(f"{40 - len(t)}(a1)", 1)
    a.dbra(1, "scanline")
    a.label("back")
    a.w(0x4EF9)                                 # jmp
    a.l(NOT_BOOTABLE)
    return finish(a, t, font)


def sector31():
    a = M.Asm()
    a.b += b"DOS\0" + bytes(4) + struct.pack(">I", 880)
    a.imm(0x0C00, "l", f"#{RETURN_ADDR31}", "(sp)")    # another Kickstart: do not touch anything
    a.bcc("ne", "other")
    a.quick(0, "l", 4, "a7")                    # d2-d7/a2-a6 stay on the stack
    a.jsr(str(DRAW31))                         # a5 = screen or 0
    a.move("l", "a5", "d0")
    a.move("l", "d0", "12(a7)")                 # saved d5
    a.bcc("eq", "back")
    a.one(0x4A00, "l", "(a5)")                  # no graphics library
    a.bcc("eq", "back")
    t, font = M.to_screen(texts.tr("Press Amiga+F8: game menu")), M.load_font()
    a.lea("220(a5)", 2)                         # first bitplanes of both animation bitmaps
    a.moveq(1, 2)
    a.label("bitmap")
    a.move("l", "(a2)", "a1")
    a.lea(f"{TOP31 * ROWBYTES31 + ROWBYTES31 - 1 - len(t)}(a1)", 1)
    a.lea("caption(pc)", 0)
    a.moveq(M.CH - 1, 1)
    a.label("scanline")
    a.moveq(len(t) - 1, 0)
    a.label("byte")
    a.move("b", "(a0)+", "(a1)+")
    a.dbra(0, "byte")
    a.lea(f"{ROWBYTES31 - len(t)}(a1)", 1)
    a.dbra(1, "scanline")
    a.lea("40(a2)", 2)
    a.dbra(2, "bitmap")
    a.label("back")
    a.w(0x4CDF, 0x7CFC)                         # movem.l (sp)+,d2-d7/a2-a6
    a.w(0x4EF9)                                 # jmp
    a.l(NOT_BOOTABLE31)
    return finish(a, t, font)


def finish(a, t, font):
    a.label("other")
    a.moveq(-1, 0)
    a.rts()
    a.label("caption")
    for y in range(M.CH):
        a.b += bytes(font[c * M.CH + y] for c in t)
    b = bytearray(a.done())
    assert len(b) <= 1024
    b += bytes(1024 - len(b))
    s = 0
    for v in struct.unpack(">256I", b):
        s += v
        s = (s & 0xFFFFFFFF) + (s >> 32)
    b[4:8] = struct.pack(">I", s ^ 0xFFFFFFFF)
    return bytes(b)


def disks():
    """{file name: contents} in the chosen language."""
    return {"000-insert-a500.adf": sector() + bytes(901120 - 1024), "000-insert-a1200.adf": sector31() + bytes(901120 - 1024)}


def main(folder):
    texts.set_language(texts.read_language(Path(__file__).resolve().parent) or "en")
    kick = folder / "THEA1200/Kickstarts"
    for file, base_addr, patterns, build, name in (
        ("kick34005.A500", 0xFC0000, ((RETURN_ADDR - 4, "4eac000c4a80"), (DRAW, "43faffbc7000"),
                                      (NOT_BOOTABLE, "d5fc00000001")), sector, "a500"),
        ("kick40068.A1200", 0xF80000, ((RETURN_ADDR31 - 8, "48e73f3e4ea8000c4cdf7cfc"), (DRAW31, "48e73f3a203c"),
                                       (NOT_BOOTABLE31, "224b337c0009")), sector31, "a1200")):
        rom = (kick / file).read_bytes()
        for adr, pattern in patterns:
            assert rom[adr - base_addr:].startswith(bytes.fromhex(pattern)), "another Kickstart: " + file
        p = folder / f"ADF/000-insert-{name}.adf"
        p.write_bytes(build() + bytes(901120 - 1024))
        print(p)


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent)
