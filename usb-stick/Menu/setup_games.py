"""Prepares the USB stick: sorts the games, gets their pictures and builds the menu.

Usage:  python setup_games.py [main folder, e.g. E:\\] [options]
  --from FOLDER   also take games from this folder (they are copied, the folder is not changed)
  --replace       a different image of a game that is on the stick takes its place (the old one goes to "Set aside")
  --pictures      download pictures of the games from the internet (needs Pillow for the menu)
  --yes           do not ask before the files are moved
  --lang en|pl    language of the menu, kept for later runs
  --undo          put the files back where they were before the last sorting

Games already sorted (ADF\\<letter>\\game.adf or ADF\\<letter>\\<game>\\disks) are never moved, because
favourites, saved states and pictures are tied to their path. Nothing is deleted: duplicates and damaged
files go to the folder "Set aside".
"""
import argparse
import hashlib
import io
import json
import os
import re
import shutil
import sys
import unicodedata
import urllib.parse
import urllib.request
import zipfile
import zlib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path, PurePosixPath

import hintdisk
import menu
import pictures
import texts
from texts import tr

VERSION = "1.1"                                 # of the whole project; kept on the stick in Menu/version.txt
SIZE = 901120                                   # a normal Amiga disk image
IMAGES = {".adf", ".adz", ".dms", ".ipf"}
OWN = {n.lower() for n in menu.SKIP} | {"menu-a500.prg", "menu-a1200.prg", "previews.dat", "previews.tmp", "readme.txt"}
ASIDE = "Set aside"
JOURNAL = "undo.jsonl"                          # in the Menu folder
# What the console wants to see on a stick before it opens Media Access. Then it copies its own Kickstart files
# to THEA1200/Kickstarts by itself. These are stand-ins made for this project; WHDLoad (.lha) games need the real
# package from Retro Games, which can simply be unpacked over them.
CONSOLE_FILES = {"version.txt": b"Version 1.0.0", "whdboot/WHDLoad": b"placeholder\n", "whdboot/AmiQuit": b"placeholder\n",
                 "whdboot/keymaps/usa1": b"placeholder\n",
                 "whdboot/boot-data.zip": bytes.fromhex(        # a ZIP file with nothing in it
                     "504b030414000000000005979b5d00000000000000000000000009000000656d7074792e747874504b010214001400000000"
                     "0005979b5d000000000000000000000000090000000000000000000000800100000000656d7074792e747874504b05060000"
                     "00000100010037000000270000000000"),
                 "whdboot/game-data/whdload_db.xml": (
                     b'<?xml version="1.0" encoding="UTF-8"?>\n'
                     b'<whdbooter timestamp="2026-01-01 at 00:00:00">\n</whdbooter>\n')}
PACKAGE_DIRS = ("THEA1200", "Games", "Programs", "Demos")
KICKSTARTS = {"Amiga 500": "kick34005.A500", "Amiga 1200": "kick40068.A1200"}
CONSOLE_FOLDERS = ("Kickstarts", "whdboot/save-data/Autoboots", "whdboot/save-data/Debugs", "whdboot/save-data/Kickstarts",
                   "whdboot/save-data/Savegames")
ENTRIES = {"en": ("Amiga 500 - game menu Amiga+F8", "Amiga 1200 - game menu Amiga+F8"),
           "pl": ("Amiga 500 - menu gier Amiga+F8", "Amiga 1200 - menu gier Amiga+F8")}      # names on the console
PICTURE_REPO = "libretro-thumbnails/Commodore_-_Amiga"
PICTURE_LIST = f"https://api.github.com/repos/{PICTURE_REPO}/git/trees/master?recursive=1"
PICTURE_FILE = f"https://raw.githubusercontent.com/{PICTURE_REPO}/master/Named_Snaps/"
RESERVED = {"con", "prn", "aux", "nul", *(f"{d}{n}" for d in ("com", "lpt") for n in range(1, 10))}


class Problem(Exception):
    """An error to be shown to the user as it is."""


class Cancelled(Exception):
    pass


def nothing(done=0, total=0, text=""):
    """Default progress function; it may raise Cancelled."""


# ---------------------------------------------------------------- state of the stick
def version_key(version):
    return tuple(int(x) for x in version.split("."))


def stick_version(root):
    """Version of the menu on the stick, None if there is none. Version 1.0 did not leave its number."""
    p = root / "Menu" / "version.txt"
    if p.is_file():
        s = p.read_text("ascii", "ignore").strip()
        return s if re.fullmatch(r"\d{1,4}(\.\d{1,4}){1,3}", s) else "1.0"
    built = any((root / "ADF" / f"menu-{m}.adf").is_file() for m in ("a500", "a1200"))
    return "1.0" if built and (root / "Menu" / "menu.py").is_file() else None


def has_kickstart(root, entry):
    p = root / "THEA1200" / "Kickstarts" / KICKSTARTS[entry]
    return p.is_file() and p.stat().st_size > 0


