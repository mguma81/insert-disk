"""Insert Disk: a window that prepares a USB stick for the THEA1200 game menu (Windows).

Everything is drawn into a small picture with the menu's own pixel font and enlarged without smoothing.
The class Ui holds the whole logic and needs no window, so it can be tested; run() connects it to tkinter.
"""
import math
import queue
import random
import struct
import sys
import threading
import traceback
from pathlib import Path

HOME = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
STICK_FILES = HOME / "usb-stick"
sys.path.insert(0, str(STICK_FILES / "Menu"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from PIL import Image, ImageDraw  # noqa: E402

import drives as disks  # noqa: E402
import menu  # noqa: E402
import setup_games as core  # noqa: E402
import texts  # noqa: E402
from texts import tr  # noqa: E402

VERSION = core.VERSION
BLUE, WHITE, BLACK, ORANGE = (0, 85, 170), (255, 255, 255), (0, 0, 34), (255, 136, 0)
COLS, ROWS, CW, CH = 56, 26, 8, 12
W, H = COLS * CW, ROWS * CH
PACKAGE_URL = "https://retrogames.biz/links/thea1200/whdload"
RELEASES_URL = "https://github.com/mguma81/insert-disk/releases"
STEPS = ("Stick", "Games", "Options", "Ready")
DEFAULTS = ("Next", "Update", "Start", "Done", "Open web page", "Choose folder", "Insert disk!", "Close", "Look again")
menu.FONT, menu.GENRES = STICK_FILES / "Menu" / "font.txt", STICK_FILES / "Menu" / "genres.txt"
GLYPHS = menu.load_font()


class Ui:
    def __init__(self, hooks):
        self.hooks = hooks                      # drives(), format(), windows_format(), folder(), zip_file(), open_url(), sound(on), close()
        self.page, self.buttons, self.focus = "welcome", [], 0
        self.root = self.source = self.plan = None
        self.drives, self.drive, self.message = [], -1, ""
        self.found = None                       # version of the menu on the stick
        self.fs, self.typed, self.inside = "exFAT", "", []
        self.pictures, self.speed, self.sound = False, 200, True
        self.scroll, self.frame, self.shown = 0, 0, ""
        self.job, self.events, self.cancel = None, queue.Queue(), threading.Event()
        self.done = self.total = 0
        self.text = self.title = ""
        self.result = []
        self.img = Image.new("RGB", (W, H), BLUE)
        self.d = ImageDraw.Draw(self.img)

    # ------------------------------------------------ drawing
    def write(self, col, row, s, fg=WHITE, x=None, y=None):
        px, py = col * CW if x is None else x, row * CH if y is None else y
        for c in menu.to_screen(tr(s)):
            for j in range(CH):
                b = GLYPHS[c * CH + j]
                if b:
                    for i in range(8):
                        if b >> (7 - i) & 1 and 0 <= px + i < W:
                            self.img.putpixel((px + i, py + j), fg)
            px += CW

    def lines(self, row, *text, fg=WHITE):
        for i, s in enumerate(map(tr, text)):
            assert len(s) <= COLS - 3 or getattr(sys, "frozen", False), s      # noticed in the tests, cut in the .exe
            self.write(2, row + i, s[:COLS - 3], fg)

    def button(self, col, row, label, action, on=True):
        """label is the English text; it also identifies the button."""
        w = (len(tr(label)) + 2) * CW
        self.buttons.append(((col * CW, row * CH - 3, col * CW + w, row * CH + CH + 3), label, action, on))

    def floppy(self, x, y, k=1.0, label=""):
        """Our own drawing of a 3.5 inch disk."""
        d, p = self.d, lambda a, b: (x + round(a * k), y + round(b * k))
        d.polygon([p(0, 0), p(88, 0), p(96, 8), p(96, 96), p(0, 96)], fill=BLACK, outline=WHITE)
        d.rectangle([*p(24, 0), *p(72, 34)], fill=WHITE)
        d.rectangle([*p(56, 5), *p(65, 29)], fill=BLACK)
        d.rectangle([*p(12, 46), *p(84, 96)], fill=WHITE)
        d.rectangle([*p(12, 46), *p(84, 54)], fill=ORANGE)
        for i in range(3):
            d.line([*p(18, 66 + i * 9), *p(78, 66 + i * 9)], fill=BLUE)
        if label:
            d.rectangle([*p(14, 60), *p(82, 78)], fill=WHITE)
            self.write(0, 0, label, BLUE, x=x + round(48 * k) - len(tr(label)) * 4, y=y + round(63 * k))

    def mark(self, row, ok, text):
        if ok:
            y = row * CH + 2
            self.d.line([(16, y + 4), (19, y + 7), (25, y)], fill=ORANGE, width=2)
        else:
            self.d.rectangle([16, row * CH + 2, 24, row * CH + 9], outline=WHITE)
        self.write(5, row, tr(text)[:COLS - 6], WHITE)

    def render(self):
        self.d.rectangle([0, 0, W, H], fill=BLUE)
        self.buttons = []
        self.d.rectangle([0, 0, W, CH], fill=WHITE)
        self.write(1, 0, "Insert Disk", BLUE)
        for y in (3, 6, 9):
            self.d.line([(13 * CW, y), (W - 13 * CW, y)], fill=BLUE)
        self.write(COLS - 12, 0, "Sound: on" if self.sound else "Sound: off", BLUE)
        self.buttons.append((((COLS - 12) * CW, 0, W, CH), "", self.toggle_sound, True))
        getattr(self, "page_" + self.page)()
        self.spread_buttons()
        live = [i for i, b in enumerate(self.buttons) if b[1] and b[3]]
        if live and (self.focus not in live or self.shown != (self.page, len(live), self.buttons[live[-1]][1])):      # new page: its usual next step
            names = [b[1].strip() for b in self.buttons]
            best = [names.index(x) for x in DEFAULTS if x in names and names.index(x) in live]
            self.focus = best[0] if best else live[0]
        self.shown = (self.page, len(live), self.buttons[live[-1]][1] if live else "")
        for i, ((x0, y0, x1, y1), label, _, on) in enumerate(self.buttons):
            if label:
                chosen = i == self.focus and on
                self.d.rectangle([x0, y0, x1, y1], fill=ORANGE if chosen else BLUE, outline=WHITE if on else (90, 140, 200))
                self.write(0, 0, label, BLACK if chosen else WHITE if on else (90, 140, 200), x=x0 + CW, y=y0 + 3)
        return self.img

    def spread_buttons(self):
        """Longer words in another language: move the buttons of a row apart."""
        rows = {}
        for i, ((x0, y0, x1, y1), label, *_) in enumerate(self.buttons):
            if label:
                rows.setdefault(y0, []).append(i)
        for row in rows.values():
            row.sort(key=lambda i: self.buttons[i][0][0])
            limit = W - 2 * CW
            for i in reversed(row):                     # nothing past the right edge, nothing on top of each other
                (x0, y0, x1, y1), *rest = self.buttons[i]
                move = max(0, x1 - limit)
                self.buttons[i] = ((x0 - move, y0, x1 - move, y1), *rest)
                limit = x0 - move - CW

    def choice(self, col, row, label, on, action):
        self.button(col, row, label, action)
        if on:
            self.write(col + len(tr(label)) + 3, row, "\x11 " + tr("yes"), ORANGE)

    def steps(self, now):
        col = 2
        for i, s in enumerate(map(tr, STEPS)):
            if i == now:
                self.d.rectangle([col * CW - 3, 2 * CH - 2, (col + len(s)) * CW + 2, 3 * CH + 1], fill=ORANGE)
            self.write(col, 2, s, BLACK if i == now else WHITE)
            col += len(s) + 3
        self.d.line([(16, 3 * CH + 6), (W - 16, 3 * CH + 6)], fill=WHITE)

    # ------------------------------------------------ pages
    def page_welcome(self):
        bob = round(3 * math.sin(self.frame / 5))
        self.floppy(W // 2 - 48, 22 + bob, 1, "1990")
        s = tr("Back to the Amiga days")
        self.write((COLS - len(s)) // 2, 11, s, ORANGE)
        self.lines(13, "Remember? You put in a disk, heard the drive",
                   "and waited for the game to load.", "",
                   "This program prepares a USB stick, so that your",
                   "THEA1200 plays your own games the same way.", "",
                   "Nothing on the console is changed.")
        self.button(24, 22, "Start", self.go_stick)
        for col, (code, name) in zip((4, 43), texts.LANGUAGES.items()):
            self.button(col, 22, name, lambda code=code: self.set_language(code))
            if code == texts.language:
                self.d.rectangle([col * CW, 23 * CH + 6, (col + len(name) + 2) * CW, 23 * CH + 8], fill=ORANGE)
        self.write(2, 25, tr("Unofficial hobby project by GuMa. Version {v}", v=VERSION), (150, 190, 230))

    def set_language(self, code):
        """The language of this window, and of the menu on the stick."""
        texts.set_language(code)

    def go_stick(self):
        self.drives, self.drive, self.page, self.message = self.hooks.drives(), -1, "stick", ""

    def page_stick(self):
        self.steps(0)
        self.lines(4, "Which USB stick is for the THEA1200?")
        for i, dr in enumerate(self.drives[:7]):
            y = 6 + i
            if i == self.drive:
                self.d.rectangle([12, y * CH - 1, W - 16, y * CH + CH - 1], fill=WHITE)
            self.write(2, y, f"{dr.path:<4}{tr(dr.label)[:16]:<18}{dr.fs or '-':<8}" + tr("{n} GB free", n=f"{dr.free / 2**30:7.1f}"), BLUE if i == self.drive else WHITE)
            self.buttons.append(((12, y * CH, W - 16, y * CH + CH), "", lambda i=i: self.pick(i), True))
        if not self.drives:
            self.lines(6, "No USB stick found. Plug it in and press Look again.", fg=ORANGE)
        self.lines(14, "The stick must be formatted as exFAT or FAT32.",
                   "Its contents stay as they are, unless you format it.")
        self.lines(17, *self.wrap(self.message), fg=ORANGE)
        self.button(2, 23, "Look again", self.go_stick)
        self.button(16, 23, "Other folder", self.other_folder)
        if self.drive >= 0 and self.drives[self.drive].removable:
            self.button(31, 23, "Format...", self.go_format)
        self.button(46, 23, "Next", self.stick_chosen, self.root is not None and self.drive != -1)

    def pick(self, i):
        dr = self.drives[i]
        fs = dr.fs
        self.drive, self.message = i, ""
        self.root = Path(dr.path)
        if fs.upper() not in ("FAT32", "EXFAT"):
            self.root, self.message = None, tr(
                "The console cannot read {fs}. It has to be formatted as exFAT or FAT32.", fs=fs or tr("this stick"))
        else:
            if dr.gpt:
                self.message = "This stick has a GPT partition table. The console may not see it; an MBR one is needed."
            self.check_root()

    def go_format(self):
        dr = self.drives[self.drive]
        root = Path(dr.path)
        try:
            self.inside = sorted(p.name for p in root.iterdir() if p.name != "System Volume Information") if dr.fs else []
        except OSError:
            self.inside = [tr("(cannot be read)")]
        if dr.fs and core.old_edition(root):
            self.message = "This stick holds the older Polish edition with its favourites and saves. Update it instead of formatting."
            return
        self.fs = "FAT32" if dr.size and dr.size <= disks.FAT32_LIMIT else "exFAT"
        self.typed, self.message, self.page = "", "", "format"

    def page_format(self):
        self.steps(0)
        dr = self.drives[self.drive]
        self.lines(4, "Format the stick", fg=ORANGE)
        size = f", {dr.size / 2**30:.1f} GB" if dr.size else ""
        self.lines(5, tr("Drive {drive} {label}{size}", drive=dr.path[:2], label=tr(dr.label)[:20] or tr("(no name)"), size=size), "Formatting ERASES EVERYTHING on it. No undo.")
        if self.inside:
            names = ", ".join(self.inside)
            self.lines(8, tr("Now on the stick: {n} files and folders:", n=len(self.inside)), fg=ORANGE)
            self.lines(9, (names if len(names) <= 51 else names[:48] + "...") + " ")
        else:
            self.lines(8, "The stick looks empty.")
        for col, fs, note in ((4, "FAT32", "up to 32 GB"), (30, "exFAT", "any size")):
            self.button(col, 11, fs, lambda fs=fs: self.set(fs=fs), not disks.why_not(dr, fs))
            self.write(col + 8, 11, "\x11 " + tr("yes") if self.fs == fs else note, ORANGE if self.fs == fs else WHITE)
        self.lines(14, "To go on, type the word FORMAT:")
        col = len(tr("To go on, type the word FORMAT:")) + 3
        self.d.rectangle([col * CW - 4, 14 * CH - 3, (col + 8) * CW, 15 * CH + 2], outline=WHITE)
        self.write(col, 14, self.typed + ("_" if len(self.typed) < 6 and self.frame // 6 % 2 else ""), ORANGE)
        self.lines(17, *self.wrap(self.message), fg=ORANGE)
        self.button(2, 23, "Back", self.go_stick)
        self.button(12, 23, "Windows format", self.windows_format)
        self.button(41, 23, "Format now", self.do_format, self.typed == "FORMAT")

    def windows_format(self):
        self.hooks.windows_format(self.drives[self.drive])
        self.go_stick()

    def do_format(self):
        dr, fs = self.drives[self.drive], self.fs
        self.typed = ""

        def work():
            try:
                return self.hooks.format(dr, fs)
            except disks.FormatError as e:
                raise core.Problem(str(e)) from e

        def ready(new):
            self.go_stick()
            for i, d in enumerate(self.drives):
                if d.path == new.path:
                    self.pick(i)
                    if self.root:
                        self.message = tr("The stick is formatted as {fs}.", fs=new.fs) + " " + tr(self.message or "Press Next.")
        self.start("Formatting the stick", work, ready)
        self.may_stop = False

    def other_folder(self):
        f = self.hooks.folder(tr("The stick, or a folder to try things out"))
        if not f:
            return
        f = Path(f).resolve()
        known = any((f / x).is_dir() for x in ("ADF", "THEA1200"))
        self.drive, self.root = -2, f
        if not known and any(f.iterdir()):
            self.root, self.message = None, "This folder holds other files. Choose an empty folder or your THEA1200 stick."
        else:
            self.message = tr("Chosen: {folder}", folder=f)
            self.check_root()

    def check_root(self):
        if self.root and core.old_edition(self.root):
            self.message = "The older Polish menu is on this stick. Press Next to update it."
        elif self.root:
            self.found = core.stick_version(self.root)
            if self.found and self.found != VERSION and not self.message.startswith("This stick has a GPT"):
                self.message = tr("Menu {stick} is on this stick, this program has version {program}.", stick=self.found, program=VERSION)

    def stick_chosen(self):
        self.message, self.found = "", core.stick_version(self.root)
        if core.old_edition(self.root):
            self.page = "convert"
        elif self.found and self.found != VERSION:
            self.page = "update"
        else:
            self.start("Copying the menu files", self.work_install, self.after_install)

    def page_update(self):
        self.steps(0)
        newer = core.version_key(self.found) > core.version_key(VERSION)
        self.lines(4, "The stick has a newer menu" if newer else "The menu on the stick can be updated", fg=ORANGE)
        self.lines(6, tr("On the stick: version {v}", v=self.found), tr("This program: version {v}", v=VERSION))
        self.button(2, 23, "Back", self.go_stick)
        if newer:
            self.lines(9, "Nothing was changed on it. Please download", "the newer Insert Disk and use that one.")
            self.button(38, 23, "Open web page", lambda: self.hooks.open_url(RELEASES_URL))
            return
        self.lines(9, "These stay as they are: games, favourites, saved", "games, pictures and the drive speed.")
        self.lines(12, "If you changed a settings file (.cfg) or genres.txt,", "your version is kept next to it as .old.")
        if texts.read_language(self.root / "Menu") not in (None, texts.language):
            self.lines(15, tr("The menu will change its language to: {language}", language=texts.LANGUAGES[texts.language]), fg=ORANGE)
        self.lines(17, *self.wrap(self.message)[:2], fg=ORANGE)
        self.lines(20, "Do not remove the stick until the program is ready.", "You can add games after the update.")
        self.button(44, 23, "Update", lambda: self.start("Copying the menu files", self.work_update, self.finished))

    def page_convert(self):
        """The older Polish edition, made before the first published version."""
        self.steps(0)
        self.lines(4, "The older Polish menu is on this stick", fg=ORANGE)
        self.lines(6, tr("This program changes it into version {v}.", v=VERSION), "Games, genres, pictures, favourites, saved games and",
                   "the drive speed are taken over.")
        self.lines(10, "The old folders Ulubione and Zapisy stay as a copy.", "Other old files go to the folder Set aside.")
        if texts.language != "pl":
            self.lines(14, tr("The menu will change its language to: {language}", language=texts.LANGUAGES[texts.language]), fg=ORANGE)
        self.lines(16, *self.wrap(self.message)[:2], fg=ORANGE)
        self.lines(19, "Do not remove the stick until the program is ready.", "You can add games after the update.")
        self.button(2, 23, "Back", self.go_stick)
        self.button(44, 23, "Update", lambda: self.start("Updating the older menu", self.work_convert, self.finished))

    def work_convert(self):
        self.message = ""
        count, saves, favourites = core.convert_old(STICK_FILES, self.root, self.progress)
        self.speed = core.drive_speed(self.root)
        return [tr("The menu now has version {v}", v=VERSION),
                *(tr("{machine}: {n} games", machine=m, n=count[k]) for m, k in (("Amiga 500", "A500"), ("Amiga 1200", "A1200"))),
                tr("Saved games: {saves}, favourites: {favourites}", saves=saves, favourites=favourites)]

    def work_update(self):
        self.message = ""
        self.work_install()
        core.set_drive_speed(self.root, self.speed)
        return [tr("The menu now has version {v}", v=VERSION)] + self.work_menu()

    def work_install(self):
        self.speed = core.drive_speed(self.root)
        core.install_menu_files(STICK_FILES, self.root, self.progress)

    def after_install(self, _):
        self.page = "games"

    def show(self, page):
        self.page = page

    def page_games(self):
        self.steps(1)
        self.lines(4, "Your games", fg=ORANGE)
        self.lines(6, "Choose the folder with new disk images (ADF, ZIP).", "They are copied and sorted from A to Z;",
                   "the disks of one game are put together.", "Your folder itself is not changed.")
        self.lines(11, "Are the games already in the ADF folder of the stick?", "Then press Use the stick.")
        self.lines(14, "You will see the plan before anything is moved.")
        self.lines(17, *self.wrap(self.message), fg=ORANGE)
        self.button(2, 20, "Choose folder", self.choose_games)
        self.button(19, 20, "Use the stick", lambda: self.look(None))
        self.button(2, 23, "Back", self.go_stick)
        if core.can_undo(self.root):
            self.button(36, 23, "Undo last sorting", self.undo)

    def choose_games(self):
        f = self.hooks.folder(tr("Folder with your games"))
        if f:
            self.look(f)

    def look(self, source):
        self.source, self.message = source, ""
        self.start("Looking at your games", lambda: core.make_plan(self.root, source, self.progress), self.planned)

    def planned(self, plan):
        self.plan, self.scroll, self.page = plan, 0, "plan"
        self.list = [("ADF/" + files[0][1] + (f"  +{len(files) - 1}" if len(files) > 1 else ""), WHITE) for _, files in plan.games]
        notes = [(x, ORANGE) for x in plan.problems + plan.unsure]
        if notes:
            self.list = [("Please check:", ORANGE)] + [("  " + a, c) for a, c in notes] + [("", WHITE), ("Games:", ORANGE)] + self.list

    def page_plan(self):
        self.steps(1)
        p = self.plan
        self.lines(4, tr("New games: {games} ({disks} disks). In place: {sorted} disks.", games=len(p.games), disks=p.disks, sorted=p.sorted),
                   tr("Duplicates: {dupes}. Problems: {bad}. Nothing is deleted.", dupes=p.duplicates, bad=len(p.problems)))
        self.d.rectangle([12, 7 * CH - 4, W - 13, 21 * CH + 2], outline=WHITE)
        n = 14
        self.scroll = max(0, min(self.scroll, len(self.list) - n))
        for i, (s, c) in enumerate(self.list[self.scroll:self.scroll + n]):
            s = s if len(s) <= 51 else s[:36] + "..." + s[-12:]
            self.write(2, 7 + i, s, c)
        if not self.list:
            self.lines(9, "No new games. The menu can still be refreshed.")
        if len(self.list) > n:
            size, span = 14 * CH, len(self.list)
            y = 7 * CH - 2 + size * self.scroll // span
            self.d.rectangle([W - 18, y, W - 15, y + max(6, size * n // span)], fill=ORANGE)
        self.button(2, 23, "Back", lambda: self.show("games"))
        self.button(44, 23, "Next", lambda: self.show("versions" if p.updates else "options"))

    def page_versions(self):
        """Files with the name of a game on the stick, but with other contents."""
        self.steps(1)
        p, names = self.plan, list(self.plan.updates.values())
        self.lines(4, "Other versions of games on the stick", fg=ORANGE)
        self.lines(5, tr("Same name, other contents. Disks: {n}", n=len(names)))
        for i, s in enumerate(names[:6] if len(names) < 7 else names[:5] + ["..."]):
            self.write(3, 7 + i, s if len(s) <= 50 else s[:35] + "..." + s[-12:])
        self.choice(4, 14, "Keep both", not p.replace, lambda: setattr(p, "replace", False))
        self.choice(30, 14, "Replace old", p.replace, lambda: setattr(p, "replace", True))
        self.lines(16, "Replace old: the game stays in favourites, the old", "disk goes to the folder Set aside. You can undo it.")
        self.lines(19, "Careful: a disk also differs if a game saved to it.", "Old saved states may not fit a new version.")
        self.button(2, 23, "Back", lambda: self.show("plan"))
        self.button(44, 23, "Next", lambda: self.show("options"))

    def page_options(self):
        self.steps(2)
        self.lines(4, "Pictures of the games", fg=ORANGE)
        self.lines(5, "From GitHub (libretro-thumbnails), only for the games", "you have. Titles are compared on this computer.")
        self.choice(4, 8, "Download pictures", self.pictures, lambda: self.set(pictures=True))
        self.choice(32, 8, "No pictures", not self.pictures, lambda: self.set(pictures=False))
        self.lines(10, "Disk drive", fg=ORANGE)
        self.lines(11, "As in 1990: like a real Amiga. Faster: twice that.")
        self.choice(4, 13, "As in 1990", self.speed == 100, lambda: self.set(speed=100))
        self.choice(32, 13, "Faster", self.speed == 200, lambda: self.set(speed=200))
        have = all(core.has_kickstart(self.root, e) for e in core.KICKSTARTS)
        self.lines(15, "Kickstart files", fg=ORANGE)
        if have:
            self.mark(16, True, "Already on the stick")
        else:
            self.lines(16, "The console copies them at the first start. Or get", "them now, with the package from Retro Games:")
            self.button(4, 19, "Get the package", self.go_package)
        self.write(2, 21, "Do not remove the stick until the program is ready.", (150, 190, 230))
        self.button(2, 23, "Back", lambda: self.show("plan"))
        self.button(40, 23, "Insert disk!", self.go_work)

    def go_package(self):
        self.page, self.message = "package", ""

    def page_package(self):
        self.steps(2)
        ok = all(core.has_kickstart(self.root, e) for e in core.KICKSTARTS)
        self.lines(4, "The THEA1200 WHDLoad package (optional)", fg=ORANGE)
        self.lines(6, "It holds the Kickstart files, and with it the console", "can also play WHDLoad games (.lha).")
        self.lines(9, "1. Open the web page and press Download there.", "2. Come back, press Choose ZIP and pick that file.",
                   "   This program unpacks it for you.")
        for i, entry in enumerate(core.KICKSTARTS):
            self.mark(13 + i, core.has_kickstart(self.root, entry), tr("Kickstart for {amiga}", amiga=entry))
        self.lines(16, *self.wrap(self.message)[:3], fg=ORANGE)
        self.button(2, 20, "Open web page", lambda: self.hooks.open_url(PACKAGE_URL))
        self.button(19, 20, "Choose ZIP", self.choose_zip)
        if ok:
            self.button(44, 23, "Done", lambda: self.show("options"))
        else:
            self.button(2, 23, "Back", lambda: self.show("options"))
            self.lines(18, "No luck? Go back: the console has these files, too.")

    def choose_zip(self):
        f = self.hooks.zip_file()
        if f:
            self.message = ""
            self.start("Unpacking the package", lambda: core.install_package(f, self.root, self.progress),
                       lambda _: self.show("package"))

    def set(self, **kw):
        self.__dict__.update(kw)

    def go_work(self):
        self.start("Sorting the games", self.work_all, self.finished)

    def work_all(self):
        out = []
        core.apply_plan(self.plan, self.progress)
        core.set_drive_speed(self.root, self.speed)
        if self.pictures:
            self.events.put(("title", "Getting the pictures"))
            try:
                new, have, games = core.get_pictures(self.root, self.progress)
                out.append(tr("Pictures: {have} of {all} games", have=have, all=games))
            except core.Problem as e:
                out.append(str(e))
        return self.work_menu() + out

    def work_menu(self):
        self.events.put(("title", "Building the menu"))
        self.progress(0, 0, "This can take a few minutes with many pictures")
        count, _ = core.build_menu(self.root)
        return [tr("{machine}: {n} games", machine=m, n=count[k]) for m, k in (("Amiga 500", "A500"), ("Amiga 1200", "A1200"))]

    def finished(self, result):
        self.result, self.page, self.plan = result, "done", None

    def page_done(self):
        self.steps(3)
        self.floppy(W - 100, 4 * CH, 0.8, "READY")
        self.write(2, 4, "Your disk is ready!", ORANGE)
        for i, s in enumerate(self.result[:4]):
            self.lines(6 + i, s[:40])
        self.lines(11, "1. Eject the stick and put it in the THEA1200.",
                   "2. Media Access, A, choose Amiga 500, A, then HOME.",
                   "3. On the insert-disk screen press Amiga+F8.",
                   *(() if all(core.has_kickstart(self.root, e) for e in core.KICKSTARTS) else
                     ("The first start takes a little longer: the console", "copies its own Kickstart files to the stick.")), "",
                   "Dim the lights, pick a game and enjoy the wait.")
        self.lines(20, *self.wrap(self.message), fg=ORANGE)
        self.button(2, 23, "Add games", lambda: self.show("games"))
        if core.can_undo(self.root):
            self.button(15, 23, "Undo sorting", self.undo)
        self.button(45, 23, "Close", self.hooks.close)

    def undo(self):
        def work():
            left = core.undo(self.root, self.progress)
            self.events.put(("title", "Building the menu"))
            count, _ = core.build_menu(self.root)
            return left, count

        def ready(result):
            left, count = result
            self.page, self.plan = "games", None
            self.message = "The files are back in their old places." if not left else tr("Undone, except for {n} files: {first}", n=len(left), first=left[0])
        self.message = ""
        self.start("Undoing the last sorting", work, ready)

    def page_work(self):
        k = self.done / self.total if self.total else (self.frame % 80) / 79
        track = min(79, int(k * 79.99))
        title = tr(self.title)
        self.write((COLS - len(title)) // 2, 3, title, ORANGE)
        self.floppy(W // 2 - 48, 5 * CH + (self.frame // 2) % 2, 1, f"{track:02d}")
        s = tr("Track {n}/79", n=f"{track:02d}")
        self.write((COLS - len(s)) // 2, 14, s)
        for i in range(80):
            x = 24 + i * 5
            self.d.rectangle([x, 16 * CH, x + 3, 16 * CH + 10], fill=ORANGE if i <= track else BLUE, outline=WHITE)
        info = tr(self.text)
        info = info if len(info) <= 52 else info[:49] + "..."
        self.write(max(2, (COLS - len(info)) // 2), 18, info)
        if self.total:
            s = tr("{done} of {total}", done=self.done, total=self.total)
            self.write((COLS - len(s)) // 2, 19, s)
        self.button(23, 23, "Stopping" if self.cancel.is_set() else "Stop", self.cancel.set,
                    self.may_stop and not self.cancel.is_set())

    def page_error(self):
        self.d.rectangle([12, 4 * CH, W - 13, 14 * CH], outline=ORANGE if self.frame // 6 % 2 else BLUE, width=3)
        self.write(4, 5, "Software Failure", ORANGE)
        for i, s in enumerate(self.wrap(self.message, 48)[:6]):
            self.write(4, 7 + i, s)
        if self.back_to != "format":
            self.lines(16, "Nothing is lost: sorting can be undone at any time,", "or you can start this step again.")
        self.button(24, 23, "OK", lambda: self.show(self.back_to))

    @staticmethod
    def wrap(s, width=52):
        out, line = [], ""
        for w in tr(s).split():
            while len(w) > width:
                out, w = out + ([line] if line else []) + [w[:width]], w[width:]
                line = ""
            if len(line) + len(w) + 1 > width and line:
                out, line = out + [line], w
            else:
                line = f"{line} {w}".strip()
        return out + ([line] if line else [])

    # ------------------------------------------------ work in the background
    def progress(self, done=0, total=0, text=""):
        if self.cancel.is_set():
            raise core.Cancelled
        self.events.put(("progress", (done, total, text)))

    def start(self, title, work, ready):
        self.title, self.done, self.total, self.text = title, 0, 0, ""
        self.back_to, self.page, self.ready = self.page, "work", ready
        self.cancel.clear()
        self.may_stop = True

        def run():
            try:
                self.events.put(("ready", work()))
            except core.Cancelled:
                self.events.put(("failed", ""))
            except core.Problem as e:
                self.events.put(("failed", str(e)))
            except PermissionError as e:
                self.events.put(("failed", tr(
                    "No access to a file. Is it open in another program, or is the stick write-protected? {file}", file=e.filename or "")))
            except OSError as e:
                self.events.put(("failed", tr(
                    "The stick or a file could not be read or written: {error} {file}", error=e.strerror or e, file=e.filename or "")))
            except Exception as e:                      # a mistake in this program
                traceback.print_exc()
                self.events.put(("failed", tr("Unexpected error: {error}", error=f"{type(e).__name__}: {e}")))
        self.job = threading.Thread(target=run, daemon=True)
        self.job.start()
        self.hooks.sound(self.sound)

    def tick(self):
        """Called about 12 times a second."""
        self.frame += 1
        while True:
            try:
                kind, value = self.events.get_nowait()
            except queue.Empty:
                break
            if kind == "progress":
                self.done, self.total, self.text = value
            elif kind == "title":
                self.title, self.done, self.total = value, 0, 0
            else:
                self.job = None
                self.hooks.sound(False)
                if kind == "ready":
                    self.ready(value)
                elif value:
                    self.message, self.page = value, "error"
                else:
                    self.page, self.message = self.back_to, "Stopped. What was sorted so far can be undone."
                    if self.page in ("update", "convert"):
                        self.message = "Stopped. Press Update to finish it."
                    if self.page in ("plan", "options"):
                        self.page = "games"

    # ------------------------------------------------ input
    def toggle_sound(self):
        self.sound = not self.sound
        self.hooks.sound(self.sound and self.job is not None)

    def click(self, x, y):
        for i, ((x0, y0, x1, y1), label, action, on) in enumerate(self.buttons):
            if on and x0 <= x <= x1 and y0 <= y <= y1:
                if label:
                    self.focus = i
                action()
                return True
        return False

    def press(self, label):
        """Presses a button by its text (keyboard and tests)."""
        self.render()
        for _, name, action, on in self.buttons:
            if on and name.strip() == label:
                action()
                return True
        return False

    def key(self, name):
        live = [i for i, b in enumerate(self.buttons) if b[1] and b[3]]
        if self.page == "format" and (len(name) == 1 or name == "BackSpace"):
            self.typed = self.typed[:-1] if name == "BackSpace" else (self.typed + name.upper())[:6]
            return
        if name in ("Return", "space") and self.focus in live:
            self.buttons[self.focus][2]()
        elif name in ("Tab", "Right", "Left") and live:
            k = live.index(self.focus) if self.focus in live else -1
            self.focus = live[(k + (-1 if name == "Left" else 1)) % len(live)]
        elif name == "Escape":
            self.press("Back") or self.press("OK")
        elif name in ("Up", "Down"):
            if self.page == "stick" and self.drives:
                self.pick((max(self.drive, -1) + (1 if name == "Down" else -1)) % min(7, len(self.drives)))
            else:
                self.wheel(1 if name == "Down" else -1)
        elif name in ("Prior", "Next"):
            self.wheel(13 if name == "Next" else -13)

    def wheel(self, n):
        self.scroll += n


def drive_noise(path):
    """A loop with quiet head steps and motor hum, made here and not recorded from anywhere."""
    rnd, rate = random.Random(7), 11025
    n = rate * 2
    a = [0.0] * n
    for i in range(n):
        a[i] = 0.03 * math.sin(2 * math.pi * 50 * i / rate) + 0.012 * rnd.uniform(-1, 1)
    at = 0
    while at < n - 900:
        for i in range(800):
            a[at + i] += 0.4 * math.exp(-i / 70) * math.sin(2 * math.pi * 190 * i / rate) * rnd.uniform(0.6, 1)
        at += rnd.choice((2200, 2200, 2200, 1100, 4400))
    pcm = bytes(max(0, min(255, int(128 + 90 * v))) for v in a)
    path.write_bytes(b"RIFF" + struct.pack("<I", 36 + n) + b"WAVEfmt " + struct.pack("<IHHIIHH", 16, 1, 1, rate, rate, 1, 8)
                     + b"data" + struct.pack("<I", n) + pcm)


def run():
    import tempfile
    import tkinter as tk
    import webbrowser
    from tkinter import filedialog
    from PIL import ImageTk
    try:
        import ctypes
        import winsound
        texts.set_language("pl" if ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0x3FF == 0x15 else "en")
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except (ImportError, AttributeError, OSError):
        winsound = None
    win = tk.Tk()
    win.title("Insert Disk")
    scale = max(1, min((win.winfo_screenwidth() - 40) // W, (win.winfo_screenheight() - 120) // H, 4))
    scale = max(1, scale - 1) if scale > 2 else scale
    win.resizable(False, False)
    icon = HOME / "app" / "icon.png"
    if icon.is_file():
        win.iconphoto(True, tk.PhotoImage(file=str(icon)))
    tmp = tempfile.TemporaryDirectory(prefix="insert-disk-", ignore_cleanup_errors=True)
    wav = Path(tmp.name) / "drive.wav"

    class Hooks:
        drives = staticmethod(disks.list_drives)
        format = staticmethod(disks.format_stick)
        open_url = staticmethod(webbrowser.open)
        windows_format = staticmethod(lambda d: disks.windows_dialog(d, win.winfo_id()))

        @staticmethod
        def folder(title):
            return filedialog.askdirectory(parent=win, title=title, mustexist=True)

        @staticmethod
        def zip_file():
            return filedialog.askopenfilename(parent=win, title=tr("THEA1200 WHDLoad package"),
                                              filetypes=[(tr("ZIP file"), "*.zip")])

        @staticmethod
        def sound(on):
            if winsound:
                try:
                    if on and not wav.exists():
                        drive_noise(wav)
                    flags = winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_LOOP | winsound.SND_NODEFAULT
                    winsound.PlaySound(str(wav) if on else None, flags if on else winsound.SND_PURGE)
                except (RuntimeError, OSError):
                    pass

        @staticmethod
        def close():
            if ui.job:                              # let the current file be finished first
                ui.cancel.set()
                win.after(200, Hooks.close)
                return
            Hooks.sound(False)
            win.destroy()

    ui = Ui(Hooks)
    view = tk.Label(win, borderwidth=0, highlightthickness=0)
    view.pack()

    def draw():
        view.image = ImageTk.PhotoImage(ui.render().resize((W * scale, H * scale), Image.NEAREST))
        view.configure(image=view.image)

    def loop():
        ui.tick()
        draw()
        win.after(80, loop)

    view.bind("<Button-1>", lambda e: (ui.click(e.x // scale, e.y // scale), draw()))
    win.bind("<Key>", lambda e: (ui.key(e.keysym), "break")[1])
    win.bind("<MouseWheel>", lambda e: ui.wheel(-3 if e.delta > 0 else 3))
    win.protocol("WM_DELETE_WINDOW", Hooks.close)
    if "--check" in sys.argv:                       # used after building: open, draw, close
        win.after(1500, Hooks.close)
    draw()
    win.after(80, loop)
    win.mainloop()
    tmp.cleanup()


def self_test(folder, language="en"):
    """Runs all the steps without a window (used after building): folder/games -> folder/stick, result in folder/result.txt."""
    folder = Path(folder).resolve()
    stick, log = folder / "stick", []
    texts.set_language(language)
    try:
        core.install_menu_files(STICK_FILES, stick)
        plan = core.make_plan(stick, folder / "games")
        core.apply_plan(plan)
        log.append(f"games {len(plan.games)}, disks {plan.disks}, duplicates {plan.duplicates}, problems {len(plan.problems)}")
        log.append("pictures {}, {} of {} games".format(*core.get_pictures(stick)))
        log.append(f"menu {core.build_menu(stick)[0]}")
        drive_noise(folder / "drive.wav")
        log.append(f"drives {len(disks.list_drives())}")
        log.append("ok")
    except BaseException:
        log.append(traceback.format_exc())
    (folder / "result.txt").write_text("\n".join(log), "utf-8")


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "--self-test":
        self_test(*sys.argv[2:4])
    else:
        run()
