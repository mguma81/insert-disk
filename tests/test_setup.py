"""Tests the sorting of games, its undo, the console folder and the picture download on made-up files."""
import hashlib
import io
import json
import random
import shutil
import sys
import tempfile
import zipfile
from pathlib import Path

STICK = Path(__file__).resolve().parent.parent / "usb-stick"
sys.path.insert(0, str(STICK / "Menu"))
import setup_games as S  # noqa: E402

rnd = random.Random(1)
disk = lambda: rnd.randbytes(64) + bytes(S.SIZE - 128) + rnd.randbytes(64)


def state(root):
    return {p.relative_to(root).as_posix(): hashlib.sha1(p.read_bytes()).hexdigest()
            for p in root.rglob("*") if p.is_file() and not p.name.endswith(".jsonl")}


def put(root, files):
    for name, data in files.items():
        p = root / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)


def packed(**files):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as z:
        for n, d in files.items():
            z.writestr(n.replace("__", " ") + ".adf", d)
    return b.getvalue()


class Stop(Exception):
    pass


with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    root = tmp / "stick"
    shutil.copytree(STICK, root)
    moon, dup = disk(), disk()
    put(root / "ADF", {
        "M/Moon Game.adf": moon, "D/Deep/Deep A.adf": disk(), "D/Deep/Deep B.adf": disk(),       # already sorted
        "Zool (Disk 1 of 2).adf": disk(), "Zool (Disk 2 of 2).adf": disk(),
        "stuff/Lotus Disk1.adf": disk(), "stuff/Lotus Disk2.adf": disk(),
        "Turrican1.adf": disk(), "Turrican2.adf": disk(),                                       # two games, not two disks
        "Alpha A.adf": disk(), "Alpha B.adf": disk(), "Alpha C.adf": disk(), "Plan B.adf": disk(),
        "Quest (Pub) A.adf": disk(), "Quest (Pub) B level (Disk 2).adf": disk(), "Quest (Pub) save.adf": disk(),    # an extra disk
        "Race (Pub).adf": disk(), "Race (Pub) B track.adf": disk(), "Solo (Pub).adf": disk(), "Solo (Pub) editor.adf": disk(),
        "Pack.zip": packed(Pack__A=disk(), Pack__B=disk()), "one.zip": packed(Solo=disk()),
        "broken.zip": b"PK\3\4nonsense", "empty.zip": packed(), "3D Ball.adf": disk(), "Żółw.adf": disk(), "con.adf": disk(),
        "copy of moon.adf": moon, "x1.adf": dup, "x2.adf": dup, "blank.adf": bytes(S.SIZE), "short.adf": b"abc", "note.txt": b"hello"})
    before = state(root)
    plan = S.make_plan(root)
    assert state(root) == before, "planning must not change anything"
    S.apply_plan(plan)
    have = {p[4:] for p in state(root) if p.startswith("ADF/")}
    want = {"M/Moon Game.adf", "D/Deep/Deep A.adf", "D/Deep/Deep B.adf", "Z/Zool/Zool A.adf", "Z/Zool/Zool B.adf",
            "L/Lotus/Lotus A.adf", "L/Lotus/Lotus B.adf", "T/Turrican1.adf", "T/Turrican2.adf", "A/Alpha/Alpha A.adf",
            "A/Alpha/Alpha B.adf", "A/Alpha/Alpha C.adf", "P/Plan B.adf", "P/Pack/Pack A.adf", "P/Pack/Pack B.adf", "S/Solo.adf",
            "Q/Quest (Pub)/Quest (Pub) A.adf", "Q/Quest (Pub)/Quest (Pub) B.adf", "Q/Quest (Pub)/Quest (Pub) save.adf",
            "R/Race (Pub)/Race (Pub) A.adf", "R/Race (Pub)/Race (Pub) B.adf", "S/Solo (Pub)/Solo (Pub).adf", "S/Solo (Pub)/Solo (Pub) editor.adf",
            "0-9/3D Ball.adf", "Z/Zolw.adf", "0-9/_con.adf", "X/x1.adf", "note.txt",
            "000-insert-a500.adf", "000-insert-a1200.adf"}
    assert have == want, have ^ want
    aside = {p for p in state(root) if p.startswith(S.ASIDE)}
    assert aside == {f"{S.ASIDE}/{x}" for x in ("Damaged/broken.zip", "Damaged/blank.adf", "Damaged/short.adf", "Not games/empty.zip",
                                                "Duplicates/copy of moon.adf", "Duplicates/x2.adf", "Unpacked/Pack.zip",
                                                "Unpacked/one.zip")}, aside
    assert plan.duplicates == 2 and any("Turrican1" in x for x in plan.unsure)
    assert S.make_plan(root).empty, "a second run has nothing to do"
    after = state(root)
    assert S.undo(root) == [] and state(root) == before and not S.can_undo(root)

    # nested empty folders, a small letter as a folder, accents in a sorted game
    odd = tmp / "odd"
    put(odd / "ADF", {"pp/qq/rr/Zool.adf": disk(), "pp/qq/Alpha.adf": disk(), "pp/Beta.adf": disk(), "a/Aqua.adf": disk(), "Z/Żuk.adf": disk()})
    was = state(odd)
    S.apply_plan(S.make_plan(odd))
    now = {p.lower() for p in state(odd)}
    assert now == {"adf/z/zool.adf", "adf/a/alpha.adf", "adf/b/beta.adf", "adf/a/aqua.adf", "adf/z/zuk.adf"} and not (odd / "ADF/pp").exists(), now
    assert S.make_plan(odd).empty and S.undo(odd) == [] and state(odd) == was

    # interrupted at any moment: undo restores everything
    for stop in range(0, 30, 3):
        def progress(done=0, total=0, text="", stop=stop):
            if done >= stop:
                raise Stop
        try:
            S.apply_plan(S.make_plan(root), progress)
        except Stop:
            pass
        assert S.undo(root) == [] if S.can_undo(root) else stop == 0
        assert state(root) == before, stop
    # interrupted and started again: the same result, nothing lost
    try:
        S.apply_plan(S.make_plan(root), lambda done=0, *a: (_ for _ in ()).throw(Stop) if done == 9 else None)
    except Stop:
        pass
    S.apply_plan(S.make_plan(root))
    assert set(state(root).values()) >= set(after.values()) and {p for p in state(root) if p.startswith("ADF/")} == {"ADF/" + x for x in want}
    # a file changed after sorting is not removed by undo
    changed = root / "ADF/S/Solo.adf"

    # another folder: only copied; a third disk joins its game
    src = tmp / "my games"
    put(src, {"a/Zool (Disk 3 of 3).adf": disk(), "New Game.zip": packed(New__Game=disk()), "Moon.adf": moon})
    old = state(src)
    plan = S.make_plan(root, src)
    S.apply_plan(plan)
    assert state(src) == old and (root / "ADF/Z/Zool/Zool C.adf").is_file() and (root / "ADF/N/New Game.adf").is_file()
    assert plan.duplicates == 1 and not (root / "ADF/M/Moon.adf").exists()
    (root / "ADF/N/New Game.adf").write_bytes(b"high score")
    left = S.undo(root)
    assert len(left) == 1 and (root / "ADF/N/New Game.adf").read_bytes() == b"high score" and not (root / "ADF/Z/Zool/Zool C.adf").exists()
    try:
        S.make_plan(root, root / "ADF")
        raise AssertionError("the ADF folder itself was accepted")
    except S.Problem:
        pass

    # damaged undo file must not reach outside of the stick
    S.journal_path(root).write_text(json.dumps({"new": "../../evil", "sha1": ""}) + "\n")
    try:
        S.undo(root)
        raise AssertionError("unsafe undo accepted")
    except S.Problem:
        S.journal_path(root).unlink()

    # the folder that the console wants to see; files of the real package are kept
    shutil.rmtree(root / "THEA1200", ignore_errors=True)
    put(root / "THEA1200", {"whdboot/WHDLoad": b"the real one"})
    S.prepare_console_folder(root)
    assert (root / "THEA1200/whdboot/WHDLoad").read_bytes() == b"the real one" and (root / "THEA1200/Kickstarts").is_dir()
    assert all((root / "THEA1200" / n).is_file() for n in S.CONSOLE_FILES)
    assert not zipfile.ZipFile(root / "THEA1200/whdboot/boot-data.zip").testzip()

    # the official package, as an alternative: replaces our stand-ins, keeps everything else
    b = tmp / "package.zip"
    with zipfile.ZipFile(b, "w") as z:
        for n in ("THEA1200/version.txt", "THEA1200/whdboot/boot-data.zip", "THEA1200/whdboot/WHDLoad", "Games/readme.txt", "other/file.txt",
                  *("THEA1200/Kickstarts/" + k for k in S.KICKSTARTS.values())):
            z.writestr("package/" + n, n)
    kicks = list(S.KICKSTARTS.values())
    put(root / "THEA1200/Kickstarts", {kicks[0]: b"", kicks[1]: b"mine"})
    assert not S.has_kickstart(root, "Amiga 500")
    S.install_package(b, root)
    assert all(S.has_kickstart(root, e) for e in S.KICKSTARTS) and not (root / "other").exists()
    assert (root / "THEA1200/Kickstarts" / kicks[1]).read_bytes() == b"mine"
    assert (root / "THEA1200/whdboot/WHDLoad").read_bytes() == b"the real one"
    assert (root / "THEA1200/whdboot/boot-data.zip").read_bytes() == b"THEA1200/whdboot/boot-data.zip"
    for bad in ("package/THEA1200/whdboot/../../../evil.txt", "package/THEA1200/C:/evil.txt"):
        with zipfile.ZipFile(b, "w") as z:
            z.writestr("package/THEA1200/whdboot/x", "x")
            z.writestr(bad, "x")
        try:
            S.install_package(b, root)
            raise AssertionError("unsafe ZIP accepted")
        except S.Problem:
            pass

    # own files: user's changes are kept as .old, games.txt is not touched
    cfg = root / (S.ENTRIES["en"][0] + ".cfg")
    original = cfg.read_bytes()
    S.set_drive_speed(root, 100)
    text = cfg.read_text()
    assert "\nfloppy_speed=100\n" in text and '"floppy_speed=100" "floppy0=' in text and text.count("floppy_speed=200") == 1
    S.install_menu_files(STICK, root)                       # refreshing keeps the chosen speed
    assert S.drive_speed(root) == 100 and not Path(str(cfg) + ".old").exists()
    S.set_drive_speed(root, 200)
    assert S.drive_speed(root) == 200 and cfg.read_bytes() == original
    cfg.write_bytes(original + b"; mine\n")
    S.install_menu_files(STICK, root)
    assert cfg.read_bytes() == original and Path(str(cfg) + ".old").read_bytes().endswith(b"; mine\n")

    # pictures from a pretended server
    png = b"\x89PNG\r\n\x1a\n" + b"x" * 50
    names = ["Zool", "Moon Game - The Return", "Lotus II", "Deep"]
    asked = []

    def fetch(url, limit):
        asked.append(url)
        if url == S.PICTURE_LIST:
            return json.dumps({"tree": [{"type": "blob", "path": f"Named_Snaps/{n}.png"} for n in names + ["..\\evil"]]}).encode()
        if "Deep" in url:
            raise OSError("404")
        return png
    new, with_picture, games = S.get_pictures(root, fetch=fetch)
    assert new == 2 and with_picture == 2 and {p.name for p in (root / "Game pictures").iterdir()} == {"Zool.png", "Moon Game - The Return.png"}
    asked.clear()
    S.get_pictures(root, fetch=fetch)
    assert not any("Zool" in u for u in asked), "pictures are not downloaded twice"
    shutil.rmtree(root / "Game pictures")
    count, out = S.build_menu(root)
    assert count["A500"] == games and "Amiga 500" in out and (root / "ADF/menu-a500.adf").stat().st_size == S.SIZE

    # the other language: names of the entries, hint disks, genres; the speed and the user's changes stay
    S.set_drive_speed(root, 100)
    games = root / "Menu/games.txt"
    games.write_text(games.read_text("utf-8-sig").replace("Platform games | Zool | both", "Puzzle games | My Zool | A1200"), "utf-8-sig")
    hint = (root / "ADF/000-insert-a500.adf").read_bytes()
    english = {p.name for p in root.iterdir()}, games.read_text("utf-8-sig")
    S.texts.set_language("pl")
    S.install_menu_files(STICK, root)
    S.build_menu(root)
    assert {p.name for p in root.iterdir() if p.suffix in (".cfg", ".adf")} == {e + x for e in S.ENTRIES["pl"] for x in (".cfg", ".adf")}
    assert S.drive_speed(root) == 100 and S.texts.read_language(root / "Menu") == "pl"
    assert (root / "ADF/000-insert-a500.adf").read_bytes() == (root / (S.ENTRIES["pl"][0] + ".adf")).read_bytes() != hint
    text = games.read_text("utf-8-sig")
    assert "Logiczne | My Zool | A1200 | ADF/Z/Zool/Zool A.adf" in text and "| obie |" in text and "both" not in text
    prg = (root / "ADF/menu-a500.prg").read_bytes()
    assert "Wybierz listę".encode("cp852") in prg and b"Choose a list" not in prg
    S.texts.set_language("en")
    S.install_menu_files(STICK, root)
    S.build_menu(root)
    assert ({p.name for p in root.iterdir()}, games.read_text("utf-8-sig")) == english and S.drive_speed(root) == 100
    assert (root / "ADF/000-insert-a500.adf").read_bytes() == hint == (STICK / "ADF/000-insert-a500.adf").read_bytes()

    # version on the stick: written after a build; 1.0 left no number, an unfinished stick has no version
    version = root / "Menu/version.txt"
    assert version.read_text().strip() == S.VERSION == S.stick_version(root)
    version.unlink()
    assert S.stick_version(root) == "1.0"
    version.write_text("rubbish")
    assert S.stick_version(root) == "1.0" and S.version_key("1.10") > S.version_key("1.9") > S.version_key("1.0")
    empty = tmp / "empty"
    S.install_menu_files(STICK, empty)
    assert S.stick_version(empty) is None

    # another version of a game: kept as a second one, or put in its place; both can be undone
    lib = tmp / "lib"
    old_a, new_a, new_b, other = disk(), disk(), disk(), disk()
    put(lib / "ADF", {"Z/Zool/Zool A.adf": old_a, "Z/Zool/Zool B.adf": other, "s/solo.adf": old_a[::-1]})
    news = tmp / "news"
    put(news, {"Zool (Disk 1 of 2).adf": new_a, "Zool (Disk 2 of 2).adf": other, "Solo.adf": new_b, "Fresh.adf": disk()})
    was = state(lib)
    plan = S.make_plan(lib, news)
    assert set(plan.updates.values()) == {"Z/Zool/Zool A.adf", "s/solo.adf"} and plan.duplicates == 1 and not plan.replace, plan.updates
    S.apply_plan(plan)
    assert (lib / "ADF/Z/Zool/Zool A.adf").read_bytes() == old_a and (lib / "ADF/Z/Zool/Zool A [2].adf").read_bytes() == new_a
    assert S.undo(lib) == [] and state(lib) == was
    for stop in (None, 0, 1, 2, 3):
        def progress(done=0, total=0, text="", stop=stop):
            if stop is not None and done >= stop:
                raise Stop
        plan = S.make_plan(lib, news)
        plan.replace = True
        try:
            S.apply_plan(plan, progress)
        except Stop:
            pass
        now = state(lib)
        assert set(now.values()) >= set(was.values()), "an old disk was lost"
        if stop is None:
            assert (lib / "ADF/Z/Zool/Zool A.adf").read_bytes() == new_a and (lib / "ADF/s/solo.adf").read_bytes() == new_b
            assert (lib / "Set aside/Replaced/Zool A.adf").read_bytes() == old_a and (lib / "ADF/F/Fresh.adf").is_file()
            assert len(now) == 6 and S.make_plan(lib, news).empty
        assert (S.undo(lib) == [] if S.can_undo(lib) else stop == 0) and state(lib) == was, stop

    # the older Polish edition: everything is taken over, also after an interruption at any moment
    crc = S.zlib.crc32
    pl500, pl1200 = S.ENTRIES["pl"]
    for language, stops in (("pl", range(0, 60, 3)), ("en", (None,))):
        for stop in stops:
            S.texts.set_language(language)
            old = tmp / f"old-{language}-{stop}"
            cfg = (STICK / (S.ENTRIES["en"][0] + ".cfg")).read_bytes().replace(b"GAMES:", b"GRY:").replace(b"floppy_speed=200", b"floppy_speed=100", 1)
            path = "ADF/Z/Zool.adf"
            favs = b"ULU1" + (1).to_bytes(2, "big") + bytes(2) + crc(path.encode()).to_bytes(4, "big") + bytes(2036)
            state_name = f"{crc(path.encode()):08X}.uss"
            put(old, {path: b"zool", "ADF/M/Moon.adf": b"moon", "ADF/000-pusta.adf": b"0", "ADF/000-zacheta-a500.adf": b"1", "ADF/podglad.dat": b"",
                      "ADF/menu-a500.adf": b"old menu", "ADF/menu-a500.prg": b"old prg", "Menu/menu.py": b"old py", "Menu/gatunki.txt": b"x",
                      "Menu/gry.txt": f"Logiczne | Moj Zool | obie | {path}\n".encode("utf-8-sig"), "Menu/zdjecia.txt": f"{path} | Zool\n".encode("utf-8-sig"),
                      "Ulubione/ulubione.dat": favs, "Zapisy/A500-" + state_name: b"state", "Zapisy/biezacy-A500.uss": b"last",
                      "Zapisy/inny-A1200.uss": b"other", "Zapisy/robocza-A500.uss": b"part", pl500 + ".cfg": cfg, pl500 + ".adf": b"hint",
                      pl1200 + ".cfg": cfg, pl1200 + ".adf": b"hint", "Amiga CD32.cfg": b"cd32"})
            was = state(old)
            assert S.old_edition(old)
            steps = iter(range(10 ** 6))

            def progress(done=0, total=0, text="", stop=stop, steps=steps):
                if next(steps) == stop:
                    raise Stop
            try:
                S.convert_old(STICK, old, progress)
            except Stop:
                assert S.old_edition(old), "an unfinished change must be noticed"
            count, saves, favourites = S.convert_old(STICK, old) if S.old_edition(old) else (dict(A500=2, A1200=2), 1, 1)
            assert count == dict(A500=2, A1200=2) and (saves, favourites) == (1, 1), (stop, count, saves, favourites)
            now = state(old)
            assert not S.old_edition(old) and S.stick_version(old) == S.VERSION and S.drive_speed(old) == 100
            assert (old / "Favourites/favourites.dat").read_bytes() == b"FAV1" + favs[4:]
            assert {p.name: p.read_bytes() for p in (old / "Saves").iterdir()} == {"A500-" + state_name: b"state", "current-A500.uss": b"last", "other-A1200.uss": b"other"}
            assert ("Logiczne | Moj Zool | obie |" if language == "pl" else "Puzzle games | Moj Zool | both |") in (old / "Menu/games.txt").read_text("utf-8-sig")
            assert {p: now[p] for p in was if p.startswith(("Ulubione", "Zapisy", "ADF/Z", "ADF/M/", "Amiga CD32"))} == {
                p: h for p, h in was.items() if p.startswith(("Ulubione", "Zapisy", "ADF/Z", "ADF/M/", "Amiga CD32"))}
            assert set(now.values()) >= set(was.values()) and S.make_plan(old).empty and not list(old.rglob("*.old")) and not list(old.rglob("*.part"))
            assert {p.name for p in old.glob("*.cfg")} == {"Amiga CD32.cfg", *(e + ".cfg" for e in S.ENTRIES[language])}
    S.texts.set_language("en")
print("ok")