def install_package(archive, root, progress=nothing):
    """Unpacks the official THEA1200 WHDLoad package. Existing files are kept, except our stand-ins."""
    try:
        z = zipfile.ZipFile(archive)
    except (zipfile.BadZipFile, OSError) as e:
        raise Problem(tr("This is not a valid ZIP file.")) from e
    with z:
        infos = [i for i in z.infolist() if not i.is_dir()]
        paths = [PurePosixPath(i.filename.replace("\\", "/")) for i in infos]
        top = next((p.parts[:p.parts.index("THEA1200")] for p in paths
                    if "THEA1200" in p.parts and "whdboot" in p.parts), None)
        if top is None:
            raise Problem(tr("This ZIP is not the THEA1200 WHDLoad package."))
        todo = []
        for i, p in zip(infos, paths):
            rel = p.parts[len(top):]
            if p.parts[:len(top)] != top or not rel or rel[0] not in PACKAGE_DIRS:
                continue
            if any(x in ("..", ".") or ":" in x for x in p.parts) or p.is_absolute():
                raise Problem(tr("The ZIP contains unsafe file names."))
            todo.append((i, root.joinpath(*rel)))
        if sum(i.file_size for i, _ in todo) > 200 << 20:
            raise Problem(tr("This ZIP is too big to be the THEA1200 WHDLoad package."))
        for n, (i, target) in enumerate(todo):
            progress(n, len(todo), target.name)
            rel = target.relative_to(root).as_posix()[9:]
            if not target.exists() or not target.stat().st_size or target.read_bytes() == CONSOLE_FILES.get(rel):
                write(target, z.read(i))
    return len(todo)


def apply_language(root):
    """Names of the entries and the hint disks in the chosen language; the choice is kept on the stick."""
    for other, names in ENTRIES.items():
        for old, new in zip(names, ENTRIES[texts.language]):
            for ext in (".cfg", ".adf"):
                if other != texts.language and (root / (old + ext)).is_file():
                    os.replace(root / (old + ext), root / (new + ext))
    for (name, data), entry in zip(hintdisk.disks().items(), ENTRIES[texts.language]):
        for p in (root / "ADF" / name, root / (entry + ".adf")):
            if not p.is_file() or p.read_bytes() != data:
                write(p, data)
    write(root / "Menu" / "language.txt", texts.language.encode("ascii") + b"\n")


def prepare_console_folder(root):
    """Makes the THEA1200 folder. Files that exist, for example from the official package, are kept."""
    for name in CONSOLE_FOLDERS:
        (root / "THEA1200" / name).mkdir(parents=True, exist_ok=True)
    for name, data in CONSOLE_FILES.items():
        p = root / "THEA1200" / name
        if not p.exists():
            write(p, data)


def install_menu_files(source, root, progress=nothing):
    """Copies the files of this project. Games, lists, favourites and saves are left alone."""
    apply_language(root)
    names = dict(zip(ENTRIES["en"], ENTRIES[texts.language]))
    files = [p for p in sorted(source.rglob("*")) if p.is_file() and "__pycache__" not in p.parts
             and p.suffix.lower() != ".adf" and p.name != "language.txt"]           # hint disks: see apply_language
    for n, p in enumerate(files):
        rel = p.relative_to(source)
        progress(n, len(files), rel.name)
        target, data = root / rel.with_name(names.get(rel.stem, rel.stem) + rel.suffix), p.read_bytes()
        if target.is_file():
            if target.read_bytes() == data or rel.suffix == ".cfg" and same_but_speed(target, data):
                continue
            if rel.name == "genres.txt" or rel.suffix == ".cfg":      # maybe changed by the user
                old = target.with_name(rel.name + ".old")
                if not old.exists():
                    os.replace(target, old)
        write(target, data)
    prepare_console_folder(root)


def same_but_speed(cfg, data):
    plain = lambda b: re.sub(rb"floppy_speed=\d+", b"", b.replace(b"\r\n", b"\n"))
    return plain(cfg.read_bytes()) == plain(data)


def drive_speed(root):
    """The speed chosen earlier for this stick (200 if none)."""
    for p in (root / (e[0] + ".cfg") for e in ENTRIES.values()):
        if p.is_file():
            return 100 if re.search(rb"(?m)^floppy_speed=100\s*$", p.read_bytes()) else 200
    return 200


def set_drive_speed(root, percent):
    """100 = as on a real Amiga, 200 = twice as fast."""
    for e in ENTRIES[texts.language]:
        p = root / (e + ".cfg")
        s = p.read_text("ascii")
        new = re.sub(r"(?m)^floppy_speed=\d+", f"floppy_speed={percent}", s)
        new = re.sub(r"(?m)^(input\.1\.keyboard\.0\.button\.65\.F8=.*?\"floppy_speed=)\d+", rf"\g<1>{percent}", new)
        if new != s:
            write(p, new.encode("ascii"))


