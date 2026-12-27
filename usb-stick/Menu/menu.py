"""Builds the game menu disks for THEA1200 (Amiga 500 and Amiga 1200).

Usage:  python menu.py [main folder, e.g. E:\\]
Without a parameter it looks for a USB stick with the folders ADF and THEA1200;
if there is none, it uses the parent folder (the one that holds the Menu folder).
Genres and titles can be corrected in games.txt; the default genres are in genres.txt.
Pictures of the games: pictures.txt and the folder "Game pictures" next to the Menu folder.
"""
import re, struct, string, sys, textwrap, unicodedata, zlib
from pathlib import Path

import pictures
import texts
from pictures import W, H, RECORD
from texts import tr

HERE = Path(__file__).resolve().parent
GAME_LIST = HERE / "games.txt"
GENRES = HERE / "genres.txt"
FONT = HERE / "font.txt"
FAVS_FILE = "FAVS:favourites.dat"            # Favourites folder on the stick, writable (filesystem2 in the .cfg)
MAX_FAVS = 510                       # the file is always 2048 bytes: "FAV1", count, 0, CRC32 sums of the paths
EMPTY_FAVS = b"FAV1" + bytes(4 + 4 * MAX_FAVS)
GAMES_VOL = "GAMES:"                       # ADF folder on the stick (filesystem2 in the .cfg files)
EXT = {".adf", ".adz", ".dms", ".ipf"}
SKIP = {"000-insert-a500.adf", "000-insert-a1200.adf", "menu-a500.adf", "menu-a1200.adf"}
COLS, ROWS, CH = 40, 21, 12         # text grid 40x21, 8x12 characters
FIRST, PER_PAGE = 2, 16             # rows with games
PANEL, PANEL_W, TITLE_LEN = 21, W // 8, 19  # preview column, its width in characters, title length in a list
PLANE = 256 * COLS                   # one bitplane
PIC_ROWS = H // CH                     # text rows covered by the picture
PREVIEW_DELAY = 12                         # frames without movement before the preview is loaded
SAVES = "SAVES:"                     # Saves folder on the stick; Amiga+F6 writes current-A500.uss, the menu names it after the game
SAVE_ICON = 1                            # code of the floppy symbol: the game has a saved state
PREVIEWS = "GAMES:previews.dat"           # game pictures; made by pictures.py


# ---------------------------------------------------------------- game list
def describe(name):
    """(title, disk number) from a file name."""
    stem = Path(name).stem
    m = re.search(r"\(Dis[ck] (\w+)(?: of \w+)?\)", stem, re.I)
    if not m:
        m = re.search(r"\)\s*([A-H])$", stem)
    num = 1
    if m:
        t = m.group(1)
        num = int(t) if t.isdigit() else ord(t[0].upper()) - 64
    return re.split(r"\s*[(\[]", stem)[0].strip(" _-") or stem, num


def genre_rules():
    names, out = {}, []
    for line in GENRES.read_text("utf-8-sig").splitlines():
        if line.startswith("@ "):
            names[line[2]] = line[4:].strip()
        elif line[:1] in names and line[1:2] == " ":
            out += [(x.strip().lower(), names[line[0]]) for x in line[2:].split("|") if x.strip()]
    return sorted(out, key=lambda r: -len(r[0]))


def genre_of(name, reg):
    n = name.lower()
    return next((genre for prefix, genre in reg if n.startswith(prefix)), "Other")


def to_ascii(s):
    """The menu font has only ASCII characters, so accents are dropped."""
    s = s.translate(str.maketrans("łŁøØđĐ\u2018\u2019\u201c\u201d\u2013\u2014", "lLoOdD''\"\"--")).replace("ß", "ss")
    return unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()


def to_screen(s):
    """Bytes for the font: Polish letters stay, other accents are dropped."""
    return b"".join(c.encode("cp852") if c < "\x7f" or c in "ąćęłńóśźżĄĆĘŁŃÓŚŹŻ" else to_ascii(c).encode("ascii") or b"?" for c in s)


def plain_text(s):
    """Text for sorting and comparing."""
    return to_ascii(s).lower()


def scan(root):
    """One entry per game: path of the first disk and the number of disks."""
    games, reg = {}, genre_rules()
    adf_dir = root / "ADF"
    for p in sorted(adf_dir.rglob("*")):
        if p.suffix.lower() not in EXT or p.name.lower() in SKIP or not p.is_file():
            continue
        parts = p.relative_to(adf_dir).parts
        title, num = describe(p.name)
        key = (p.parent, title.lower())
        if len(parts) > 1 and re.fullmatch(r"[A-Za-z]|0-9", parts[0]):
            key = p.parent if len(parts) > 2 else p      # folder = game, loose file = game
            if len(parts) > 2 and not re.search(r"\(Dis[ck] \w+", p.stem, re.I):
                title = describe(p.parent.name + ".adf")[0]
                rest = p.stem[len(p.parent.name):] if p.stem.startswith(p.parent.name) else p.stem
                m = re.search(r"(?:^|\) )\s*([A-K])(?: |$)", rest)
                num = ord(m[1]) - 64 if m else 1 if not rest else 90
                if not rest:
                    num = 0
        games.setdefault(key, (title, {}))[1].setdefault(num, []).append(p)
    out = {}
    for key, (title, disks) in games.items():
        # of several versions of the same disk take the one with the shortest name
        p = min(disks[min(disks)], key=lambda q: (len(q.name), q.name))
        m = re.search(r" of (\d+)\)", p.name, re.I)
        numbered = [n for n in disks if 0 < n < 90]
        total = int(m.group(1)) if m else len(disks)
        rel = p.relative_to(root).as_posix()
        missing = [str(n) for n in range(1, max(numbered + [total if m else 0]) + 1) if n not in disks]
        if missing and 0 not in disks:
            print(tr("WARNING: {title}: missing disk {disks}", title=title, disks=", ".join(missing)))
        out[rel] = dict(genre=genre_of(p.stem, reg), title=title, amiga="A1200" if "(AGA)" in p.name else "both",
                        file=rel, disks=total)
    count = {}
    for g in out.values():
        count.setdefault(plain_text(g["title"]), []).append(g)
    for lst in count.values():
        for g in lst if len(lst) > 1 else ():   # same title: add the publisher
            m = re.search(r"\((?!\d{4}|Dis[ck])[^)]*\)", Path(g["file"]).stem)
            if m:
                g["title"] += " " + m[0]
    return out


def load_list():
    old = {}
    if GAME_LIST.exists():
        for line in GAME_LIST.read_text("utf-8-sig").splitlines():
            f = [x.strip() for x in line.split("|")]
            if len(f) == 4 and not line.startswith("#"):
                old[f[3]] = dict(genre=texts.english(f[0]), title=f[1], amiga=texts.english(f[2]), file=f[3])
    return old


def save_list(games):
    head = (tr("# genre | title in the menu | amiga (A500, A1200 or both) | file") + "\n"
            + tr("# You can change the first three columns. Then run menu.py again (Refresh menu.bat)") + "\n")
    rows = [f"{tr(g['genre'])} | {g['title']} | {tr(g['amiga'])} | {g['file']}"
            for g in sorted(games, key=lambda g: (plain_text(tr(g["genre"])), plain_text(g["title"])))]
    GAME_LIST.write_text(head + "\n".join(rows) + "\n", "utf-8-sig")


# ---------------------------------------------------------------- font
def load_font():
    """8x12 characters from font.txt (ASCII, Polish letters and a few symbols; code page 852)."""
    out = bytearray(256 * CH)
    code = row = 0
    for line in FONT.read_text("ascii").splitlines():
        if line.startswith("= "):
            code, row = int(line.split()[1]), 0
        elif line[:1] in "#." and len(line) == 8 and not line.startswith("# "):
            out[code * CH + row] = int(line.replace("#", "1").replace(".", "0"), 2)
            row += 1
    return bytes(out)


# ---------------------------------------------------------------- tiny 68000 assembler
class Asm:
    SZ = {"b": 0, "w": 1, "l": 2}
    CC = dict(ra=0, sr=1, ne=6, eq=7, pl=10, mi=11, ge=12, lt=13)

    def __init__(self):
        self.b, self.lab, self.fix = bytearray(), {}, []

    def w(self, *v):
        for x in v:
            self.b += struct.pack(">H", x & 0xFFFF)

    def l(self, *v):
        for x in v:
            self.b += struct.pack(">I", x & 0xFFFFFFFF)

    def label(self, n):
        assert n not in self.lab, n
        self.lab[n] = len(self.b)

    def ea(self, s, sz="w"):
        """returns (mode<<3|register, data)"""
        if s[0] == "#":
            v = int(s[1:], 0)
            if sz == "l":
                return 0o74, struct.pack(">I", v & 0xFFFFFFFF)
            return 0o74, struct.pack(">H", v & (0xFF if sz == "b" else 0xFFFF))
        if s == "sp":
            s = "a7"
        s = s.replace("(sp)", "(a7)")
        m = re.fullmatch(r"([da])([0-7])", s)
        if m:
            return (0 if m[1] == "d" else 8) | int(m[2]), b""
        m = re.fullmatch(r"(-?)\(a([0-7])\)(\+?)", s)
        if m:
            return (0o40 if m[1] else 0o30 if m[3] else 0o20) | int(m[2]), b""
        m = re.fullmatch(r"(-?\w+)\(a([0-7])\)", s)
        if m:
            return 0o50 | int(m[2]), struct.pack(">h", int(m[1], 0))
        m = re.fullmatch(r"(\w+)\(pc\)", s)
        if m:
            return 0o72, m[1]
        return 0o71, struct.pack(">I", int(s, 0))

    def ext(self, *xs):
        for x in xs:
            if isinstance(x, str):
                self.fix.append((len(self.b), x))
                x = b"\0\0"
            self.b += x

    def move(self, sz, s, d):
        a, x = self.ea(s, sz)
        b, y = self.ea(d, sz)
        self.w({"b": 1, "w": 3, "l": 2}[sz] << 12 | (b & 7) << 9 | (b >> 3) << 6 | a)
        self.ext(x, y)

    def one(self, base, sz, s):                 # clr/not/tst
        a, x = self.ea(s, sz)
        self.w(base | self.SZ[sz] << 6 | a)
        self.ext(x)

    def imm(self, base, sz, s, d):              # ori/andi/subi/addi/cmpi
        i = self.ea(s, sz)[1]
        a, x = self.ea(d, sz)
        self.w(base | self.SZ[sz] << 6 | a)
        self.ext(i, x)

    def reg(self, base, sz, s, dn):             # add/sub/and/or/cmp <ea>,Dn
        a, x = self.ea(s, sz)
        self.w(base | dn << 9 | self.SZ[sz] << 6 | a)
        self.ext(x)

    def quick(self, sub, sz, n, d):             # addq/subq
        a, x = self.ea(d, sz)
        self.w(0x5000 | (n & 7) << 9 | sub << 8 | self.SZ[sz] << 6 | a)
        self.ext(x)

    def adda(self, sz, s, an):
        a, x = self.ea(s, sz)
        self.w(0xD0C0 | an << 9 | (sz == "l") << 8 | a)
        self.ext(x)

    def lea(self, s, an):
        a, x = self.ea(s)
        self.w(0x41C0 | an << 9 | a)
        self.ext(x)

    def btst(self, n, d):
        a, x = self.ea(d)
        self.w(0x0800 | a, n)
        self.ext(x)

    def bcc(self, cc, lab):
        self.w(0x6000 | self.CC[cc] << 8)
        self.ext(lab)

    def dbra(self, dn, lab):
        self.w(0x51C8 | dn)
        self.ext(lab)

    def moveq(self, n, dn):
        self.w(0x7000 | dn << 9 | n & 0xFF)

    def jsr(self, s):
        a, x = self.ea(s)
        self.w(0x4E80 | a)
        self.ext(x)

    def rts(self):
        self.w(0x4E75)

    def done(self):
        for pos, lab in self.fix:
            struct.pack_into(">h", self.b, pos, self.lab[lab] - pos)
        self.fix = []
        return self.b


FAV_NODE = 1                       # number of the Favourites list
SAVE_NODE = 2                       # number of the Saved games list
SEARCH_NODE = 3                      # number of the list with search results
MAX_SEARCH, SEARCH_DELAY = 20, 4         # length of the typed text; frames of pause in typing before searching
K_BACK, K_F2, K_F3 = 41, 40, 42               # key codes in the chars table (2-27 letters, 28-37 digits)
MERGED = {"Cards and board games": "Cards, board, quiz, learning",    # shown as one list, so that all genres
         "Educational and quizzes": "Cards, board, quiz, learning"}  # fit on the first screen
INFO = 9                            # width of the text "11 disks"
BG, FG, HBG, HFG = 0x0113, 0x0CCD, 0x0F80, 0x0000
PFG = 0x0FC0                        # title below the picture
PBUF = PER_PAGE - PIC_ROWS             # text rows below the picture
COPY_BUF = 65536                       # buffer for copying a saved state


def disk_count(n):
    if texts.language == "pl":
        return f"{n} dyski" if n % 10 in (2, 3, 4) and n // 10 != 1 else f"{n} dysków"
    return f"{n} disk" if n == 1 else f"{n} disks"