def write(path, data):
    """Writes a whole file or nothing."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".part")
    try:
        with open(tmp, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise


# ---------------------------------------------------------------- the older Polish edition
OLD_BACKUP = f"{ASIDE}/Old Polish menu"
OLD_ENTRIES = [e + x for e in ENTRIES["pl"] for x in (".cfg", ".adf")]
OLD_REPLACED = [*OLD_ENTRIES, "Menu/menu.py", *(f"ADF/menu-{m}.{x}" for m in ("a500", "a1200") for x in ("adf", "prg"))]
OLD_ADF = ["ADF/000-pusta.adf", "ADF/000-zacheta.adf", "ADF/000-zacheta-a500.adf", "ADF/000-zacheta-a1200.adf", "ADF/podglad.dat"]
OLD_MENU = ["Menu/obrazy.py", "Menu/porzadkuj.py", "Menu/zacheta.py", "Menu/Odswiez menu.bat", "Menu/gatunki.txt", "Menu/zdjecia.txt",
            "Menu/gry.txt"]                     # gry.txt is the last one: while it is there, the work is not finished
OLD_NAMES = {"Menu/gry.txt": "Menu/games.txt", "Menu/zdjecia.txt": "Menu/pictures.txt", "ADF/podglad.dat": "ADF/previews.dat"}


def old_edition(root):
    """Is this the older Polish edition, with the folders Ulubione and Zapisy? They stay after the change, as a copy."""
    return (root / "Menu/gry.txt").is_file() or (
        (root / "Ulubione").is_dir() and (root / "Zapisy").is_dir() and not (root / "Menu/version.txt").is_file())


def convert_old(source, root, progress=nothing):
    """Changes the older Polish edition into this one. Can be started again after an interruption.

    Favourites and saved states are recognised by sums of the paths of the games, which do not change, so they only
    need other file names. Returns (games, saved states, favourites)."""
    backup, old_favs = root / OLD_BACKUP, root / "Ulubione/ulubione.dat"
    todo = [(root / a, root / b) for a, b in OLD_NAMES.items()]
    saves = 0
    for p in sorted((root / "Zapisy").glob("*.uss")):
        name = p.name
        if name.lower().startswith("robocza-"):         # an unfinished copy
            continue
        for a, b in (("biezacy-", "current-"), ("inny-", "other-")):
            if name.lower().startswith(a):
                name = b + name[len(a):]
        saves += re.match(r"A\d+-[0-9A-F]{8}\.uss$", name, re.I) is not None
        todo.append((p, root / "Saves" / name))
    need = sum(a.stat().st_size for a, b in todo if a.is_file() and not b.exists()) + (60 << 20)
    if shutil.disk_usage(root).free < need:
        raise Problem(tr("Not enough free space: {n} MB needed.", n=need >> 20))
    for n, name in enumerate(OLD_REPLACED):
        progress(n, len(OLD_REPLACED), Path(name).name)
        if (root / name).is_file() and not (backup / name).exists():
            write(backup / name, (root / name).read_bytes())
    for n, (a, b) in enumerate(todo):
        progress(n, len(todo), a.name)
        if a.is_file() and not b.exists():              # what exists is complete and maybe newer
            write(b, a.read_bytes())
    favs, target = old_favs.read_bytes() if old_favs.is_file() else b"", root / "Favourites/favourites.dat"
    if len(favs) == len(menu.EMPTY_FAVS) and favs[:4] == b"ULU1" and not target.exists():
        write(target, menu.EMPTY_FAVS[:4] + favs[4:])
    speed = drive_speed(backup)
    for name in OLD_ENTRIES:                            # the copies are safe; without this they would be kept as .old, too
        p = root / name
        if p.is_file() and (backup / name).is_file() and p.read_bytes() == (backup / name).read_bytes():
            p.unlink()
    install_menu_files(source, root, progress)
    set_drive_speed(root, speed)
    put_aside(root, OLD_ADF, backup)
    progress(0, 0, tr("Building the menu"))
    count, _ = build_menu(root)
    put_aside(root, OLD_MENU, backup)
    return count, saves, int.from_bytes(favs[4:6], "big") if favs[:4] == b"ULU1" else 0


def put_aside(root, names, backup):
    for name in names:
        if (root / name).is_file():
            (backup / name).parent.mkdir(parents=True, exist_ok=True)
            os.replace(root / name, backup / name)


# ---------------------------------------------------------------- names of games and disks
def clean(name):
    """Plain ASCII name that is allowed on the stick and in the menu."""
    s = re.sub(r'[<>:"/\\|?*\x00-\x1f\x7f]', " ", menu.to_ascii(name))
    s = re.sub(r"\s+", " ", s).strip(" .")[:90].strip(" .")
    if s.split(".")[0].strip().lower() in RESERVED:
        s = "_" + s
    return s


def number(text):
    return int(text) if text.isdigit() else ord(text.upper()) - 64


def split_disk(stem):
    """(game name, disk number, sure). Not sure = the number may also belong to the title."""
    s = stem.replace("_", " ").strip() if " " not in stem else stem.strip()
    m = re.search(r"(?<=\))\s+([A-K])(?: [\w ]+?)?(?: \(Dis[ck] \d+\))?$", s)    # "Game (Publisher) C level (Disk 2)"
    if m:
        return s[:m.start()].strip(), number(m[1]), True
    m = re.search(r"\s*[(\[]\s*Dis[ck]\s*(\d{1,2}|[A-K])(?:\s*(?:of|/|-)\s*\w+)?\s*[)\]]", s, re.I)
    if not m:
        m = re.search(r"(?:[\s\-,.]+(?i:dis[ck])|(?<=[a-z0-9)\]])Dis[ck])\s*[-#.]?\s*(\d{1,2}|[A-Ka-k])(?:\s*of\s*\d+)?"
                      r"(?=$|[\s(\[\-])", s)
    if m and 0 < number(m[1]) < 27:
        name = re.sub(r"\s+", " ", s[:m.start()] + " " + s[m.end():]).strip(" -,.")
        return (name or s), number(m[1]), True
    m = re.search(r"(?<=\))\s*([A-K])(?=$| [\w ]+$)", s)       # "Game (Publisher) A" or "... A intro"
    if m:
        return s[:m.start()].strip(), number(m[1]), True
    m = re.search(r"\s+([A-K])$", s)
    if m and m.start():
        return s[:m.start()].strip(), number(m[1]), False
    m = re.search(r"[\s\-]*(\d)$", s)
    if m and m.start() and not s[m.start() - 1].isdigit():
        return s[:m.start()].strip(" -"), number(m[1]), False
    return s, 0, True


def letter(name):
    return name[0].upper() if name[:1].isalpha() else "0-9"


def is_sorted(rel):
    """Is this path (inside ADF) already in the final layout? The menu needs plain ASCII names."""
    return len(rel) in (2, 3) and re.fullmatch(r"[A-Za-z]|0-9", rel[0]) is not None and "/".join(rel).isascii()


# ---------------------------------------------------------------- plan
class Item:
    """One disk image: a file, or a member of a ZIP file."""

    def __init__(self, path, member=None, stem=None, inside=False):
        self.path, self.member, self.inside = path, member, inside
        self.stem = stem or path.stem
        self.ext = Path(member).suffix.lower() if member else path.suffix.lower()

    def data(self):
        if self.member is None:
            return self.path.read_bytes()
        with zipfile.ZipFile(self.path) as z:
            return z.read(self.member)


class Plan:
    def __init__(self, root):
        self.root = root
        self.games = []             # (name, [(Item, target relative to ADF)])
        self.aside = []             # (path, kind, reason): files inside ADF to be moved to "Set aside"
        self.problems = []          # texts for the user
        self.unsure = []
        self.duplicates = 0
        self.sorted = 0             # disks that are already in place
        self.archives = []          # ZIP files inside ADF, moved aside once they are unpacked
        self.size = 0               # bytes to be written
        self.updates = {}           # target -> file on the stick with the same name and other contents
        self.replace = False        # True: the new files take the place of those in updates

    @property
    def disks(self):
        return sum(len(files) for _, files in self.games)

    @property
    def empty(self):
        return not (self.games or self.aside or self.archives)


def quick_sum(data):
    """Sum of a few places of an image, to find likely duplicates without reading everything."""
    n = len(data)
    return n, zlib.crc32(data[:2048]), zlib.crc32(data[n // 2:n // 2 + 1024]), zlib.crc32(data[n // 4:n // 4 + 1024])


def quick_sum_file(path):
    n = path.stat().st_size
    out = [n]
    with open(path, "rb") as f:
        for pos, size in ((0, 2048), (n // 2, 1024), (n // 4, 1024)):
            f.seek(pos)
            out.append(zlib.crc32(f.read(size)))
    return tuple(out)


def natural(p):
    return [int(x) if x.isdigit() else x.lower() for x in re.split(r"(\d+)", str(p))]


def make_plan(root, source=None, progress=nothing):
    """Looks at the files and decides what goes where. Nothing is changed yet."""
    plan, adf = Plan(root), root / "ADF"
    adf.mkdir(exist_ok=True)
    library, items, inputs = {}, [], []
    for p in sorted(adf.rglob("*"), key=natural):
        if not p.is_file() or p.name.lower() in OWN or p.name.endswith(".part"):
            continue
        rel = p.relative_to(adf).parts
        if p.suffix.lower() in IMAGES and is_sorted(rel):
            library.setdefault(quick_sum_file(p), []).append(p)
            plan.sorted += 1
            if plan.sorted % 50 == 0:
                progress(0, 0, tr("Looking at the games on the stick"))
        elif p.suffix.lower() in IMAGES or p.suffix.lower() == ".zip":
            inputs.append((p, True))
    if source:
        source = Path(source).resolve()
        if source == adf.resolve() or adf.resolve() in source.parents or source in adf.resolve().parents:
            raise Problem(tr("Choose a folder outside of the stick's ADF folder."))
        inputs += [(p, False) for p in sorted(source.rglob("*"), key=natural)
                   if p.is_file() and (p.suffix.lower() in IMAGES or p.suffix.lower() == ".zip")]

    def reject(path, inside, kind, text):
        plan.problems.append(text)
        if inside:
            plan.aside.append((path, kind, text))

    seen, zips = {}, {}
    for n, (p, inside) in enumerate(inputs):
        progress(n, len(inputs), p.name)
        pack = []
        if p.suffix.lower() == ".zip":
            try:
                with zipfile.ZipFile(p) as z:
                    members = sorted((i for i in z.infolist() if not i.is_dir() and Path(i.filename).suffix.lower() in IMAGES
                                      and not i.filename.startswith("__MACOSX")), key=lambda i: natural(i.filename))
                    if not members:
                        reject(p, inside, "Not games", tr("{file}: no disk images inside", file=p.name))
                        continue
                    for i in members:
                        if i.file_size > 4 << 20:
                            raise zipfile.BadZipFile("a disk image inside is too big")
                        name = re.split(r"[\\/]", i.filename)[-1]
                        pack.append((Item(p, i.filename, Path(name).stem, inside), z.read(i)))
            except (zipfile.BadZipFile, zlib.error, OSError, RuntimeError, NotImplementedError, ValueError) as e:
                reject(p, inside, "Damaged", tr("{file}: cannot be unpacked ({error})", file=p.name, error=e))
                continue
            zips[p] = inside
        else:
            try:
                pack.append((Item(p, inside=inside), p.read_bytes()))
            except OSError as e:
                plan.problems.append(tr("{file}: cannot be read ({error})", file=p.name, error=e.strerror or e))
                continue
        for item, data in pack:
            name = item.path.name if item.member is None else f"{item.path.name} > {Path(item.member).name}"
            loose = inside and item.member is None
            if item.ext == ".adf" and len(data) < SIZE:
                reject(p, loose, "Damaged", tr("{file}: incomplete disk image", file=name))
                continue
            if not any(data):
                reject(p, loose, "Damaged", tr("{file}: blank disk", file=name))
                continue
            digest = hashlib.sha1(data).digest()
            same = digest in seen or any(q.read_bytes() == data for q in library.get(quick_sum(data), ()))
            if same:
                plan.duplicates += 1
                if loose:
                    plan.aside.append((p, "Duplicates", tr("{file}: duplicate", file=name)))
                continue
            seen[digest] = item
            items.append(item)
    plan.archives = [p for p, inside in zips.items() if inside]
    group(plan, items)
    return plan


def group(plan, items):
    """Puts the disks of each game together."""
    packs, games = {}, {}
    for it in items:
        packs.setdefault(it.path if it.member else it.path.parent, []).append(it)
    for place, lst in packs.items():
        parts = [(it, *split_disk(it.stem)) for it in lst]
        by_name = {}
        for it, name, num, sure in parts:
            by_name.setdefault(name.lower(), []).append((it, name, num, sure))
        one_zip = lst[0].member is not None and len(lst) > 1
        if one_zip and len(by_name) > 1 and all(num == 0 for _, _, num, _ in parts):
            name = clean(split_disk(place.stem)[0])         # a ZIP with several disks is one game
            plan.unsure.append(tr("{file}: {n} disks kept together as one game", file=place.name, n=len(lst)))
            for n, (it, *_) in enumerate(parts):
                games.setdefault(name.lower(), (name, []))[1].append((it, n + 1))
            continue
        for g in by_name.values():
            nums = sorted({num for _, _, num, _ in g})
            letters = all(re.search(r"[A-Za-z]$", it.stem) for it, *_ in g)
            together = all(sure for *_, sure in g) or (nums[0] == 1 and nums == list(range(1, len(nums) + 1)) and len(nums) > 1
                                                       and (letters or one_zip))
            if not together and len(g) > 1:
                plan.unsure.append(tr("Kept as separate games: {names}", names=", ".join(it.stem for it, *_ in g)))
            for it, name, num, sure in g:
                if sure or together:
                    name = clean(name)
                else:
                    name, num = clean(it.stem.replace("_", " ") if " " not in it.stem else it.stem), 0
                if not name:
                    plan.problems.append(tr("{file}: the name has no usable characters", file=it.path.name))
                    continue
                games.setdefault(name.lower(), (name, []))[1].append((it, num))
    adf = plan.root / "ADF"
    paths = [p.relative_to(adf) for p in adf.rglob("*")]
    taken = {p.as_posix().lower() for p in paths}
    present = {p.as_posix().lower(): p.as_posix() for p in paths if p.suffix.lower() in IMAGES and is_sorted(p.parts)
               and (adf / p).is_file()}
    extra = {}
    for key, (name, disks) in list(games.items()):      # "Game (Publisher) save" belongs to "Game (Publisher)"
        m = re.fullmatch(r"(.+\)) ([\w][\w .-]*)", name)
        if m and m[1].lower() in games and all(n == 0 for _, n in disks):
            for it, _ in disks:
                extra[id(it)] = m[2]
                games[m[1].lower()][1].append((it, 0))
            del games[key]
    for name, disks in games.values():                  # "Game", "Game B", "Game C": the first one is disk A
        plain = [i for i, (it, n) in enumerate(disks) if n == 0 and id(it) not in extra]
        if len(plain) == 1 and min((n for _, n in disks if n), default=0) == 2:
            disks[plain[0]] = (disks[plain[0]][0], 1)
    for name, disks in sorted(games.values(), key=lambda g: g[0].lower()):
        disks.sort(key=lambda d: d[1])
        nums = {n for _, n in disks if n}
        base = f"{letter(name)}/{name}"
        folder = (base.lower() in taken and (adf / base).is_dir()) or len(disks) > 1
        files = []
        if len(nums) > 1 and set(range(1, max(nums) + 1)) - nums and not (adf / base).is_dir():
            lack = ", ".join(chr(64 + n) for n in range(1, max(nums) + 1) if n not in nums)
            plan.unsure.append(tr("{game}: missing disk {disks}", game=name, disks=lack))
        elif nums and len(disks) == 1 and min(nums) > 1 and not folder:
            plan.unsure.append(tr("{game}: only disk {disk} found", game=name, disk=chr(64 + min(nums))))
        for it, num in disks:
            label = extra.get(id(it)) or (chr(64 + num) if num else "")
            stem = f"{base}/{name} {label}".rstrip() if folder else base
            if not folder and num > 1:
                stem += f" (Disk {num})"
            target, n = stem + it.ext, 2
            old = present.pop(target.lower(), None)     # only one new file can take its place
            while target.lower() in taken:
                target, n = f"{stem} [{n}]{it.ext}", n + 1
            taken.add(target.lower())
            if old:
                plan.updates[target] = old
            files.append((it, target))
            if it.member or not it.inside:
                plan.size += SIZE
        plan.games.append((name, files))


# ---------------------------------------------------------------- carrying it out
def journal_path(root):
    return root / "Menu" / JOURNAL


def apply_plan(plan, progress=nothing):
    """Moves and copies the files. Every step is first written to the journal, so that it can be undone."""
    root, adf = plan.root, plan.root / "ADF"
    if plan.empty:
        return
    if shutil.disk_usage(root).free < plan.size + (20 << 20):
        raise Problem(tr("Not enough free space: {n} MB needed.", n=(plan.size >> 20) + 20))
    path = journal_path(root)
    path.parent.mkdir(exist_ok=True)
    if path.exists():
        os.replace(path, path.with_name("undo-previous.jsonl"))
    total, done = plan.disks + len(plan.aside) + len(plan.archives), 0
    with open(path, "a", encoding="utf-8", newline="\n") as log:
        def note(**step):
            log.write(json.dumps(step) + "\n")
            log.flush()
            os.fsync(log.fileno())

        def move(src, dst):
            n, stem = 2, dst.stem
            while dst.exists():
                dst, n = dst.with_name(f"{stem} [{n}]{dst.suffix}"), n + 1
            dst.parent.mkdir(parents=True, exist_ok=True)
            note(move=src.relative_to(root).as_posix(), to=dst.relative_to(root).as_posix())
            os.rename(src, dst)

        opened, pending = set(), {p: 0 for p in plan.archives}
        for name, files in plan.games:
            for it, target in files:
                progress(done, total, name)
                done += 1
                dst = adf / target
                if plan.replace and target in plan.updates:     # the same path: favourites and saved states stay
                    dst = adf / plan.updates[target]
                    if dst.exists():
                        move(dst, root / ASIDE / "Replaced" / dst.name)
                if it.inside and it.member is None:
                    move(it.path, dst)
                    opened.add(it.path.parent)
                else:
                    data = it.data()
                    note(new=dst.relative_to(root).as_posix(), sha1=hashlib.sha1(data).hexdigest())
                    write(dst, data)
        for p, kind, _ in plan.aside:
            progress(done, total, p.name)
            done += 1
            if p.exists():
                move(p, root / ASIDE / kind / p.name)
                opened.add(p.parent)
        for p in pending:                       # everything from these is on the stick now
            progress(done, total, p.name)
            done += 1
            if p.exists():
                move(p, root / ASIDE / "Unpacked" / p.name)
                opened.add(p.parent)
        for folder in sorted(opened, key=lambda f: -len(f.parts)):     # folders that became empty
            while folder != adf and adf in folder.parents and (not folder.exists() or not any(folder.iterdir())):
                if not folder.exists():             # removed already, together with a folder inside it
                    folder = folder.parent
                    continue
                note(rmdir=folder.relative_to(root).as_posix())
                folder.rmdir()
                folder = folder.parent


def can_undo(root):
    p = journal_path(root)
    return p.is_file() and p.stat().st_size > 0


def undo(root, progress=nothing):
    """Reverses the last sorting. Files changed in the meantime are left alone. Returns messages."""
    path = journal_path(root)
    if not can_undo(root):
        raise Problem(tr("There is nothing to undo."))
    steps = []
    for line in path.read_text("utf-8").splitlines():
        try:
            steps.append(json.loads(line))
        except ValueError:                      # the last line, cut off by a removed stick
            break
    left, folders = [], set()
    for n, s in enumerate(reversed(steps)):
        progress(n, len(steps), tr("Undo"))
        for key in ("move", "to", "new", "rmdir"):
            if key in s and not inside(root, s[key]):
                raise Problem(tr("The undo file is damaged."))
        if "rmdir" in s:
            (root / s["rmdir"]).mkdir(parents=True, exist_ok=True)
        elif "move" in s:
            src, dst = root / s["to"], root / s["move"]
            if not src.exists():
                if not dst.exists():
                    left.append(tr("{file}: not found", file=s["to"]))
                continue
            if dst.exists():
                left.append(tr("{file}: its old place is taken", file=s["to"]))
                continue
            dst.parent.mkdir(parents=True, exist_ok=True)
            os.rename(src, dst)
            folders.add(src.parent)
        else:
            p = root / s["new"]
            if p.is_file():
                if hashlib.sha1(p.read_bytes()).hexdigest() == s["sha1"]:
                    p.unlink()                  # a copy made by us; its source still exists
                    folders.add(p.parent)
                else:
                    left.append(tr("{file}: changed since, not removed", file=s["new"]))
    for f in sorted(folders, key=lambda f: -len(f.parts)):
        while f != root and f != root / "ADF" and root in f.parents and f.is_dir() and not any(f.iterdir()):
            f.rmdir()
            f = f.parent
    os.replace(path, path.with_name("undone.jsonl"))
    return left


def inside(root, rel):
    p = PurePosixPath(rel)
    return not p.is_absolute() and ".." not in p.parts and ":" not in rel and "\\" not in rel


# ---------------------------------------------------------------- pictures
def fetch(url, limit):
    req = urllib.request.Request(url, headers={"User-Agent": "insert-disk"})
    with urllib.request.urlopen(req, timeout=30) as r:
        data = r.read(limit + 1)
    if len(data) > limit:
        raise OSError("file too big")
    return data


class Matcher:
    """Finds the picture for a title among the names of the collection."""

    def __init__(self, names):
        key = self.key
        names = sorted(names, key=lambda n: (len(n), n), reverse=True)
        self.exact = {key(n): n for n in names}
        self.main = {}
        for n in names:
            if " - " in n:
                self.main.setdefault(key(n.split(" - ")[0]), set()).add(n)
        self.keys = sorted(self.exact)

    @staticmethod
    def key(s):
        s = re.sub(r"\bB\.?A\.?T\.?(?=\s|$)", "BAT", s)
        return pictures.key(re.sub(r"\bPart (?=[IVX\d])", "", s))

    def find(self, title):
        for t in (title, re.sub(r"\s+1$", "", title), re.sub(r"\s+1\s", " ", title)):
            k = self.key(t)
            if not k:
                continue
            if k in self.exact:
                return self.exact[k]
            if len(self.main.get(k, ())) == 1:
                return next(iter(self.main[k]))
        k = self.key(title)
        if len(k) >= 9:                         # the collection has a longer title
            hits = [self.exact[x] for x in self.keys if x.startswith(k) and not x[len(k)].isdigit()]
            if len(hits) == 1:
                return hits[0]
        return ""


def get_pictures(root, progress=nothing, fetch=fetch):
    """Downloads pictures for games that have none. Returns (downloaded, games with a picture, games)."""
    folder, index = root / "Game pictures", root / "Menu" / "pictures.txt"
    games = menu.scan(root)
    known = {}
    if index.exists():
        for line in index.read_text("utf-8-sig").splitlines():
            if "|" in line and not line.startswith("#"):
                file, _, name = line.partition("|")
                known[file.strip()] = name.strip()
    have = {p.stem.lower() for p in folder.glob("*.png")} if folder.is_dir() else set()
    todo = [f for f in games if not known.get(f) or known[f].lower() not in have]
    if not todo:
        return 0, len(games), len(games)
    progress(0, 0, tr("Getting the list of pictures"))
    try:
        tree = json.loads(fetch(PICTURE_LIST, 30 << 20))["tree"]
        names = [x["path"][12:-4] for x in tree if x.get("type") == "blob" and x["path"].startswith("Named_Snaps/")
                 and x["path"].lower().endswith(".png")]
    except (OSError, ValueError, KeyError, TypeError) as e:
        raise Problem(tr("The list of pictures could not be downloaded. Check the internet connection.")) from e
    names = [n for n in names if n and not re.search(r'[<>:"/\\|?*\x00-\x1f]', n)]
    match, wanted = Matcher(names), {}
    for f in todo:
        name = known.get(f) if known.get(f) in names else match.find(games[f]["title"])
        if name:
            wanted.setdefault(name, []).append(f)
    folder.mkdir(exist_ok=True)
    got, new, failed = set(), 0, 0

    def one(name):
        if name.lower() in have:
            return name, None
        try:
            data = fetch(PICTURE_FILE + urllib.parse.quote(name) + ".png", 5 << 20)
            return name, data if data.startswith(b"\x89PNG\r\n\x1a\n") else b""
        except OSError:
            return name, b""

    order = sorted(wanted)
    with ThreadPoolExecutor(6) as pool:
        for start in range(0, len(order), 24):
            progress(start, len(order), tr("Pictures"))
            for name, data in pool.map(one, order[start:start + 24]):
                if data == b"":
                    failed += 1
                    continue
                if data:
                    write(folder / f"{name}.png", data)
                    new += 1
                got.add(name)
            if failed > 40 and not got:
                raise Problem(tr("The pictures could not be downloaded. Check the internet connection."))
    for name in got:
        for f in wanted[name]:
            known[f] = name
    write(index, ('# game file | picture name in the folder "Game pictures" (without .png); empty = no preview\n'
                  + "".join(f"{k} | {v}\n" for k, v in sorted(known.items()) if v)).encode("utf-8-sig"))
    return new, sum(bool(known.get(f)) for f in games), len(games)


def build_menu(root):
    """Builds the menu disks and returns (number of games, text output)."""
    menu.use_folder(root / "Menu")
    out, old = io.StringIO(), sys.stdout
    sys.stdout = out
    try:
        count = menu.build(root)
    except SystemExit as e:
        raise Problem(str(e)) from e
    finally:
        sys.stdout = old
    write(root / "Menu" / "version.txt", VERSION.encode("ascii") + b"\n")      # last, so that a broken update is noticed
    return count, out.getvalue()


# ---------------------------------------------------------------- command line
YES = ("y", "yes", "t", "tak")


def summary(plan):
    out = [tr("Games to sort: {games} ({disks} disks). Already in place: {sorted} disks.", games=len(plan.games), disks=plan.disks,
              sorted=plan.sorted), tr("Duplicates: {dupes}. Problems: {bad}.", dupes=plan.duplicates, bad=len(plan.problems))]
    if plan.updates:
        out.append(tr("Other versions of disks on the stick: {n}", n=len(plan.updates)) + ": "
                   + (tr("they replace the old ones") if plan.replace else tr("both are kept")))
    for name, files in plan.games:
        out.append(f"  ADF/{files[0][1]}" + (f"  (+{len(files) - 1})" if len(files) > 1 else ""))
    for title, lines in ((tr("Please check:"), plan.unsure), (tr("Problems:"), plan.problems)):
        if lines:
            out += [title] + ["  " + x for x in lines]
    return "\n".join(out)


def main():
    ap = argparse.ArgumentParser(description="Sorts the games on the stick, gets pictures and builds the menu.")
    ap.add_argument("root", nargs="?", help="main folder of the stick, e.g. E:\\")
    ap.add_argument("--from", dest="source", help="also copy games from this folder")
    ap.add_argument("--replace", action="store_true", help="a different image of a game on the stick takes its place")
    ap.add_argument("--pictures", action="store_true", help="download pictures from the internet")
    ap.add_argument("--yes", action="store_true", help="do not ask")
    ap.add_argument("--lang", choices=list(texts.LANGUAGES), help="language of the menu")
    ap.add_argument("--undo", action="store_true", help="undo the last sorting")
    args = ap.parse_args()
    sys.argv = sys.argv[:1] + ([args.root] if args.root else [])
    root = menu.find_root().resolve()
    if not root.is_dir():
        raise Problem(tr("There is no folder {folder}", folder=root))
    texts.set_language(args.lang or texts.read_language(root / "Menu") or "en")
    print(tr("Stick:"), root)
    if old_edition(root):
        raise Problem(tr("This stick has the older Polish menu. Update it with the Windows program Insert Disk."))
    found = stick_version(root)
    if found and version_key(found) > version_key(VERSION):
        raise Problem(tr("The menu on the stick is newer ({stick}) than this program ({program}).", stick=found, program=VERSION))
    prepare_console_folder(root)
    apply_language(root)
    if args.undo:
        for line in undo(root):
            print("  ", line)
    else:
        plan = make_plan(root, args.source)
        plan.replace = args.replace
        print(summary(plan))
        if not plan.empty:
            if not args.yes and input(tr("Sort the games like this? [y/N] ")).strip().lower() not in YES:
                raise Problem(tr("Nothing was changed."))
            apply_plan(plan)
        ask = tr("Download pictures of the games from the internet (GitHub, libretro-thumbnails)? [y/N] ")
        if args.pictures or (not args.yes and input(ask).strip().lower() in YES):
            new, with_picture, games = get_pictures(root)
            print(tr("Pictures downloaded: {new}. Games with a picture: {have} of {all}", new=new, have=with_picture, all=games))
    print(build_menu(root)[1])


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    try:
        main()
    except Problem as e:
        raise SystemExit(str(e))