def program(font, stat, menus, items, games, letters, code):
    """The menu program; a5 = its start, a6 = custom chips."""
    a = Asm()
    # take over the machine: no system interrupts or DMA
    a.label("base")
    a.lea("base(pc)", 5)
    a.move("l", "0x4", "a6")
    a.lea("dosname(pc)", 1)
    a.moveq(0, 0)
    a.jsr("-552(a6)")                           # OpenLibrary
    a.lea("sys(pc)", 0)
    a.move("l", "d0", "(a0)")
    a.moveq(0, 0)
    a.move("l", "d0", "a1")
    a.jsr("-294(a6)")                           # FindTask(0)
    a.move("l", "d0", "a0")
    a.moveq(-1, 0)
    a.move("l", "d0", "184(a0)")                # pr_WindowPtr: no error requesters
    a.bcc("sr", "clear")
    a.lea("sys(pc)", 0)
    a.move("l", "(a0)", "a6")
    a.lea("picname(pc)", 0)
    a.move("l", "a0", "d1")
    a.move("l", "#1005", "d2")
    a.jsr("-30(a6)")                            # Open: the preview file stays open
    a.lea("pich(pc)", 0)
    a.move("l", "d0", "(a0)")
    a.bcc("sr", "favload")
    a.lea("sys(pc)", 0)
    a.move("l", "(a0)", "a6")
    a.bcc("sr", "svnew")
    a.bcc("sr", "svscan")
    a.moveq(SAVE_NODE, 0)
    a.moveq(1, 2)
    a.bcc("sr", "buildlist")
    a.imm(0x0000, "b", "#0xf8", "0xbfd100")     # switch off the DF0 motor
    a.imm(0x0200, "b", "#0xf7", "0xbfd100")
    a.imm(0x0000, "b", "#0x08", "0xbfd100")
    a.lea("0xdff000", 6)
    a.lea("sys(pc)", 0)
    a.move("w", "2(a6)", "4(a0)")               # DMACONR, INTENAR
    a.move("w", "0x1c(a6)", "6(a0)")
    a.bcc("sr", "takeover")
    a.bcc("sr", "drawall")
    a.bcc("ra", "main")

    a.label("takeover")
    a.lea("0xdff000", 6)
    a.lea("vars(pc)", 4)                        # the system may have caught the key release
    a.one(0x4200, "b", "6(a4)")
    a.move("b", "#0xff", "4(a4)")
    a.move("w", "#0x7fff", "d0")
    for r in ("0x9a", "0x9c", "0x96"):
        a.move("w", "d0", r + "(a6)")
    a.lea("0x142(a6)", 0)
    a.moveq(7, 1)
    a.moveq(0, 0)
    a.label("spr")
    a.move("w", "d0", "(a0)")                   # not CLR: a 68000 would read the register first
    a.quick(0, "l", 8, "a0")
    a.dbra(1, "spr")
    a.lea("regs(pc)", 0)
    a.label("setreg")
    a.move("w", "(a0)+", "d0")
    a.bcc("mi", "regdone")
    a.move("l", "a6", "a1")
    a.adda("w", "d0", 1)
    a.move("w", "(a0)+", "(a1)")
    a.bcc("ra", "setreg")
    a.label("regdone")
    # screen address in the copper list
    a.lea("screenoff(pc)", 0)
    a.move("l", "a5", "d0")
    a.reg(0xD000, "l", "(a0)", 0)
    a.lea("bplptr(pc)", 0)
    a.moveq(4, 1)
    a.label("ptrs")
    a.move("w", "d0", "6(a0)")
    a.w(0x4840)                                 # swap d0
    a.move("w", "d0", "2(a0)")
    a.w(0x4840)
    a.imm(0x0600, "l", f"#{PLANE}", "d0")
    a.lea("8(a0)", 0)
    a.dbra(1, "ptrs")
    a.lea("copper(pc)", 0)
    a.move("l", "a0", "0x80(a6)")
    a.move("w", "d0", "0x88(a6)")
    a.move("w", "#0x8380", "0x96(a6)")
    a.rts()

    a.label("main")
    a.btst(5, "0x1f(a6)")
    a.bcc("eq", "main")
    a.move("w", "#0x20", "0x9c(a6)")
    a.bcc("sr", "input")                        # d0 = pressed: up,down,left,right,fire
    a.lea("vars(pc)", 4)
    a.one(0x4A00, "b", "14(a4)")                # a search is waiting: start after a short pause in typing
    a.bcc("eq", "main1")
    a.one(0x4A00, "b", "8(a4)")
    a.bcc("ne", "main1")
    a.reg(0xB000, "b", "4(a4)", 0)
    a.bcc("ne", "main1")
    a.quick(1, "b", 1, "14(a4)")
    a.bcc("ne", "main1")
    a.bcc("sr", "srnow")
    a.bcc("ra", "main")
    a.label("main1")
    a.one(0x4A00, "b", "d0")
    a.bcc("ne", "moved0")
    a.one(0x4A00, "b", "8(a4)")
    a.bcc("ne", "moved0")
    a.one(0x4A00, "b", "10(a4)")
    a.bcc("eq", "idle")
    a.quick(1, "b", 1, "10(a4)")
    a.bcc("ne", "idle")
    a.bcc("sr", "preview")                      # a moment without movement: show the picture
    a.bcc("sr", "svsync")                        # and put this game's saved state under F7
    a.bcc("ra", "main")
    a.label("moved0")
    a.move("b", f"#{PREVIEW_DELAY}", "10(a4)")
    a.label("idle")
    a.one(0x4A00, "b", "8(a4)")
    a.bcc("ne", "letter")
    a.move("b", "d0", "d1")
    a.move("b", "4(a4)", "d2")
    a.move("b", "d0", "4(a4)")
    a.one(0x4600, "b", "d2")
    a.reg(0xC000, "b", "d0", 2)                 # d2 = newly pressed
    a.imm(0x0200, "b", "#0x0f", "d1")
    a.bcc("eq", "act")
    a.one(0x4A00, "b", "d2")
    a.bcc("ne", "newkey")
    a.quick(1, "b", 1, "5(a4)")                 # repeat while held
    a.bcc("ne", "act")
    a.move("b", "#4", "5(a4)")
    a.move("b", "d1", "d2")
    a.bcc("ra", "act")
    a.label("newkey")
    a.move("b", "#18", "5(a4)")
    a.label("act")
    a.one(0x4A00, "b", "9(a4)")
    a.bcc("ne", "helpkey")
    a.imm(0x0C00, "w", f"#{SEARCH_NODE}", "(a4)")
    a.bcc("ne", "act2")
    a.one(0x4A00, "b", "d2")
    a.bcc("eq", "main")
    a.one(0x4A00, "b", "14(a4)")                # key pressed before the search finished: get current results first
    a.bcc("eq", "act1")
    a.move("w", "d2", "-(sp)")
    a.bcc("sr", "srnow")
    a.move("w", "(sp)+", "d2")
    a.label("act1")
    a.btst(6, "d2")
    a.bcc("ne", "srspace")
    a.bcc("sr", "curnode")
    a.one(0x4A00, "w", "2(a3)")
    a.bcc("ne", "act2")
    a.imm(0x0200, "b", "#0xa4", "d2")           # no results: only back and help
    a.label("act2")
    for bit, lab in enumerate(("up", "down", "left", "right", "fire", "esc", "fav", "help")):
        a.btst(bit, "d2")
        a.bcc("ne", lab)
    a.bcc("ra", "main")

    a.label("up")
    a.bcc("sr", "mark0")
    a.quick(1, "w", 1, "6(a3)")
    a.bcc("pl", "moved")
    a.move("w", "2(a3)", "d0")
    a.quick(1, "w", 1, "d0")
    a.move("w", "d0", "6(a3)")
    a.bcc("ra", "moved")
    a.label("down")
    a.bcc("sr", "mark0")
    a.quick(0, "w", 1, "6(a3)")
    a.move("w", "6(a3)", "d0")
    a.reg(0xB000, "w", "2(a3)", 0)
    a.bcc("lt", "moved")
    a.one(0x4200, "w", "6(a3)")
    a.label("moved")                            # new row or new page
    a.move("w", "6(a3)", "d0")
    a.reg(0x9000, "w", "2(a4)", 0)
    a.bcc("mi", "redraw")
    a.imm(0x0C00, "w", f"#{PER_PAGE}", "d0")
    a.bcc("ge", "redraw")
    a.label("remark")
    a.moveq(1, 3)
    a.bcc("sr", "mark")
    a.bcc("ra", "main")
    a.label("redraw")
    a.bcc("sr", "drawpage")
    a.bcc("ra", "main")

    a.label("left")                             # previous page, or back from the first page
    a.bcc("sr", "mark0")
    a.imm(0x0C00, "w", f"#{PER_PAGE}", "6(a3)")
    a.bcc("lt", "left1")
    a.imm(0x0400, "w", f"#{PER_PAGE}", "6(a3)")
    a.bcc("ra", "redraw")
    a.label("left1")
    a.imm(0x0C00, "b", "#18", "5(a4)")          # only a new key press, not a held key
    a.bcc("ne", "remark")
    a.bcc("ra", "back")
    a.label("esc")
    a.bcc("sr", "mark0")
    a.label("back")
    a.move("w", "4(a3)", "d0")
    a.bcc("mi", "remark")
    a.move("w", "d0", "(a4)")
    a.bcc("ra", "redraw")
    a.label("right")
    a.bcc("sr", "mark0")
    a.move("w", "2(a4)", "d0")
    a.imm(0x0600, "w", f"#{PER_PAGE}", "d0")
    a.reg(0xB000, "w", "2(a3)", 0)
    a.bcc("ge", "remark")                       # this is already the last page
    a.move("w", "6(a3)", "d0")
    a.imm(0x0600, "w", f"#{PER_PAGE}", "d0")
    a.reg(0xB000, "w", "2(a3)", 0)
    a.bcc("lt", "right1")
    a.move("w", "2(a3)", "d0")
    a.quick(1, "w", 1, "d0")
    a.label("right1")
    a.move("w", "d0", "6(a3)")
    a.bcc("ra", "redraw")

    a.label("help")                             # manual: 9(a4) = page number, 0 = closed
    a.bcc("sr", "mark0")
    a.moveq(0, 0)
    a.bcc("sr", "panel")
    a.move("b", "#1", "9(a4)")
    a.label("helpdraw")
    a.lea("vars(pc)", 4)
    a.moveq(0, 0)
    a.move("b", "9(a4)", "d0")
    a.quick(1, "w", 1, "d0")
    a.w(0xC0FC, ROWS * COLS)                    # mulu,d0
    a.lea("helptext(pc)", 0)
    a.adda("l", "d0", 0)
    a.lea("screenoff(pc)", 2)
    a.move("l", "a5", "a1")
    a.adda("l", "(a2)", 1)
    a.moveq(ROWS - 1, 7)
    a.bcc("sr", "text")
    a.bcc("ra", "main")
    a.label("helpkey")
    for bit, lab in ((4, "helpend"), (5, "helpend"), (7, "helpend"), (3, "helpnext"), (1, "helpnext"),
                     (2, "helpprev"), (0, "helpprev")):
        a.btst(bit, "d2")
        a.bcc("ne", lab)
    a.bcc("ra", "main")
    a.label("helpnext")
    a.imm(0x0C00, "b", f"#{len(texts.manual())}", "9(a4)")
    a.bcc("ge", "main")
    a.quick(0, "b", 1, "9(a4)")
    a.bcc("ra", "helpdraw")
    a.label("helpprev")
    a.imm(0x0C00, "b", "#2", "9(a4)")
    a.bcc("lt", "main")
    a.quick(1, "b", 1, "9(a4)")
    a.bcc("ra", "helpdraw")
    a.label("helpend")
    a.one(0x4200, "b", "9(a4)")
    a.bcc("sr", "drawall")
    a.bcc("ra", "main")

    a.label("letter")                           # letter or digit key
    a.moveq(0, 4)
    a.move("b", "8(a4)", "d4")
    a.one(0x4200, "b", "8(a4)")
    a.one(0x4A00, "b", "9(a4)")
    a.bcc("eq", "letter1")
    a.imm(0x0C00, "b", f"#{K_BACK}", "d4")
    a.bcc("eq", "helpend")
    a.bcc("ra", "main")
    a.label("letter1")
    a.imm(0x0C00, "b", f"#{K_F2}", "d4")
    a.bcc("eq", "srstart")
    a.imm(0x0C00, "b", f"#{K_F3}", "d4")
    a.bcc("eq", "favkey")
    a.imm(0x0C00, "w", f"#{SEARCH_NODE}", "(a4)")
    a.bcc("eq", "srkey")
    a.imm(0x0C00, "b", f"#{K_BACK}", "d4")
    a.bcc("eq", "esc")
    a.imm(0x0C00, "b", "#28", "d4")
    a.bcc("lt", "letter2")
    a.moveq(1, 4)                               # digits share one list
    a.label("letter2")
    a.quick(1, "w", 1, "d4")
    a.bcc("sr", "mark0")
    a.one(0x4A00, "w", "(a3)")
    a.bcc("eq", "byletter")
    a.one(0x4A00, "w", "4(a3)")
    a.bcc("ne", "byletter")
    a.moveq(0, 3)                               # genre: first game with this letter or a later one
    a.label("lscan")
    a.move("w", "d3", "d0")
    a.bcc("sr", "item")
    a.bcc("sr", "gamerec")
    a.reg(0xB000, "b", "10(a0)", 4)
    a.bcc("eq", "lfound")
    a.bcc("lt", "lfound")
    a.quick(0, "w", 1, "d3")
    a.reg(0xB000, "w", "2(a3)", 3)
    a.bcc("lt", "lscan")
    a.quick(1, "w", 1, "d3")
    a.label("lfound")
    a.move("w", "d3", "6(a3)")
    a.bcc("ra", "redraw")
    a.label("byletter")
    a.lea("letters(pc)", 0)
    a.adda("w", "d4", 0)
    a.moveq(0, 0)
    a.move("b", "(a0)", "d0")
    a.bcc("eq", "remark")                       # no games with this letter
    a.move("w", "d0", "(a4)")
    a.bcc("sr", "curnode")
    a.one(0x4200, "w", "6(a3)")
    a.bcc("ra", "redraw")

    # ---- search
    a.label("srstart")
    a.bcc("sr", "mark0")
    a.lea("vars(pc)", 4)
    a.move("w", "(a4)", "d3")
    a.moveq(SEARCH_NODE, 0)
    a.bcc("sr", "nodeptr")
    a.imm(0x0C00, "w", f"#{SEARCH_NODE}", "d3")
    a.bcc("eq", "srstart1")
    a.move("w", "d3", "4(a3)")                  # Esc returns to the list from which the search was opened
    a.label("srstart1")
    a.move("w", f"#{SEARCH_NODE}", "(a4)")
    a.one(0x4200, "w", "2(a3)")
    a.one(0x4200, "w", "6(a3)")
    a.one(0x4200, "w", "14(a4)")                # counter and text length
    a.bcc("ra", "redraw")

    a.label("srspace")
    a.lea("vars(pc)", 4)
    a.one(0x4A00, "b", "15(a4)")
    a.bcc("eq", "main")
    a.moveq(32, 4)
    a.bcc("ra", "sradd")
    a.label("srkey")                           # d4 = key code
    a.imm(0x0C00, "b", f"#{K_BACK}", "d4")
    a.bcc("eq", "srdelete")
    a.imm(0x0C00, "b", "#28", "d4")
    a.bcc("lt", "srletter")
    a.imm(0x0400, "b", "#75", "d4")             # +20 in total: digit
    a.label("srletter")
    a.imm(0x0600, "b", "#95", "d4")             # letter
    a.label("sradd")
    a.moveq(0, 0)
    a.move("b", "15(a4)", "d0")
    a.imm(0x0C00, "b", f"#{MAX_SEARCH}", "d0")
    a.bcc("ge", "main")
    a.lea("srtext(pc)", 0)
    a.adda("w", "d0", 0)
    a.move("b", "d4", "(a0)")
    a.quick(0, "b", 1, "15(a4)")
    a.bcc("ra", "srchanged")
    a.label("srdelete")
    a.one(0x4A00, "b", "15(a4)")
    a.bcc("eq", "main")
    a.quick(1, "b", 1, "15(a4)")
    a.label("srchanged")                         # show the text at once, the results after a pause in typing
    a.move("b", f"#{SEARCH_DELAY}", "14(a4)")
    a.move("b", f"#{PREVIEW_DELAY}", "10(a4)")
    a.bcc("sr", "curnode")
    a.move("l", "a5", "a0")
    a.adda("l", "12(a3)", 0)
    a.bcc("sr", "copy40")
    a.bcc("sr", "srput")
    a.moveq(FIRST - 1, 0)
    a.bcc("sr", "putline")
    a.bcc("ra", "main")

    a.label("srput")                           # typed text into linebuf
    a.lea("vars(pc)", 0)
    a.imm(0x0C00, "w", f"#{SEARCH_NODE}", "(a0)")
    a.bcc("ne", "srputend")
    a.moveq(0, 0)
    a.move("b", "15(a0)", "d0")
    a.lea("linebuf(pc)", 1)
    a.lea("10(a1)", 1)
    a.lea("srtext(pc)", 0)
    a.bcc("ra", "srput2")
    a.label("srput1")
    a.move("b", "(a0)+", "(a1)+")
    a.label("srput2")
    a.dbra(0, "srput1")
    a.move("b", "#0x5f", "(a1)")
    a.label("srputend")
    a.rts()

    a.label("footer")                           # two bottom rows: hints or search status
    a.bcc("sr", "curnode")
    a.lea("static(pc)", 0)
    a.lea(f"{19 * COLS}(a0)", 0)
    a.imm(0x0C00, "w", f"#{SEARCH_NODE}", "(a4)")
    a.bcc("ne", "stop1")
    a.lea("srfooter(pc)", 0)
    a.label("stop1")
    a.move("l", "a0", "-(sp)")
    a.bcc("sr", "copy40")
    a.moveq(19, 0)
    a.bcc("sr", "putline")
    a.move("l", "(sp)+", "a0")
    a.lea(f"{COLS}(a0)", 0)                     # normal second line or a prompt to type
    a.bcc("sr", "curnode")
    a.imm(0x0C00, "w", f"#{SEARCH_NODE}", "(a4)")
    a.bcc("ne", "stop3")
    a.one(0x4A00, "b", "15(a4)")
    a.bcc("eq", "stop3")
    a.lea(f"{COLS}(a0)", 0)                     # no such game
    a.one(0x4A00, "w", "2(a3)")
    a.bcc("eq", "stop3")
    a.lea(f"{COLS}(a0)", 0)                     # number of games
    a.bcc("sr", "copy40")
    a.moveq(0, 0)
    a.move("w", "2(a3)", "d0")
    a.lea("linebuf(pc)", 1)
    a.lea("26(a1)", 1)
    a.bcc("sr", "dec")
    a.bcc("ra", "stop4")
    a.label("stop3")
    a.bcc("sr", "copy40")
    a.label("stop4")
    a.moveq(20, 0)
    a.bcc("ra", "putline")

    a.label("srnow")
    a.bcc("sr", "mark0")
    a.bcc("sr", "search")
    a.bcc("ra", "drawpage")

    a.label("search")                           # results for srtext into the SEARCH_NODE list
    a.lea("vars(pc)", 4)
    a.one(0x4200, "b", "14(a4)")
    a.moveq(SEARCH_NODE, 0)
    a.bcc("sr", "nodeptr")
    a.one(0x4200, "w", "2(a3)")
    a.one(0x4200, "w", "6(a3)")
    a.lea("srtext(pc)", 0)                     # split into zero-terminated fragments, an empty one at the end
    a.lea("srfrags(pc)", 1)
    a.moveq(0, 1)
    a.move("b", "15(a4)", "d1")
    a.moveq(1, 2)
    a.bcc("ra", "srsplit3")
    a.label("srsplit1")
    a.move("b", "(a0)+", "d0")
    a.imm(0x0C00, "b", "#0x20", "d0")
    a.bcc("ne", "srsplit2")
    a.one(0x4A00, "b", "d2")
    a.bcc("ne", "srsplit3")
    a.one(0x4200, "b", "(a1)+")
    a.moveq(1, 2)
    a.bcc("ra", "srsplit3")
    a.label("srsplit2")
    a.move("b", "d0", "(a1)+")
    a.moveq(0, 2)
    a.label("srsplit3")
    a.dbra(1, "srsplit1")
    a.one(0x4A00, "b", "d2")
    a.bcc("ne", "srsplit4")
    a.one(0x4200, "b", "(a1)+")
    a.label("srsplit4")
    a.one(0x4200, "b", "(a1)")
    a.lea("srfrags(pc)", 1)
    a.one(0x4A00, "b", "(a1)")
    a.bcc("eq", "srend")
    # game rating: 0 = start of title, 1 = start of a word, 2 = inside a word, 255 = no match
    a.lea("textsoff(pc)", 1)
    a.move("l", "a5", "a0")
    a.adda("l", "(a1)", 0)
    a.bcc("sr", "ratingbuf")                        # a2 = ratings
    a.move("w", f"#{len(games) - 1}", "d6")
    a.moveq(0x7F, 7)
    a.label("srgame")
    a.moveq(0, 5)
    a.moveq(0, 3)
    a.lea("srfrags(pc)", 1)
    a.label("srfrag")
    a.move("b", "(a1)+", "d1")
    a.bcc("eq", "srmatch")
    a.move("l", "a0", "a4")
    a.moveq(3, 4)
    a.label("srscan")
    a.move("b", "(a4)+", "d0")
    a.reg(0xC000, "b", "d7", 0)
    a.bcc("eq", "srfragend")
    a.reg(0xB000, "b", "d1", 0)
    a.bcc("ne", "srscan")
    a.move("l", "a1", "a3")
    a.move("l", "a4", "a6")
    a.label("srcompare")
    a.move("b", "(a3)+", "d2")
    a.bcc("eq", "srhit")
    a.move("b", "(a6)+", "d0")
    a.reg(0xC000, "b", "d7", 0)
    a.reg(0xB000, "b", "d2", 0)
    a.bcc("eq", "srcompare")
    a.bcc("ra", "srscan")
    a.label("srhit")
    a.one(0x4A00, "b", "-1(a4)")
    a.bcc("mi", "srword")
    a.moveq(2, 4)
    a.bcc("ra", "srscan")
    a.label("srword")
    a.moveq(0, 4)
    a.one(0x4A00, "b", "d3")
    a.bcc("ne", "srfragend")
    a.move("l", "a4", "d0")
    a.reg(0x9000, "l", "a0", 0)
    a.quick(1, "l", 1, "d0")
    a.bcc("eq", "srfragend")
    a.moveq(1, 4)
    a.label("srfragend")
    a.imm(0x0C00, "b", "#3", "d4")
    a.bcc("eq", "srnomatch")
    a.reg(0xB000, "b", "d5", 4)
    a.bcc("lt", "srnextfrag")
    a.move("b", "d4", "d5")
    a.label("srnextfrag")
    a.one(0x4A00, "b", "(a1)+")
    a.bcc("ne", "srnextfrag")
    a.moveq(1, 3)
    a.bcc("ra", "srfrag")
    a.label("srnomatch")                           # a4 = already past the text of this game
    a.move("b", "#0xff", "(a2)+")
    a.move("l", "a4", "a0")
    a.dbra(6, "srgame")
    a.bcc("ra", "srcollect")
    a.label("srmatch")
    a.move("b", "d5", "(a2)+")
    a.label("srmatch1")
    a.one(0x4A00, "b", "(a0)+")
    a.bcc("ne", "srmatch1")
    a.dbra(6, "srgame")
    a.label("srcollect")                         # best first, alphabetically within each group
    a.moveq(SEARCH_NODE, 0)
    a.bcc("sr", "nodeptr")
    a.move("l", "a5", "a0")
    a.adda("l", "8(a3)", 0)
    a.moveq(0, 1)
    a.moveq(0, 3)
    a.label("srcoll1")
    a.bcc("sr", "ratingbuf")
    a.moveq(0, 0)
    a.label("srcoll2")
    a.reg(0xB000, "b", "(a2)+", 3)
    a.bcc("ne", "srcoll3")
    a.move("w", "d0", "(a0)+")
    a.quick(0, "w", 1, "d1")
    a.label("srcoll3")
    a.quick(0, "w", 1, "d0")
    a.imm(0x0C00, "w", f"#{len(games)}", "d0")
    a.bcc("lt", "srcoll2")
    a.quick(0, "b", 1, "d3")
    a.imm(0x0C00, "b", "#3", "d3")
    a.bcc("lt", "srcoll1")
    a.move("w", "d1", "2(a3)")
    a.label("srend")
    a.lea("0xdff000", 6)
    a.rts()
    a.label("ratingbuf")                            # a2 = buffer, a0 unchanged
    a.lea("bufoff(pc)", 1)
    a.move("l", "a5", "a2")
    a.adda("l", "(a1)", 2)
    a.rts()

    # enter a list or start a game: change the disk in DF0 and reset the Amiga
    a.label("fire")
    a.bcc("sr", "curnode")
    a.move("w", "6(a3)", "d0")
    a.bcc("sr", "item")
    a.one(0x4A00, "w", "(a3)")
    a.bcc("ne", "game")
    a.move("w", "d0", "d4")
    a.bcc("sr", "nodeptr")
    a.one(0x4A00, "w", "2(a3)")
    a.bcc("eq", "nofav")                        # only Favourites and the like can be empty
    a.bcc("sr", "mark0")
    a.move("w", "d4", "(a4)")
    a.bcc("ra", "redraw")
    a.label("nofav")
    a.lea("msgnone(pc)", 0)
    a.imm(0x0C00, "w", f"#{SAVE_NODE}", "d4")
    a.bcc("ne", "say")
    a.lea("msgsaves(pc)", 0)
    a.label("say")
    a.bcc("sr", "message")
    a.bcc("ra", "main")

    a.label("favkey")                           # F3: like Space, but works in the search too
    a.imm(0x0C00, "w", f"#{SEARCH_NODE}", "(a4)")
    a.bcc("ne", "favkey1")
    a.one(0x4A00, "b", "14(a4)")                # get current results first
    a.bcc("eq", "favkey1")
    a.bcc("sr", "srnow")
    a.label("favkey1")
    a.bcc("sr", "curnode")
    a.one(0x4A00, "w", "2(a3)")
    a.bcc("eq", "main")
    a.bcc("ra", "fav")

    a.label("fav")                              # Space: add to favourites or remove
    a.bcc("sr", "curnode")
    a.one(0x4A00, "w", "(a3)")
    a.bcc("eq", "main")
    a.move("w", "6(a3)", "d0")
    a.bcc("sr", "item")
    a.bcc("sr", "gamerec")
    a.move("l", "12(a0)", "d3")
    a.lea("favbuf(pc)", 2)
    a.moveq(0, 0)
    a.move("w", "4(a2)", "d0")
    a.lea("8(a2)", 1)
    a.move("w", "d0", "d1")
    a.bcc("eq", "favadd")
    a.label("favfind")
    a.reg(0xB000, "l", "(a1)+", 3)
    a.bcc("eq", "favdel")
    a.quick(1, "w", 1, "d1")
    a.bcc("ne", "favfind")
    a.label("favadd")
    a.lea("msgfull(pc)", 4)
    a.imm(0x0C00, "w", f"#{MAX_FAVS}", "d0")
    a.bcc("ge", "favfull")
    a.move("l", "d3", "(a1)")
    a.quick(0, "w", 1, "4(a2)")
    a.move("b", "#1", "11(a0)")
    a.bcc("ra", "favsave")
    a.label("favfull")
    a.move("l", "a4", "a0")
    a.bcc("ra", "say")
    a.label("favdel")                           # the last entry takes the place of the removed one
    a.w(0xE588)                                 # lsl.l #2,d0
    a.move("l", "a2", "a4")
    a.adda("l", "d0", 4)
    a.move("l", "4(a4)", "-(a1)")
    a.one(0x4200, "l", "4(a4)")
    a.quick(1, "w", 1, "4(a2)")
    a.one(0x4200, "b", "11(a0)")
    a.label("favsave")
    a.bcc("sr", "mark0")                        # unmark the old row before the list changes
    a.bcc("sr", "favlist")
    a.bcc("sr", "sysup")
    a.bcc("sr", "favopen")
    a.moveq(0, 5)
    a.move("l", "d0", "d4")
    a.bcc("eq", "favbad")
    a.bcc("sr", "favargs")
    a.jsr("-48(a6)")                            # Write
    a.move("l", "d0", "d5")
    a.move("l", "d4", "d1")
    a.jsr("-36(a6)")                            # Close
    a.label("favbad")
    a.bcc("sr", "takeover")
    a.bcc("sr", "curnode")
    a.move("b", "#0", "7(a4)")
    a.imm(0x0C00, "l", f"#{len(EMPTY_FAVS)}", "d5")
    a.bcc("eq", "favok")
    a.move("b", "#1", "7(a4)")
    a.label("favok")
    a.one(0x4A00, "w", "2(a3)")
    a.bcc("ne", "favdraw")
    a.one(0x4200, "w", "(a4)")                  # last favourite removed: go back to the start
    a.label("favdraw")
    a.bcc("sr", "drawpage")
    a.one(0x4A00, "b", "7(a4)")
    a.bcc("eq", "main")
    a.lea("msgsave(pc)", 0)
    a.bcc("ra", "say")

    a.label("favopen")
    a.lea("favname(pc)", 0)
    a.move("l", "a0", "d1")
    a.move("l", "#1005", "d2")
    a.jsr("-30(a6)")                            # Open(MODE_OLDFILE): write in place, no truncation
    a.rts()
    a.label("favargs")
    a.move("l", "d4", "d1")
    a.lea("favbuf(pc)", 0)
    a.move("l", "a0", "d2")
    a.move("l", f"#{len(EMPTY_FAVS)}", "d3")
    a.rts()

    a.label("favload")
    a.lea("sys(pc)", 0)
    a.move("l", "(a0)", "a6")
    a.bcc("sr", "favopen")
    a.move("l", "d0", "d4")
    a.bcc("eq", "favlist")
    a.bcc("sr", "favargs")
    a.jsr("-42(a6)")                            # Read
    a.move("l", "d0", "d5")
    a.move("l", "d4", "d1")
    a.jsr("-36(a6)")                            # Close
    a.lea("favbuf(pc)", 2)
    a.imm(0x0C00, "l", f"#{len(EMPTY_FAVS)}", "d5")
    a.bcc("ne", "favreset")
    a.imm(0x0C00, "l", "#0x46415631", "(a2)")
    a.bcc("ne", "favreset")
    a.move("w", "4(a2)", "d4")
    a.bcc("mi", "favreset")
    a.bcc("eq", "favlist")
    a.imm(0x0C00, "w", f"#{MAX_FAVS + 1}", "d4")
    a.bcc("ge", "favreset")
    a.lea("8(a2)", 1)
    a.label("favone")                           # mark the game with this sum; unknown ones stay in the file
    a.move("l", "(a1)+", "d2")
    a.lea("gamesoff(pc)", 2)
    a.move("l", "a5", "a0")
    a.adda("l", "(a2)", 0)
    a.move("w", f"#{len(games)}", "d1")
    a.label("favscan")
    a.reg(0xB000, "l", "12(a0)", 2)
    a.bcc("eq", "favset")
    a.lea("16(a0)", 0)
    a.quick(1, "w", 1, "d1")
    a.bcc("ne", "favscan")
    a.bcc("ra", "favnext")
    a.label("favset")
    a.move("b", "#1", "11(a0)")
    a.label("favnext")
    a.quick(1, "w", 1, "d4")
    a.bcc("ne", "favone")
    a.bcc("ra", "favlist")
    a.label("favreset")
    a.move("l", "#0x46415631", "(a2)")
    a.one(0x4200, "w", "4(a2)")

    a.label("favlist")                          # build the Favourites list (alphabetical) from the game marks
    a.moveq(FAV_NODE, 0)
    a.moveq(0, 2)
    a.label("buildlist")                           # d0 = list number, d2 = 0 favourites, 1 saved games
    a.bcc("sr", "nodeptr")
    a.lea("extraoff(pc)", 1)
    a.move("l", "a5", "a2")
    a.adda("l", "(a1)", 2)
    a.lea("gamesoff(pc)", 1)
    a.move("l", "a5", "a0")
    a.adda("l", "(a1)", 0)
    a.move("l", "a5", "a1")
    a.adda("l", "8(a3)", 1)
    a.moveq(0, 0)
    a.moveq(0, 1)
    a.label("fl1")
    a.move("b", "11(a0)", "d3")
    a.one(0x4A00, "b", "d2")
    a.bcc("eq", "fl6")
    a.move("b", "7(a2)", "d3")
    a.label("fl6")
    a.one(0x4A00, "b", "d3")
    a.bcc("eq", "fl2")
    a.move("w", "d0", "(a1)+")
    a.quick(0, "w", 1, "d1")
    a.label("fl2")
    a.lea("16(a0)", 0)
    a.lea("8(a2)", 2)
    a.quick(0, "w", 1, "d0")
    a.imm(0x0C00, "w", f"#{len(games)}", "d0")
    a.bcc("lt", "fl1")
    a.move("w", "d1", "2(a3)")
    a.reg(0xB000, "w", "6(a3)", 1)              # the position must stay inside the list
    a.bcc("eq", "fl3")
    a.bcc("ge", "fl4")
    a.label("fl3")
    a.one(0x4A00, "w", "d1")
    a.bcc("eq", "fl5")
    a.quick(1, "w", 1, "d1")
    a.label("fl5")
    a.move("w", "d1", "6(a3)")
    a.label("fl4")
    a.rts()

    a.label("sysup")                            # give the hardware back to the system: AmigaDOS has to run
    a.lea("sys(pc)", 0)
    a.move("w", "4(a0)", "d0")
    a.imm(0x0000, "w", "#0x8000", "d0")
    a.move("w", "d0", "0x96(a6)")
    a.move("w", "6(a0)", "d0")
    a.imm(0x0000, "w", "#0xc000", "d0")
    a.move("w", "d0", "0x9a(a6)")
    a.move("l", "(a0)", "a6")
    a.rts()

    a.label("game")                             # path into pathbuf; character 1 = repeat the folder name
    a.lea("savecrc(pc)", 2)
    a.one(0x4200, "l", "(a2)")
    a.bcc("sr", "extra")
    a.move("b", "7(a1)", "d4")
    a.bcc("sr", "gamerec")
    a.one(0x4A00, "b", "d4")
    a.bcc("eq", "game1")
    a.move("l", "12(a0)", "(a2)")               # has a saved state: prepare it for F7
    a.label("game1")
    a.move("w", "6(a3)", "d0")
    a.bcc("sr", "item")
    a.bcc("sr", "gamerec")
    a.move("l", "(a0)", "d0")
    a.move("l", "a5", "a0")
    a.adda("l", "d0", 0)
    a.lea("pathbuf(pc)", 1)
    a.move("l", "a1", "a2")
    a.move("l", "a1", "a4")
    a.label("pcopy")
    a.move("b", "(a0)+", "d0")
    a.imm(0x0C00, "b", "#1", "d0")
    a.bcc("eq", "prep")
    a.move("b", "d0", "(a1)+")
    a.bcc("eq", "pdone")
    a.imm(0x0C00, "b", "#0x2f", "d0")
    a.bcc("ne", "pcopy")
    a.move("l", "a4", "a2")
    a.move("l", "a1", "a4")
    a.bcc("ra", "pcopy")
    a.label("prep")
    a.move("b", "(a2)+", "d0")
    a.imm(0x0C00, "b", "#0x2f", "d0")
    a.bcc("eq", "pcopy")
    a.move("b", "d0", "(a1)+")
    a.bcc("ra", "prep")
    a.label("pdone")
    a.lea("0xf0ff60", 3)
    a.bcc("sr", "probe")
    a.bcc("eq", "found")
    a.lea("0xefff60", 3)
    a.bcc("sr", "probe")
    a.bcc("eq", "found")
    # no connection: show what is at both addresses
    a.lea("hexf0(pc)", 1)
    a.move("w", "0xf0ff60", "d0")
    a.bcc("sr", "hex")
    a.lea("hexef(pc)", 1)
    a.move("w", "0xefff60", "d0")
    a.bcc("sr", "hex")
    a.lea("msgerr(pc)", 0)
    a.bcc("sr", "message")
    a.bcc("ra", "main")
    a.label("found")
    a.lea("msgload(pc)", 0)
    a.bcc("sr", "message")
    a.moveq(10, 7)
    a.bcc("sr", "pause")
    a.bcc("sr", "sysup")
    a.bcc("sr", "svcopy")
    a.lea("pathbuf(pc)", 2)                     # a2 = GAMES:path
    a.move("l", "a2", "d1")
    a.moveq(-2, 2)
    a.jsr("-84(a6)")                            # Lock(path, ACCESS_READ)
    a.move("l", "d0", "d4")
    a.bcc("ne", "locked")
    a.jsr("-132(a6)")                           # IoErr
    a.move("l", "d0", "d4")
    a.lea("hexl(pc)", 1)
    a.bcc("sr", "hex")
    a.bcc("ra", "failed")
    a.label("locked")
    a.move("l", "d4", "-(sp)")
    a.one(0x4200, "l", "-(sp)")                 # DF0
    a.moveq(127, 0)
    a.move("l", "d0", "-(sp)")
    a.jsr("(a3)")                               # THEA1200: insert the disk (as its System Manager does)
    a.lea("12(sp)", 7)
    a.imm(0x0C00, "l", "#1", "d0")
    a.bcc("eq", "go")
    a.lea("hexd(pc)", 1)
    a.bcc("sr", "hex")
    a.move("l", "d4", "d1")
    a.jsr("-90(a6)")                            # UnLock
    a.label("failed")
    a.bcc("sr", "takeover")
    a.bcc("sr", "drawall")
    a.lea("msgdisk(pc)", 0)
    a.bcc("sr", "message")
    a.bcc("ra", "main")
    a.label("go")
    a.moveq(75, 1)
    a.jsr("-198(a6)")                           # Delay
    a.moveq(3, 0)
    a.move("l", "d0", "-(sp)")
    a.jsr("(a3)")                               # uaelib: HardReset
    a.quick(0, "l", 4, "sp")
    a.moveq(50, 1)
    a.jsr("-198(a6)")
    a.move("w", "#0x7fff", "0xdff09a")          # no interrupts
    a.lea("reboot(pc)", 0)                      # last resort: reset by the processor
    a.move("l", "a0", "0x80")
    a.w(0x4E40)                                 # trap #0 -> supervisor mode
    a.b += bytes(-len(a.b) % 4)
    a.label("reboot")
    a.one(0x4200, "l", "0x4")
    a.w(0x207C, 0x0100, 0x0000)                 # movea.l #$1000000,a0
    a.w(0x91E8, 0xFFEC)                         # suba.l -20(a0),a0
    a.w(0x2068, 4)                              # movea.l 4(a0),a0
    a.w(0x5588)                                 # subq.l #2,a0
    if len(a.b) % 4:
        a.w(0x4E71)
    a.w(0x4E70, 0x4ED0)                         # reset ; jmp (a0) in one long word

    a.label("pause")                            # d7+1 frames
    a.btst(5, "0x1f(a6)")
    a.bcc("eq", "pause")
    a.move("w", "#0x20", "0x9c(a6)")
    a.dbra(7, "pause")
    a.rts()

    a.label("hex")                              # d0.w as 4 digits to (a1)
    a.moveq(3, 5)
    a.label("hex1")
    a.w(0xE958)                                 # rol.w #4,d0
    a.move("b", "d0", "d1")
    a.imm(0x0200, "b", "#0x0f", "d1")
    a.imm(0x0000, "b", "#0x30", "d1")
    a.imm(0x0C00, "b", "#0x3a", "d1")
    a.bcc("lt", "hex2")
    a.quick(0, "b", 7, "d1")
    a.label("hex2")
    a.move("b", "d1", "(a1)+")
    a.dbra(5, "hex1")
    a.rts()

    a.label("extra")                            # a1 = extra data of game d0 (d0 unchanged)
    a.lea("extraoff(pc)", 0)
    a.move("l", "a5", "a1")
    a.adda("l", "(a0)", 1)
    a.move("l", "d0", "d1")
    a.w(0xE789)                                 # lsl.l #3,d1
    a.adda("l", "d1", 1)
    a.rts()

    # ---- saved states; a6 = dos.library, system running
    a.label("savebuf")                             # a2 = buffer
    a.lea("bufoff(pc)", 0)
    a.move("l", "a5", "a2")
    a.adda("l", "(a0)", 2)
    a.rts()

    a.label("svname")                           # d4 = CRC -> file name in savegame
    a.lea("savehex(pc)", 1)
    a.move("l", "d4", "d0")
    a.w(0x4840)                                 # swap d0
    a.bcc("sr", "hex")
    a.move("l", "d4", "d0")
    a.bcc("sr", "hex")
    a.rts()

    a.label("crc32")                            # a0 data, d1 length > 0 -> d0
    a.moveq(-1, 0)
    a.label("crc1")
    a.move("b", "(a0)+", "d2")
    a.w(0xB500)                                 # eor.b d2,d0
    a.moveq(7, 3)
    a.label("crc2")
    a.btst(0, "d0")
    a.bcc("eq", "crc3")
    a.w(0xE288)                                 # lsr.l #1,d0
    a.imm(0x0A00, "l", "#0xedb88320", "d0")
    a.bcc("ra", "crc4")
    a.label("crc3")
    a.w(0xE288)
    a.label("crc4")
    a.dbra(3, "crc2")
    a.quick(1, "w", 1, "d1")
    a.bcc("ne", "crc1")
    a.one(0x4600, "l", "d0")
    a.rts()

    a.label("svfind")                          # d0 = key; d1 = game number or -1
    a.lea("keyoff(pc)", 0)
    a.move("l", "a5", "a1")
    a.adda("l", "(a0)", 1)
    a.moveq(0, 1)
    a.label("svfind1")
    a.reg(0xB000, "l", "(a1)+", 0)
    a.bcc("eq", "svfind2")
    a.quick(0, "w", 1, "d1")
    a.imm(0x0C00, "w", f"#{len(games)}", "d1")
    a.bcc("lt", "svfind1")
    a.moveq(-1, 1)
    a.label("svfind2")
    a.rts()

    a.label("svnew")                        # new state from F6: recognise the game and name the file
    a.lea("savecur(pc)", 0)
    a.move("l", "a0", "d1")
    a.move("l", "#1005", "d2")
    a.jsr("-30(a6)")                            # Open
    a.move("l", "d0", "d7")
    a.bcc("eq", "svnewend")
    a.bcc("sr", "savebuf")
    a.one(0x4200, "l", "(a2)")
    a.one(0x4200, "l", "1024(a2)")
    a.move("l", "d7", "d1")
    a.move("l", "a2", "d2")
    a.move("l", "#1024", "d3")
    a.jsr("-42(a6)")                            # Read
    a.move("l", "d0", "d6")
    a.move("l", "d7", "d1")
    a.moveq(-8, 2)
    a.moveq(1, 3)
    a.jsr("-66(a6)")                            # Seek from the end
    a.move("l", "d7", "d1")
    a.move("l", "a2", "d2")
    a.imm(0x0600, "l", "#1024", "d2")
    a.moveq(8, 3)
    a.jsr("-42(a6)")
    a.move("l", "d7", "d1")
    a.jsr("-36(a6)")                            # Close
    a.imm(0x0C00, "l", "#1024", "d6")
    a.bcc("ne", "svnewother")
    a.imm(0x0C00, "l", "#0x41534620", "(a2)")   # "ASF "
    a.bcc("ne", "svnewother")
    a.imm(0x0C00, "l", "#0x454e4420", "1024(a2)")    # "END ": the file is complete
    a.bcc("ne", "svnewother")
    a.move("l", "a2", "a4")
    a.move("w", "#160", "d1")
    a.label("svnew1")                              # drive DF0 block
    a.imm(0x0C00, "l", "#0x44534b30", "(a4)")   # "DSK0"
    a.bcc("eq", "svnew2")
    a.quick(0, "l", 4, "a4")
    a.dbra(1, "svnew1")
    a.bcc("ra", "svnewother")
    a.label("svnew2")
    a.lea("42(a4)", 4)                          # past "/tmp/mnt/usb0/"
    a.move("l", "a4", "a0")
    a.moveq(0, 6)                               # d6 = length, d5 = position of the last "/"
    a.moveq(0, 5)
    a.label("svnew3")
    a.move("b", "(a0)+", "d0")
    a.bcc("eq", "svnew5")
    a.imm(0x0C00, "b", "#0x2f", "d0")
    a.bcc("ne", "svnew4")
    a.move("w", "d6", "d5")
    a.label("svnew4")
    a.quick(0, "w", 1, "d6")
    a.imm(0x0C00, "w", "#300", "d6")
    a.bcc("lt", "svnew3")
    a.bcc("ra", "svnewother")
    a.label("svnew5")
    a.one(0x4A00, "w", "d5")
    a.bcc("eq", "svnewother")
    a.move("l", "a4", "a0")
    a.move("w", "d6", "d1")
    a.bcc("sr", "crc32")                        # whole path: single-file game
    a.bcc("sr", "svfind")
    a.one(0x4A00, "w", "d1")
    a.bcc("pl", "svnewfound")
    a.move("l", "a4", "a0")
    a.move("w", "d5", "d1")
    a.bcc("sr", "crc32")                        # folder: any disk of the game
    a.bcc("sr", "svfind")
    a.one(0x4A00, "w", "d1")
    a.bcc("mi", "svnewother")
    a.label("svnewfound")
    a.moveq(0, 0)
    a.move("w", "d1", "d0")
    a.bcc("sr", "gamerec")
    a.move("l", "12(a0)", "d4")
    a.bcc("sr", "svname")
    a.lea("savegame(pc)", 4)
    a.bcc("ra", "svnewmove")
    a.label("svnewother")                            # not from this list, or incomplete
    a.lea("saveother(pc)", 4)
    a.label("svnewmove")
    a.move("l", "a4", "d1")
    a.jsr("-72(a6)")                            # DeleteFile
    a.lea("savecur(pc)", 0)
    a.move("l", "a0", "d1")
    a.move("l", "a4", "d2")
    a.jsr("-78(a6)")                            # Rename
    a.one(0x4A00, "l", "d0")
    a.bcc("ne", "svnewend")
    a.lea("saveblocked(pc)", 0)                     # the new state could not be renamed: it must not be overwritten
    a.move("l", "d0", "-(sp)")
    a.one(0x4600, "l", "(sp)")
    a.move("l", "(sp)+", "(a0)")
    a.label("svnewend")
    a.rts()

    a.label("svscan")                            # mark the games that have a saved state
    a.lea("savedir(pc)", 0)
    a.move("l", "a0", "d1")
    a.moveq(-2, 2)
    a.jsr("-84(a6)")                            # Lock
    a.move("l", "d0", "d7")
    a.bcc("eq", "svscanend")
    a.bcc("sr", "savebuf")
    a.move("l", "d7", "d1")
    a.move("l", "a2", "d2")
    a.jsr("-102(a6)")                           # Examine
    a.one(0x4A00, "l", "d0")
    a.bcc("eq", "svscanunlock")
    a.label("svscan1")
    a.move("l", "d7", "d1")
    a.move("l", "a2", "d2")
    a.jsr("-108(a6)")                           # ExNext
    a.one(0x4A00, "l", "d0")
    a.bcc("eq", "svscanunlock")
    a.lea("8(a2)", 0)
    a.lea("saveprefix(pc)", 1)
    a.moveq(len(code), 1)
    a.label("svscan2")
    a.move("b", "(a1)+", "d0")
    a.reg(0xB000, "b", "(a0)+", 0)
    a.bcc("ne", "svscan1")
    a.dbra(1, "svscan2")
    a.moveq(0, 4)
    a.moveq(7, 1)
    a.label("svscan3")                              # 8 hex digits
    a.moveq(0, 0)
    a.move("b", "(a0)+", "d0")
    a.imm(0x0400, "b", "#0x30", "d0")
    a.bcc("mi", "svscan1")
    a.imm(0x0C00, "b", "#10", "d0")
    a.bcc("lt", "svscan4")
    a.imm(0x0200, "b", "#0x1f", "d0")           # A-F or a-f
    a.quick(1, "b", 7, "d0")
    a.label("svscan4")
    a.w(0xE98C)                                 # lsl.l #4,d4
    a.reg(0x8000, "l", "d0", 4)
    a.dbra(1, "svscan3")
    a.imm(0x0C00, "b", "#0x2e", "(a0)")
    a.bcc("ne", "svscan1")
    a.lea("gamesoff(pc)", 1)
    a.move("l", "a5", "a0")
    a.adda("l", "(a1)", 0)
    a.moveq(0, 0)
    a.label("svscan5")
    a.reg(0xB000, "l", "12(a0)", 4)
    a.bcc("eq", "svscan6")
    a.lea("16(a0)", 0)
    a.quick(0, "w", 1, "d0")
    a.imm(0x0C00, "w", f"#{len(games)}", "d0")
    a.bcc("lt", "svscan5")
    a.bcc("ra", "svscan1")
    a.label("svscan6")
    a.bcc("sr", "extra")
    a.move("b", "#1", "7(a1)")
    a.bcc("ra", "svscan1")
    a.label("svscanunlock")
    a.move("l", "d7", "d1")
    a.jsr("-90(a6)")                            # UnLock
    a.label("svscanend")
    a.rts()

    a.label("svsync")                            # F7 must hold the state of the selected game or nothing
    a.bcc("sr", "curnode")
    a.one(0x4A00, "b", "9(a4)")
    a.bcc("ne", "svsyncend")
    a.moveq(0, 4)
    a.one(0x4A00, "w", "(a3)")
    a.bcc("eq", "svsync1")
    a.one(0x4A00, "w", "2(a3)")
    a.bcc("eq", "svsync1")
    a.move("w", "6(a3)", "d0")
    a.bcc("sr", "item")
    a.bcc("sr", "extra")
    a.one(0x4A00, "b", "7(a1)")
    a.bcc("eq", "svsync1")
    a.bcc("sr", "gamerec")
    a.move("l", "12(a0)", "d4")
    a.label("svsync1")
    a.lea("savecrc(pc)", 0)
    a.reg(0xB000, "l", "(a0)", 4)
    a.bcc("eq", "svsyncend")
    a.move("l", "d4", "(a0)")
    a.bcc("sr", "syskeep")
    a.bcc("sr", "svcopy")
    a.bcc("sr", "sysdone")
    a.label("svsyncend")
    a.rts()

    a.label("svdelete")                           # nothing to load with F7
    a.lea("savecur(pc)", 0)
    a.move("l", "a0", "d1")
    a.jsr("-72(a6)")                            # DeleteFile
    a.label("svdelend")
    a.rts()

    a.label("svcopy")                           # saved state -> the file F7 loads; the original stays
    a.lea("saveblocked(pc)", 0)
    a.one(0x4A00, "l", "(a0)")
    a.bcc("ne", "svdelend")
    a.lea("savecrc(pc)", 0)
    a.move("l", "(a0)", "d4")
    a.bcc("eq", "svdelete")
    a.bcc("sr", "svname")
    a.lea("savegame(pc)", 0)
    a.move("l", "a0", "d1")
    a.move("l", "#1005", "d2")
    a.jsr("-30(a6)")
    a.move("l", "d0", "d7")
    a.bcc("eq", "svdelete")
    a.lea("savetmp(pc)", 0)                      # copy next to it first: F7 never finds half a file
    a.move("l", "a0", "d1")
    a.move("l", "#1006", "d2")
    a.jsr("-30(a6)")                            # Open(MODE_NEWFILE)
    a.move("l", "d0", "d6")
    a.bcc("ne", "svcopy0")
    a.bcc("sr", "svdelete")
    a.bcc("ra", "svcopyend")
    a.label("svcopy0")
    a.move("l", "a6", "d5")
    a.move("l", "0x4", "a6")
    a.move("l", f"#{COPY_BUF}", "d0")
    a.moveq(0, 1)
    a.jsr("-198(a6)")                           # AllocMem
    a.move("l", "d5", "a6")
    a.move("l", f"#{COPY_BUF}", "d5")
    a.move("l", "d0", "a4")
    a.move("l", "d0", "d4")                     # d4 = 0: no memory, the small buffer will do
    a.bcc("ne", "svcopy1")
    a.bcc("sr", "savebuf")
    a.move("l", "a2", "a4")
    a.move("l", f"#{RECORD}", "d5")
    a.label("svcopy1")
    a.move("l", "d7", "d1")
    a.move("l", "a4", "d2")
    a.move("l", "d5", "d3")
    a.jsr("-42(a6)")
    a.move("l", "d0", "d3")
    a.bcc("eq", "svcopy3")
    a.bcc("mi", "svcopy2")
    a.move("l", "d6", "d1")
    a.move("l", "a4", "d2")
    a.jsr("-48(a6)")
    a.reg(0xB000, "l", "d3", 0)
    a.bcc("eq", "svcopy1")
    a.label("svcopy2")
    a.moveq(-1, 3)                              # error: remove the incomplete copy
    a.label("svcopy3")
    a.move("l", "d6", "d1")
    a.jsr("-36(a6)")
    a.bcc("sr", "svdelete")
    a.lea("savetmp(pc)", 0)
    a.move("l", "a0", "d1")
    a.one(0x4A00, "l", "d3")
    a.bcc("eq", "svcopy5")
    a.jsr("-72(a6)")
    a.bcc("ra", "svcopy4")
    a.label("svcopy5")
    a.lea("savecur(pc)", 0)
    a.move("l", "a0", "d2")
    a.jsr("-78(a6)")                            # Rename
    a.label("svcopy4")
    a.one(0x4A00, "l", "d4")
    a.bcc("eq", "svcopyend")
    a.move("l", "a6", "d5")
    a.move("l", "0x4", "a6")
    a.move("l", "a4", "a1")
    a.move("l", f"#{COPY_BUF}", "d0")
    a.jsr("-210(a6)")                           # FreeMem
    a.move("l", "d5", "a6")
    a.label("svcopyend")
    a.move("l", "d7", "d1")
    a.jsr("-36(a6)")
    a.rts()

    a.label("syskeep")                         # give the processor to the system, the picture stays (no sprites)
    a.lea("sys(pc)", 0)
    a.move("w", "4(a0)", "d0")
    a.imm(0x0000, "w", "#0x8000", "d0")
    a.imm(0x0200, "w", "#0xffdf", "d0")
    a.move("w", "d0", "0x96(a6)")
    a.move("w", "6(a0)", "d0")
    a.imm(0x0000, "w", "#0xc000", "d0")
    a.move("w", "d0", "0x9a(a6)")
    a.move("l", "(a0)", "a6")
    a.rts()
    a.label("sysdone")
    a.lea("0xdff000", 6)
    a.move("w", "#0x7fff", "0x9a(a6)")
    a.move("w", "#0x7fff", "0x9c(a6)")
    a.move("w", "#0x007f", "0x96(a6)")
    a.lea("vars(pc)", 4)
    a.one(0x4200, "b", "6(a4)")
    a.rts()

    a.label("probe")                            # is the emulator call at a3 ($Axxx)
    a.move("w", "(a3)", "d0")
    a.imm(0x0200, "w", "#0xf000", "d0")
    a.imm(0x0C00, "w", "#0xa000", "d0")
    a.rts()

    a.label("curnode")                          # a3 = current list, a4 = variables
    a.lea("vars(pc)", 4)
    a.moveq(0, 0)
    a.move("w", "(a4)", "d0")
    a.label("nodeptr")                          # a3 = list number d0
    a.w(0xE988)                                 # lsl.l #4,d0
    a.move("l", "a5", "a3")
    a.lea("nodesoff(pc)", 1)
    a.adda("l", "(a1)", 3)
    a.adda("l", "d0", 3)
    a.rts()

    a.label("item")                             # d0 = entry number d0.w of list a3
    a.w(0x48C0)                                 # ext.l d0
    a.reg(0xD000, "l", "d0", 0)
    a.move("l", "a5", "a0")
    a.adda("l", "8(a3)", 0)
    a.adda("l", "d0", 0)
    a.moveq(0, 0)
    a.move("w", "(a0)", "d0")
    a.rts()

    a.label("gamerec")                          # a0 = record of game d0
    a.w(0xC0FC, 16)                             # mulu #16,d0
    a.lea("gamesoff(pc)", 1)
    a.move("l", "a5", "a0")
    a.adda("l", "(a1)", 0)
    a.adda("l", "d0", 0)
    a.rts()

    a.label("clear")                            # screen memory is not in the file, so clear it
    a.lea("screenoff(pc)", 0)
    a.move("l", "a5", "a1")
    a.adda("l", "(a0)", 1)
    a.move("w", f"#{5 * PLANE // 4 - 1}", "d1")
    a.moveq(0, 0)
    a.label("clear1")
    a.move("l", "d0", "(a1)+")
    a.dbra(1, "clear1")
    a.rts()

    a.label("hide")                            # hide the preview: colours 3-31 same as background
    a.lea("0x186(a6)", 0)
    a.move("w", f"#{BG}", "d0")
    a.moveq(28, 1)
    a.label("hide1")
    a.move("w", "d0", "(a0)+")
    a.dbra(1, "hide1")
    a.lea("vars(pc)", 0)
    a.move("w", "#0xffff", "12(a0)")
    a.rts()

    a.label("screenptr")                            # a1 = start of screen
    a.lea("screenoff(pc)", 0)
    a.move("l", "a5", "a1")
    a.adda("l", "(a0)", 1)
    a.rts()

    a.label("fill")                         # rectangle 19 characters wide: a1, d2 = byte, d6 = lines-1
    a.moveq(COLS - PANEL - 1, 5)
    a.label("fill1")
    a.move("b", "d2", "(a1)+")
    a.dbra(5, "fill1")
    a.lea(f"{PANEL}(a1)", 1)
    a.dbra(6, "fill")
    a.rts()

    a.label("panel")                            # d0: 1 = list with preview, 0 = full width
    a.lea("vars(pc)", 4)
    a.reg(0xB000, "b", "11(a4)", 0)
    a.bcc("eq", "panel2")
    a.move("b", "d0", "11(a4)")
    a.moveq(0, 2)
    a.one(0x4A00, "b", "d0")
    a.bcc("eq", "panel1")
    a.moveq(-1, 2)
    a.label("panel1")                           # bitplane 1 = colour 2: background that the highlight does not enter
    a.bcc("sr", "screenptr")
    a.lea(f"{PLANE + FIRST * CH * COLS + PANEL}(a1)", 1)
    a.move("w", f"#{PER_PAGE * CH - 1}", "d6")
    a.bcc("sr", "fill")
    a.bcc("sr", "clearbox")
    a.label("panel2")
    a.rts()
    a.label("clearbox")                           # bitplanes 2-4 below the picture
    a.moveq(0, 2)
    for p in (2, 3, 4):
        a.bcc("sr", "screenptr")
        a.adda("l", f"#{p * PLANE + FIRST * CH * COLS + PANEL}", 1)
        a.moveq(H - 1, 6)
        a.bcc("sr", "fill")
    a.rts()

    a.label("ptext")                           # a0 text, d0 = screen row, d7 = rows-1
    a.move("l", "a0", "-(sp)")
    a.w(0xC0FC, CH * COLS)
    a.bcc("sr", "screenptr")
    a.move("l", "(sp)+", "a0")
    a.adda("l", "d0", 1)
    a.lea(f"{PANEL}(a1)", 1)
    a.lea("font(pc)", 2)
    a.label("pt1")
    a.moveq(PANEL_W - 1, 6)
    a.label("pt2")
    a.moveq(0, 0)
    a.move("b", "(a0)+", "d0")
    a.w(0xC0FC, CH)
    a.move("l", "a2", "a4")
    a.adda("l", "d0", 4)
    a.move("l", "a1", "d2")
    a.moveq(CH - 1, 5)
    a.label("pt3")
    a.move("b", "(a4)+", "(a1)")
    a.lea(f"{COLS}(a1)", 1)
    a.dbra(5, "pt3")
    a.move("l", "d2", "a1")
    a.quick(0, "l", 1, "a1")
    a.dbra(6, "pt2")
    a.lea(f"{CH * COLS - PANEL_W}(a1)", 1)
    a.dbra(7, "pt1")
    a.rts()

    a.label("preview")                          # title and picture of the selected game
    a.bcc("sr", "curnode")
    a.one(0x4A00, "b", "9(a4)")
    a.bcc("ne", "prevend")
    a.one(0x4A00, "w", "(a3)")
    a.bcc("eq", "prevend")
    a.one(0x4A00, "w", "2(a3)")
    a.bcc("eq", "prevend")
    a.move("w", "6(a3)", "d0")
    a.bcc("sr", "item")
    a.reg(0xB000, "w", "12(a4)", 0)
    a.bcc("eq", "prevend")
    a.move("w", "d0", "12(a4)")
    a.move("l", "d0", "d5")
    a.bcc("sr", "gamerec")
    a.move("l", "12(a0)", "d4")                 # game CRC
    a.move("l", "a5", "a2")
    a.adda("l", "4(a0)", 2)                     # title
    a.moveq(0, 7)
    a.move("b", "9(a0)", "d7")                  # number of disks
    a.w(0xE78D)                                 # lsl.l #3,d5
    a.lea("extraoff(pc)", 0)
    a.move("l", "a5", "a4")
    a.adda("l", "(a0)", 4)
    a.adda("l", "d5", 4)                        # a4 = picture number, starts of lines 2 and 3, lengths
    a.move("w", "(a4)", "d3")
    a.lea("pbuf(pc)", 1)
    a.moveq(PBUF * PANEL_W - 1, 1)
    a.label("prev1")
    a.move("b", "#0x20", "(a1)+")
    a.dbra(1, "prev1")
    for num in range(3):
        a.moveq(0, 0)
        a.move("b", f"{4 + num}(a4)", "d0")
        a.bcc("eq", "prev2")
        a.moveq(PANEL_W, 1)
        a.reg(0x9000, "w", "d0", 1)
        a.w(0xE249)                             # lsr.w #1,d1
        a.lea("pbuf(pc)", 1)
        a.lea(f"{(1 + num) * PANEL_W}(a1)", 1)
        a.adda("w", "d1", 1)
        a.move("l", "a2", "a0")
        if num:
            a.moveq(0, 1)
            a.move("b", f"{1 + num}(a4)", "d1")
            a.adda("w", "d1", 0)
        a.quick(1, "w", 1, "d0")
        a.bcc("sr", "copy")
    a.label("prev2")
    a.imm(0x0C00, "w", "#2", "d7")
    a.bcc("lt", "prev3")
    a.move("w", "d7", "d0")
    a.w(0xC0FC, INFO)
    a.lea("disks(pc)", 0)
    a.adda("l", "d0", 0)
    a.lea("pbuf(pc)", 1)
    a.lea(f"{4 * PANEL_W + 4}(a1)", 1)
    a.moveq(INFO - 1, 0)
    a.bcc("sr", "copy")
    a.label("prev3")
    a.one(0x4A00, "b", "7(a4)")
    a.bcc("eq", "prev7")
    a.lea("savehint(pc)", 0)
    a.lea("pbuf(pc)", 1)
    a.lea(f"{5 * PANEL_W}(a1)", 1)
    a.moveq(PANEL_W - 1, 0)
    a.bcc("sr", "copy")
    a.label("prev7")
    a.lea("pbuf(pc)", 0)
    a.moveq(FIRST + PIC_ROWS, 0)
    a.moveq(PBUF - 1, 7)
    a.bcc("sr", "ptext")
    a.move("w", f"#{PFG}", "0x186(a6)")
    a.one(0x4A00, "w", "d3")
    a.bcc("mi", "prevnone")
    a.lea("pich(pc)", 0)
    a.move("l", "(a0)", "d5")
    a.bcc("eq", "prevnone")
    a.move("w", "d3", "d2")
    a.w(0xC4FC, RECORD)                            # mulu,d2: position in the file
    a.bcc("sr", "syskeep")
    a.move("l", "d5", "d1")
    a.moveq(-1, 3)
    a.jsr("-66(a6)")                            # Seek from the start
    a.move("l", "d5", "d1")
    a.lea("bufoff(pc)", 0)
    a.move("l", "a5", "a2")
    a.adda("l", "(a0)", 2)
    a.move("l", "a2", "d2")
    a.move("l", f"#{RECORD}", "d3")
    a.jsr("-42(a6)")                            # Read
    a.move("l", "d0", "d5")
    a.bcc("sr", "sysdone")
    a.imm(0x0C00, "l", f"#{RECORD}", "d5")
    a.bcc("ne", "prevnone")
    a.reg(0xB000, "l", "(a2)", 4)               # is it really the picture of this game
    a.bcc("ne", "prevnone")
    a.bcc("sr", "screenptr")
    a.lea(f"{FIRST * CH * COLS + PANEL}(a1)", 1)
    a.lea("64(a2)", 0)
    a.moveq(4, 7)
    a.label("prev4")
    a.moveq(H - 1, 6)
    a.label("prev5")
    for _ in range(PANEL_W):
        a.move("b", "(a0)+", "(a1)+")
    a.lea(f"{COLS - PANEL_W}(a1)", 1)
    a.dbra(6, "prev5")
    a.lea(f"{PLANE - H * COLS}(a1)", 1)
    a.dbra(7, "prev4")
    a.lea("4(a2)", 0)
    a.lea("0x188(a6)", 1)
    a.moveq(27, 1)
    a.label("prev6")
    a.move("w", "(a0)+", "(a1)+")
    a.dbra(1, "prev6")
    a.label("prevend")
    a.rts()
    a.label("prevnone")                            # no picture
    a.bcc("sr", "clearbox")
    for p, v in ((0, 0), (1, -1)):
        a.moveq(v, 2)
        a.bcc("sr", "screenptr")
        a.lea(f"{p * PLANE + FIRST * CH * COLS + PANEL}(a1)", 1)
        a.moveq(H - 1, 6)
        a.bcc("sr", "fill")
    a.lea("missing(pc)", 0)
    a.moveq(FIRST + PIC_ROWS // 2 - 1, 0)
    a.moveq(0, 7)
    a.bcc("ra", "ptext")

    a.label("mark0")
    a.bcc("sr", "hide")
    a.moveq(0, 3)
    a.label("mark")                             # d3=1 highlight, 0 unmark the selected row
    a.bcc("sr", "curnode")
    a.one(0x4A00, "w", "2(a3)")
    a.bcc("eq", "markk")
    a.move("w", "6(a3)", "d0")
    a.reg(0x9000, "w", "2(a4)", 0)
    a.w(0xC0FC, 12)                             # mulu #12,d0
    a.lea("coprows(pc)", 0)
    a.adda("l", "d0", 0)
    a.move("w", f"#{BG}", "d0")
    a.move("w", f"#{FG}", "d1")
    a.one(0x4A00, "w", "d3")
    a.bcc("eq", "setcol")
    a.move("w", f"#{HBG}", "d0")
    a.move("w", f"#{HFG}", "d1")
    a.label("setcol")
    a.move("w", "d0", "6(a0)")
    a.move("w", "d1", "10(a0)")
    a.label("markk")
    a.rts()

    a.label("dec")                              # d0 in decimal, from the end, before (a1)
    a.w(0x80FC, 10)                             # divu #10,d0
    a.move("l", "d0", "d1")
    a.w(0x4841)                                 # swap d1
    a.imm(0x0600, "b", "#0x30", "d1")
    a.move("b", "d1", "-(a1)")
    a.imm(0x0200, "l", "#0xffff", "d0")
    a.bcc("ne", "dec")
    a.rts()

    a.label("copy40")                           # a0 -> linebuf
    a.lea("linebuf(pc)", 1)
    a.moveq(COLS - 1, 0)
    a.label("copy")
    a.move("b", "(a0)+", "(a1)+")
    a.dbra(0, "copy")
    a.rts()

    a.label("putline")                          # linebuf into row d0
    a.w(0xC0FC, CH * COLS)
    a.lea("screenoff(pc)", 2)
    a.move("l", "a5", "a1")
    a.adda("l", "(a2)", 1)
    a.adda("l", "d0", 1)
    a.lea("linebuf(pc)", 0)
    a.moveq(0, 7)
    a.bcc("ra", "text")

    a.label("drawall")                          # whole screen: fixed texts and the list
    a.lea("static(pc)", 0)
    a.lea("screenoff(pc)", 2)
    a.move("l", "a5", "a1")
    a.adda("l", "(a2)", 1)
    a.moveq(ROWS - 1, 7)
    a.bcc("sr", "text")
    a.label("drawpage")
    a.bcc("sr", "footer")
    a.bcc("sr", "hide")
    a.bcc("sr", "curnode")
    a.move("b", f"#{PREVIEW_DELAY}", "10(a4)")
    a.moveq(0, 0)
    a.one(0x4A00, "w", "(a3)")
    a.bcc("eq", "nopanel")
    a.moveq(1, 0)
    a.label("nopanel")
    a.bcc("sr", "panel")
    a.move("l", "a5", "a0")
    a.adda("l", "12(a3)", 0)
    a.bcc("sr", "copy40")
    a.bcc("sr", "srput")
    a.moveq(0, 0)
    a.move("w", "2(a3)", "d0")                  # number of pages
    a.bcc("ne", "pages")
    a.moveq(1, 0)
    a.label("pages")
    a.imm(0x0600, "w", f"#{PER_PAGE - 1}", "d0")
    a.w(0x80FC, PER_PAGE)
    a.imm(0x0200, "l", "#0xffff", "d0")
    a.imm(0x0C00, "w", "#1", "d0")
    a.bcc("eq", "onepage")
    a.lea("linebuf(pc)", 1)
    a.lea("37(a1)", 1)
    a.move("b", "#0x10", "(a1)")                # arrows by the page number
    a.bcc("sr", "dec")
    a.move("b", "#0x2f", "-(a1)")
    a.label("onepage")
    a.move("w", "d0", "d3")                     # 0 = page number shown (after dec), 1 = none
    a.moveq(0, 0)
    a.move("w", "6(a3)", "d0")
    a.w(0x80FC, PER_PAGE)
    a.move("w", "d0", "d4")
    a.w(0xC8FC, PER_PAGE)                       # mulu,d4
    a.move("w", "d4", "2(a4)")                  # first entry on the page
    a.one(0x4A00, "w", "d3")
    a.bcc("ne", "nonum")
    a.imm(0x0200, "l", "#0xffff", "d0")
    a.quick(0, "w", 1, "d0")
    a.bcc("sr", "dec")
    a.move("b", "#0x11", "-(a1)")
    a.label("nonum")
    a.moveq(FIRST - 1, 0)
    a.bcc("sr", "putline")
    a.moveq(FIRST, 3)                           # d3 = screen row, d4 = entry
    a.label("row")
    a.reg(0xB000, "w", "2(a3)", 4)
    a.bcc("lt", "rowitem")
    a.lea("blank(pc)", 0)
    a.bcc("sr", "copy40")
    a.bcc("ra", "rowput")
    a.label("rowitem")
    a.move("w", "d4", "d0")
    a.bcc("sr", "item")
    a.one(0x4A00, "w", "(a3)")
    a.bcc("ne", "rowgame")
    a.move("l", "a3", "-(sp)")
    a.move("w", "d0", "d2")
    a.bcc("sr", "nodeptr")
    a.moveq(0, 5)
    a.move("w", "2(a3)", "d5")
    a.move("l", "a5", "a0")
    a.adda("l", "12(a3)", 0)
    a.move("l", "(sp)+", "a3")
    a.lea(f"{COLS}(a0)", 0)
    a.bcc("sr", "copy40")
    a.imm(0x0C00, "w", f"#{SAVE_NODE + 1}", "d2")    # 1 and 2: the number of games is not known in advance
    a.bcc("ge", "rowput")
    a.move("l", "d5", "d0")                     # the number of favourites changes while running
    a.lea("linebuf(pc)", 1)
    a.lea("38(a1)", 1)
    a.bcc("sr", "dec")
    a.bcc("ra", "rowput")
    a.label("rowgame")
    a.bcc("sr", "extra")
    a.move("b", "7(a1)", "d2")
    a.bcc("sr", "gamerec")
    a.move("l", "a0", "-(sp)")
    a.lea("blank(pc)", 0)
    a.bcc("sr", "copy40")
    a.move("l", "(sp)+", "a2")
    a.move("l", "a5", "a0")
    a.adda("l", "4(a2)", 0)
    a.lea("linebuf(pc)", 1)
    a.one(0x4A00, "b", "11(a2)")
    a.bcc("eq", "nohart")
    a.move("b", "#3", "(a1)")                   # heart
    a.label("nohart")
    a.quick(0, "l", 1, "a1")
    a.moveq(0, 0)
    a.move("b", "8(a2)", "d0")
    a.bcc("sr", "copy")
    a.one(0x4A00, "b", "d2")
    a.bcc("eq", "rowput")
    a.lea("linebuf(pc)", 1)
    a.move("b", f"#{SAVE_ICON}", f"{PANEL - 1}(a1)")
    a.label("rowput")
    a.move("w", "d3", "d0")
    a.bcc("sr", "putline")
    a.quick(0, "w", 1, "d4")
    a.quick(0, "w", 1, "d3")
    a.imm(0x0C00, "w", f"#{FIRST + PER_PAGE}", "d3")
    a.bcc("lt", "row")
    a.lea("blank(pc)", 0)                       # clear the old message
    a.bcc("sr", "message")
    a.moveq(1, 3)
    a.bcc("ra", "mark")

    a.label("message")                          # message a0 in row 18
    a.lea("screenoff(pc)", 2)
    a.move("l", "a5", "a1")
    a.adda("l", "(a2)", 1)
    a.lea(f"{18 * CH * COLS}(a1)", 1)
    a.moveq(0, 7)
    a.label("text")                             # a0 text, a1 screen, d7 rows-1
    a.lea("font(pc)", 2)
    a.label("trow")
    a.moveq(COLS - 1, 6)
    a.label("tchr")
    a.moveq(0, 0)
    a.move("b", "(a0)+", "d0")
    a.w(0xC0FC, CH)
    a.move("l", "a2", "d1")
    a.reg(0xD000, "l", "d0", 1)
    a.move("l", "d1", "a4")
    a.move("l", "a1", "d2")
    a.moveq(CH - 1, 5)
    a.label("tline")
    a.move("b", "(a4)+", "(a1)")
    a.lea(f"{COLS}(a1)", 1)
    a.dbra(5, "tline")
    a.move("l", "d2", "a1")
    a.quick(0, "l", 1, "a1")
    a.dbra(6, "tchr")
    a.lea(f"{(CH - 1) * COLS}(a1)", 1)
    a.dbra(7, "trow")
    a.rts()

    a.label("input")
    a.moveq(0, 0)
    a.move("w", "0x0c(a6)", "d1")               # joystick in port 2
    a.btst(1, "d1")
    a.bcc("eq", "j1")
    a.imm(0x0000, "b", "#8", "d0")
    a.label("j1")
    a.btst(9, "d1")
    a.bcc("eq", "j2")
    a.imm(0x0000, "b", "#4", "d0")
    a.label("j2")
    a.move("w", "d1", "d2")
    a.w(0xE24A)                                 # lsr.w #1,d2
    a.w(0xB342)                                 # eor.w d1,d2
    a.btst(0, "d2")
    a.bcc("eq", "j3")
    a.imm(0x0000, "b", "#2", "d0")
    a.label("j3")
    a.btst(8, "d2")
    a.bcc("eq", "j4")
    a.imm(0x0000, "b", "#1", "d0")
    a.label("j4")
    a.btst(7, "0xbfe001")
    a.bcc("ne", "j5")
    a.imm(0x0000, "b", "#16", "d0")
    a.label("j5")
    a.lea("vars(pc)", 4)
    a.btst(3, "0xbfed01")                       # keyboard
    a.bcc("eq", "nokey")
    a.move("b", "0xbfec01", "d1")
    a.imm(0x0000, "b", "#0x40", "0xbfee01")
    a.moveq(3, 2)
    a.label("hs")                               # handshake: at least 85 us
    a.move("b", "6(a6)", "d3")
    a.label("hs1")
    a.reg(0xB000, "b", "6(a6)", 3)
    a.bcc("eq", "hs1")
    a.dbra(2, "hs")
    a.imm(0x0200, "b", "#0xbf", "0xbfee01")
    a.one(0x4600, "b", "d1")
    a.w(0xE219)                                 # ror.b #1,d1
    a.move("b", "d1", "d2")
    a.imm(0x0200, "b", "#0x7f", "d2")
    a.lea("keys(pc)", 0)
    a.label("kfind")
    a.move("b", "(a0)+", "d3")
    a.bcc("mi", "charkey")
    a.move("b", "(a0)+", "d4")
    a.reg(0xB000, "b", "d3", 2)
    a.bcc("ne", "kfind")
    a.one(0x4A00, "b", "d1")
    a.bcc("mi", "krel")
    a.reg(0x8000, "b", "6(a4)", 4)
    a.move("b", "d4", "6(a4)")
    a.bcc("ra", "nokey")
    a.label("krel")
    a.one(0x4600, "b", "d4")
    a.reg(0xC000, "b", "6(a4)", 4)
    a.move("b", "d4", "6(a4)")
    a.bcc("ra", "nokey")
    a.label("charkey")                          # letter or digit, key press only
    a.one(0x4A00, "b", "d1")
    a.bcc("mi", "nokey")
    a.lea("chars(pc)", 0)
    a.label("cfind")
    a.move("b", "(a0)+", "d3")
    a.bcc("mi", "nokey")
    a.move("b", "(a0)+", "d4")
    a.reg(0xB000, "b", "d3", 2)
    a.bcc("ne", "cfind")
    a.move("b", "d4", "8(a4)")
    a.label("nokey")
    a.reg(0x8000, "b", "6(a4)", 0)
    a.rts()

    # data
    a.label("vars")                             # list, first entry, previous, counter, keys, -, letter, manual,
    a.w(0, 0)
    a.b += bytes([0xFF, 18, 0, 0, 0, 0, 0, 0, 0xFF, 0xFF, 0, 0])   # waiting, panel, shown game, search, text length
    a.label("keys")
    a.b += bytes([0x4C, 1, 0x4D, 2, 0x4F, 4, 0x4E, 8, 0x44, 16, 0x43, 16, 0x40, 64, 0x45, 32, 0x50, 128, 0x5F, 128, 0xFF, 0])
    a.label("chars")                            # key code, 2-27 letters, 28-37 digits
    for first, characters in ((0x01, "1234567890"), (0x10, "QWERTYUIOP"), (0x20, "ASDFGHJKL"), (0x31, "ZXCVBNM"),
                            (0x0F, "0"), (0x1D, "123"), (0x2D, "456"), (0x3D, "789")):
        for i, z in enumerate(characters):
            a.b += bytes([first + i, ord(z) - 20 if z.isdigit() else ord(z) - 63])
    a.b += bytes([0x41, K_BACK, 0x51, K_F2, 0x52, K_F3])
    a.b += b"\xff\0"
    a.label("letters")
    a.b += bytes(letters) + bytes(len(letters) & 1)
    a.label("blank")
    a.b += b" " * COLS
    a.label("linebuf")
    a.b += bytes(COLS)
    a.label("disks")
    for d in range(100):
        a.b += disk_count(d).rjust(INFO).encode("cp852")
    a.label("static")
    assert len(stat) == ROWS * COLS
    a.b += stat
    a.label("helptext")
    a.b += b"".join(manual_page(i) for i in range(len(texts.manual())))
    a.label("srfooter")
    for t in ("Enter:play F3:\x03 Bksp:delete Esc:back", "Type the title or a part of it", "No such game"):
        a.b += textline(tr(t), "c")
    a.b += textline(tr("         Games found:"))
    a.label("srtext")
    a.b += bytes(MAX_SEARCH)
    a.label("srfrags")
    a.b += bytes(MAX_SEARCH + 2)
    a.label("pathbuf")
    a.b += bytes(300)
    a.label("regs")
    a.w(0x184, BG, 0x100, 0x5200, 0x102, 0, 0x104, 0, 0x108, 0, 0x10A, 0, 0x8E, 0x2C81, 0x90, 0x2CC1,
        0x92, 0x38, 0x94, 0xD0, 0x106, 0x0C00, 0x10C, 0x11, 0x1FC, 0, 0xFFFF)
    a.label("copper")
    a.w(0x180, BG)
    a.label("bplptr")
    for p in range(5):
        a.w(0xE0 + 4 * p, 0, 0xE2 + 4 * p, 0)
    late = False
    for r in range(ROWS):
        y = 0x2C + r * CH
        if y > 255 and not late:
            a.w(0xFFDF, 0xFFFE)
            late = True
        if r == FIRST:
            a.label("coprows")
        bg, fg = {0: (0x0226, 0x0FFF), FIRST - 1: (BG, 0x0FC0), 18: (BG, 0x0F55)}.get(r, (BG, FG))
        if r > 18:
            fg = 0x0889
        a.w((y & 255) << 8 | 7, 0xFFFE, 0x180, bg, 0x182, fg)
    a.w(0xFFFF, 0xFFFE)
    a.label("msgload")
    a.b += textline(tr("Starting the game..."), "c")
    a.label("msgerr")
    t = textline(tr("No connection (F0:???? EF:????)"), "c")
    for n, k in (("hexf0", b"F0:"), ("hexef", b"EF:")):
        a.lab[n] = len(a.b) + t.index(k) + 3
    a.b += t
    a.label("msgdisk")
    t = textline(tr("Disk error (L:0000 D:0000)"), "c")
    for n, k in (("hexl", b"L:"), ("hexd", b"D:")):
        a.lab[n] = len(a.b) + t.index(k) + 2
    a.b += t
    for n, t in (("msgsaves", "No saved games. In a game: Amiga+F6"), ("msgnone", "No favourites. Add a game: Space"), ("msgfull", "The list of favourites is full"),
                 ("msgsave", "Favourites were not saved")):
        a.label(n)
        a.b += textline(tr(t), "c")
    a.label("savehint")
    a.b += tr("Saved: Amiga+F7").center(PANEL_W).encode("cp852")
    a.label("savecur")
    a.b += f"{SAVES}current-{code}.uss".encode() + b"\0"
    a.label("savetmp")
    a.b += f"{SAVES}work-{code}.uss".encode() + b"\0"
    a.label("saveother")
    a.b += f"{SAVES}other-{code}.uss".encode() + b"\0"
    a.label("savedir")
    a.b += SAVES.encode() + b"\0"
    a.label("savegame")
    a.b += SAVES.encode()
    a.label("saveprefix")
    a.b += f"{code}-".encode()
    a.label("savehex")
    a.b += b"00000000.uss\0"
    a.label("missing")
    a.b += tr("No picture").center(PANEL_W).encode("cp852")
    a.label("pbuf")
    a.b += bytes(PBUF * PANEL_W)
    a.label("picname")
    a.b += PREVIEWS.encode() + b"\0"
    a.label("favname")
    a.b += FAVS_FILE.encode() + b"\0"
    a.b += bytes(len(a.b) & 1)
    a.label("favbuf")
    a.b += EMPTY_FAVS
    a.label("dosname")
    a.b += b"dos.library\0"
    a.label("sys")                              # dos.library, DMACON, INTENA
    a.w(0, 0, 0, 0)
    for n in ("pich", "screenoff", "nodesoff", "gamesoff", "extraoff", "bufoff", "keyoff", "savecrc", "saveblocked", "textsoff"):
        a.label(n)
        a.l(0)
    a.label("font")
    a.b += font
    a.done()

    def put(name, val):
        struct.pack_into(">I", a.b, a.lab[name], val)
    b = a.b
    # lists: kind, count, parent, position, entries, texts (header and row)
    b += bytes(-len(b) % 4)
    nodes = len(b)
    put("nodesoff", nodes)
    b += bytes(16 * len(menus))
    for i, (w, entries) in enumerate(zip(menus, items)):
        struct.pack_into(">HHhHI", b, nodes + 16 * i, w["games"], w.get("count", len(entries)), w["parent"], 0, len(b))
        b += struct.pack(f">{len(entries)}H", *entries)
        struct.pack_into(">I", b, nodes + 16 * i + 12, len(b))
        assert len(w["header"]) == len(w["textline"]) == COLS and entries
        b += w["header"] + w["textline"]
    recs = len(b)
    put("gamesoff", recs)
    b += bytes(16 * len(games))
    for i, g in enumerate(games):
        path = len(b)
        b += g["code"] + b"\0"
        k = g["code"].find(g["caption"])            # the title is usually the start of the file name
        title = path + k if k >= 0 else len(b)
        if k < 0:
            b += g["caption"]
        struct.pack_into(">IIBBBBI", b, recs + 16 * i, path, title, min(len(g["caption"]), TITLE_LEN) - 1, g["disks"], g["letter"], 0,
                         g["crc"])
    b += bytes(-len(b) % 4)
    put("extraoff", len(b))
    for g in games:
        b += struct.pack(">H6B", g.get("picture", 0xFFFF), *g["lines"], 0)
    put("keyoff", len(b))
    for g in games:
        b += struct.pack(">I", g["key"])
    put("textsoff", len(b))
    for g in games:
        b += search_key(g["title"]) + b"\0"
    assert len(games) <= RECORD                       # the search ratings fit in the picture buffer
    b += bytes(-len(b) % 512)
    put("screenoff", len(b))
    put("bufoff", len(b) + 5 * PLANE)
    return bytes(b)


def bootblock():
    a = Asm()
    a.b += b"DOS\0"
    a.l(0, 880)
    a.lea("dosname(pc)", 1)
    a.jsr("-96(a6)")                            # FindResident
    a.one(0x4A00, "l", "d0")
    a.bcc("eq", "fail")
    a.move("l", "d0", "a0")
    a.move("l", "22(a0)", "a0")
    a.moveq(0, 0)
    a.rts()
    a.label("fail")
    a.moveq(-1, 0)
    a.rts()
    a.label("dosname")
    a.b += b"dos.library\0"
    b = a.done()
    b += bytes(1024 - len(b))
    s = 0
    for (x,) in struct.iter_unpack(">I", b):
        s += x
        s = (s & 0xFFFFFFFF) + (s >> 32)
    struct.pack_into(">I", b, 4, ~s & 0xFFFFFFFF)
    return bytes(b)


def make_disk(name, files):
    """ADF image (AmigaDOS OFS); files = {"menu": data, "s/startup-sequence": data}."""
    img = [bytes(512)] * 1760
    boot = bootblock()
    img[0], img[1] = boot[:512], boot[512:]
    free = iter([n for n in range(2, 1760) if n not in (880, 881)])
    used = {880, 881}

    def alloc_block():
        n = next(free)
        used.add(n)
        return n

    def checksum(b, at=20):
        struct.pack_into(">I", b, at, 0)
        struct.pack_into(">I", b, at, -sum(struct.unpack(">128I", b)) & 0xFFFFFFFF)
        return bytes(b)

    def name_hash(n):
        h = len(n)
        for c in n.upper().encode("ascii"):
            h = (h * 13 + c) & 0x7FF
        return h % 72 + 6

    def header(num, n, parent, kind):
        b = bytearray(512)
        struct.pack_into(">I", b, 0, 2)
        if kind != 1:
            struct.pack_into(">I", b, 4, num)
            struct.pack_into(">I", b, 500, parent)
        else:
            struct.pack_into(">I", b, 12, 72)
        b[432:433 + len(n)] = bytes([len(n)]) + n.encode("ascii")
        struct.pack_into(">i", b, 508, kind)
        return b

    root = header(880, name, 0, 1)
    struct.pack_into(">iI", root, 312, -1, 881)
    dirs = {"": (880, root)}

    def insert(dirname, n, num, b):
        _, k = dirs[dirname]
        i = name_hash(n) * 4
        b[496:500] = k[i:i + 4]                 # chain of entries with the same hash
        struct.pack_into(">I", k, i, num)

    for path, data in files.items():
        dirname, _, n = path.rpartition("/")
        if dirname not in dirs:
            num = alloc_block()
            b = header(num, dirname, 880, 2)
            insert("", dirname, num, b)
            dirs[dirname] = (num, b)
        num = alloc_block()
        b = header(num, n, dirs[dirname][0], -3)
        insert(dirname, n, num, b)
        struct.pack_into(">I", b, 324, len(data))
        chunks = [data[i:i + 488] for i in range(0, len(data), 488)]
        blocks = [alloc_block() for _ in chunks]
        for i, c in enumerate(chunks):
            d = bytearray(struct.pack(">6I", 8, num, i + 1, len(c), (blocks + [0])[i + 1], 0) + c.ljust(488, b"\0"))
            img[blocks[i]] = checksum(d)
        struct.pack_into(">I", b, 16, blocks[0])
        cur, cur_num = b, num
        for i in range(0, len(blocks), 72):
            if i:                               # next block with the data list
                ext_num = alloc_block()
                struct.pack_into(">I", cur, 504, ext_num)
                img[cur_num] = checksum(cur)
                cur, cur_num = bytearray(512), ext_num
                struct.pack_into(">II", cur, 0, 16, ext_num)
                struct.pack_into(">I", cur, 500, num)
                struct.pack_into(">i", cur, 508, -3)
            group = blocks[i:i + 72]
            struct.pack_into(">I", cur, 8, len(group))
            for j, x in enumerate(group):
                struct.pack_into(">I", cur, 308 - 4 * j, x)
        img[cur_num] = checksum(cur)
    for num, b in dirs.values():
        img[num] = checksum(b)
    bitmap = bytearray(b"\xff" * 512)
    for n in used:
        i = 4 + (n - 2) // 32 * 4
        struct.pack_into(">I", bitmap, i, struct.unpack_from(">I", bitmap, i)[0] & ~(1 << (n - 2) % 32))
    img[881] = checksum(bitmap, 0)
    return b"".join(img)


# ---------------------------------------------------------------- menu pages
def textline(s, how="l"):
    s = s[:COLS]
    s = s.center(COLS) if how == "c" else s.ljust(COLS)
    return s.replace("◄", "\x11").replace("►", "\x10").encode("cp852", "replace")


def letter_number(title):
    c = plain_text(title)[:1]
    return ord(c) - 96 if "a" <= c <= "z" else 0


def search_key(title):
    """Title without spaces and signs; the first character of each word has the top bit set."""
    out = b""
    for x in re.findall(r"[a-z0-9]+", re.sub(r"['`]", "", plain_text(title.replace("\u2019", "'")))):
        out += bytes([ord(x[0]) | 0x80]) + x[1:].encode()
    return out


def encode_path(file):
    """Path without ADF/; a file name that repeats the folder name is replaced by character 1."""
    parts = file.split("/")[1:]
    if len(parts) > 2 and parts[-1].startswith(parts[-2]):
        parts[-1] = "\x01" + parts[-1][len(parts[-2]):]
    return (GAMES_VOL + "/".join(parts)).encode("ascii")


def manual_page(num):
    title, body = texts.manual()[num]
    lines = body.strip("\n").split("\n")
    assert len(lines) <= PER_PAGE and all(len(x) <= 36 for x in lines), [x for x in lines if len(x) > 36]
    t = [b" " * COLS] * ROWS
    t[0] = textline(tr("  USER MANUAL"))
    t[FIRST - 1] = textline("  " + title.ljust(31) + f"◄{num + 1}/{len(texts.manual())}►")
    for i, x in enumerate(lines):
        t[FIRST + i] = textline("  " + x)
    t[19] = textline(tr("◄ ►: other pages"), "c")
    t[20] = textline(tr("Esc, Enter or F1: back to the menu"), "c")
    return b"".join(t)


def wrap_title(t):
    """Splits a title into 3 lines below the picture: starts of lines 2 and 3, and 3 lengths."""
    starts, lengths, pos = [], [], 0
    for x in textwrap.wrap(t, PANEL_W, break_on_hyphens=False)[:3]:
        k = t.index(x, pos)
        starts.append(k)
        lengths.append(len(x))
        pos = k + len(x)
    return (starts + [0, 0, 0])[1:3] + (lengths + [0, 0, 0])[:3]


def menu_data(games, machine):
    games = [dict(g) for g in games]
    for g in games:
        g["letter"] = letter_number(g["title"])
        g["code"] = encode_path(g["file"])
        g["crc"] = zlib.crc32(g["file"].encode())
        parts = g["file"].split("/")               # how to recognise the game in a saved state: its folder or its only file
        g["key"] = zlib.crc32("/".join(parts[:-1] if len(parts) > 3 else parts).encode())
        g["caption"] = to_ascii(g["title"])[:54].encode("ascii").rstrip() or b"?"
        g["lines"] = wrap_title(g["caption"].decode("ascii"))
    games.sort(key=lambda g: (g["letter"], plain_text(g["title"]), g["file"]))
    assert len({g["crc"] for g in games}) == len({g["key"] for g in games}) == len(games)
    menus, items = [], []

    def add_list(name, parent, entries, total, is_games=1):
        menus.append(dict(games=is_games, parent=parent, header=textline("  " + name),
                          textline=textline("  " + name.ljust(30) + str(total).rjust(6))))
        items.append(entries)
        return len(menus) - 1

    add_list(tr("Choose a list"), -1, [], len(games), 0)
    items[0].append(add_list(tr("Favourites"), 0, [0] * MAX_FAVS, ""))
    assert items[0] == [FAV_NODE]
    items[0].append(add_list(tr("Saved games"), 0, [0] * len(games), ""))
    assert items[0] == [FAV_NODE, SAVE_NODE]
    menus[FAV_NODE]["count"] = menus[SAVE_NODE]["count"] = 0       # filled in by the program on the Amiga
    assert add_list(tr("Search:"), 0, [0] * len(games), "") == SEARCH_NODE
    menus[SEARCH_NODE]["count"] = 0
    az = add_list(tr("Alphabetical (A-Z)"), 0, [], len(games), 0)
    items[0].append(az)
    letters = [0] * 27
    for n in range(27):
        entries = [i for i, g in enumerate(games) if g["letter"] == n]
        if entries:
            letters[n] = add_list(chr(64 + n) if n else "0-9", az, entries, len(entries))
            items[az].append(letters[n])
    for genre in sorted({MERGED.get(g["genre"], g["genre"]) for g in games}, key=lambda t: plain_text(tr(t))):
        entries = [i for i, g in enumerate(games) if MERGED.get(g["genre"], g["genre"]) == genre]
        items[0].append(add_list(tr(genre), 0, entries, len(entries)))
    t = [b" " * COLS] * ROWS
    t[0] = textline(tr("  GAME LIST") + machine.rjust(COLS - 2 - len(tr("  GAME LIST"))))
    t[19] = textline(tr("F2:search Enter:OK Space:\x03 Esc:back"), "c")
    t[20] = textline(tr("F1:help  Amiga+ F9:disks F10:options"), "c")
    return b"".join(t), menus, items, games, letters


def starter(file):
    """Small program on the disk: loads the menu from the stick or, failing that, slower from the disk."""
    a = Asm()
    a.move("l", "0x4", "a6")
    a.lea("dosname(pc)", 1)
    a.moveq(0, 0)
    a.jsr("-552(a6)")                           # OpenLibrary
    a.move("l", "d0", "d4")
    a.bcc("eq", "bad")
    a.moveq(0, 0)
    a.move("l", "d0", "a1")
    a.jsr("-294(a6)")                           # FindTask(0)
    a.move("l", "d0", "a0")
    a.move("l", "184(a0)", "d5")
    a.move("l", "a0", "a4")
    a.moveq(-1, 0)
    a.move("l", "d0", "184(a0)")                # pr_WindowPtr: no requester when the folder is missing
    a.move("l", "d4", "a6")
    a.lea("file(pc)", 0)
    a.move("l", "a0", "d1")
    a.jsr("-150(a6)")                           # LoadSeg
    a.move("l", "d5", "184(a4)")
    a.one(0x4A00, "l", "d0")
    a.bcc("ne", "loaded")
    a.lea("fallback(pc)", 0)
    a.move("l", "a0", "d1")
    a.jsr("-150(a6)")
    a.one(0x4A00, "l", "d0")
    a.bcc("eq", "bad")
    a.label("loaded")
    a.reg(0xD000, "l", "d0", 0)                 # BCPL address * 4 = segment, the code is 4 bytes further
    a.reg(0xD000, "l", "d0", 0)
    a.move("l", "d0", "a0")
    a.jsr("4(a0)")
    a.label("bad")
    a.moveq(20, 0)
    a.rts()
    a.label("dosname")
    a.b += b"dos.library\0"
    a.label("file")
    a.b += file.encode("ascii") + b"\0"
    a.label("fallback")
    a.b += b"DF0:menu\0"
    b = bytes(a.done())
    b += bytes(-len(b) % 4)
    n = len(b) // 4
    return struct.pack(">8I", 0x3F3, 0, 1, 0, 0, n, 0x3E9, n) + b + struct.pack(">I", 0x3F2)


def adf(games, machine):
    prog = program(load_font(), *menu_data(games, machine), "A" + machine.split()[-1])
    if len(prog) > 300_000:
        raise SystemExit(tr("Too many games for one menu disk."))
    print(f"   menu program: {len(prog) // 1024} KB")
    n = len(prog) // 4
    whole = n + (5 * PLANE + RECORD) // 4 + 1      # screen and picture buffer: memory only, not on the disk
    # AmigaDOS program: one segment in CHIP memory
    exe = struct.pack(">8I", 0x3F3, 0, 1, 0, 0, whole | 0x40000000, 0x3E9, n) + prog + struct.pack(">I", 0x3F2)
    prg = f"menu-a{machine.split()[-1]}.prg"
    return make_disk("Menu", {"s/startup-sequence": b"start\n", "start": starter(GAMES_VOL + prg), "menu": exe}), prg, exe


def find_root():
    if len(sys.argv) > 1:
        return Path(sys.argv[1])
    for c in string.ascii_uppercase[3:]:
        r = Path(f"{c}:\\")
        try:
            if (r / "ADF").is_dir() and (r / "THEA1200").is_dir():
                return r
        except OSError:
            pass
    return HERE.parent


def use_folder(menu_dir):
    """Keep games.txt, pictures.txt and the genres in this Menu folder (used by the Windows program)."""
    global GAME_LIST, GENRES
    menu_dir = Path(menu_dir)
    texts.set_language(texts.read_language(menu_dir) or texts.language)
    GAME_LIST = menu_dir / "games.txt"
    if (menu_dir / "genres.txt").is_file():
        GENRES = menu_dir / "genres.txt"
    pictures.INDEX = menu_dir / "pictures.txt"
    pictures.PICTURE_DIR = menu_dir.parent / "Game pictures"


def build(root):
    """Builds both menu disks; returns the number of games for each Amiga."""
    print(tr("Folder with the games:"), root / "ADF")
    found, old = scan(root), load_list()
    for file, g in found.items():
        if file in old:
            g.update({k: old[file][k] for k in ("genre", "title", "amiga")})
    favs = root / "Favourites" / "favourites.dat"
    if not favs.exists():                       # never overwrite existing favourites
        favs.parent.mkdir(exist_ok=True)
        favs.write_bytes(EMPTY_FAVS)
    (root / "Saves").mkdir(exist_ok=True)
    save_list(list(found.values()) + [g for p, g in old.items() if p not in found])
    ok, count = [], {}
    for g in found.values():
        if not g["file"].isascii() or len(g["file"]) > 250:
            print(tr("SKIPPED (not plain ASCII, or name too long):"), g["file"])
        else:
            ok.append(g)
    pictures.build_previews(ok, root / "ADF" / PREVIEWS.split(":")[1])
    for amiga, machine_name in (("A500", "Amiga 500"), ("A1200", "Amiga 1200")):
        lst = [g for g in ok if g["amiga"].lower() in ("both", amiga.lower())]
        count[amiga] = len(lst)
        if not lst:
            print(tr("{machine}: no games, no menu was made", machine=machine_name))
            continue
        out = root / "ADF" / f"menu-{amiga.lower()}.adf"
        picture, prg, exe = adf(lst, machine_name)
        out.write_bytes(picture)
        out.with_name(prg).write_bytes(exe)     # the same program, loaded quickly straight from the stick
        print(tr("{machine}: {n} games", machine=machine_name, n=len(lst)), "->", out)
    return count


def main():
    texts.set_language(texts.read_language(HERE) or "en")
    build(find_root())


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    main()
