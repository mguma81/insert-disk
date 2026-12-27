"""Goes through the pages for updating a stick and replacing games, without a window, in both languages."""
import ast
import re
import sys
import tempfile
import time
from pathlib import Path

HOME = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HOME / "app"))
sys.dont_write_bytecode = True
import insert_disk as I  # noqa: E402

S = I.core
info = (HOME / "app" / "version.txt").read_text("utf-8")
assert set(re.findall(r"Version', '([\d.]+)'", info)) == {S.VERSION}, "app/version.txt has another version"
assert {ast.literal_eval(x)[:2] for x in re.findall(r"vers=(\([\d, ]+\))", info)} == {S.version_key(S.VERSION)}
assert re.search(rf"(?m)^## {re.escape(S.VERSION)}\b", (HOME / "CHANGELOG.md").read_text("utf-8")), "CHANGELOG.md lacks this version"


class Hooks:
    def __init__(self, stick, games):
        self.stick, self.games, self.url = stick, games, ""

    def drives(self):
        return [I.disks.Drive(str(self.stick), "AMIGA", "FAT32", 12 << 30, True, 29 << 30, 7, False)]

    def folder(self, title):
        return str(self.games)

    def open_url(self, url):
        self.url = url

    def sound(self, on):
        pass

    def close(self):
        pass


def disk(n):
    return bytes([n]) * S.SIZE


def files(root):
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob("*") if p.is_file()}


for language in ("en", "pl"):
    with tempfile.TemporaryDirectory() as tmp:
        stick, games = Path(tmp) / "stick", Path(tmp) / "games"
        (stick / "ADF/Z").mkdir(parents=True)
        games.mkdir()
        (stick / "ADF/Z/Zool.adf").write_bytes(disk(1))
        (games / "Zool.adf").write_bytes(disk(2))
        (games / "Alpha.adf").write_bytes(disk(3))
        I.texts.set_language("en")
        S.install_menu_files(I.STICK_FILES, stick)
        S.set_drive_speed(stick, 100)
        S.build_menu(stick)
        (stick / "Saves").mkdir(exist_ok=True)
        (stick / "Saves/A500-1.uss").write_bytes(b"save")
        I.texts.set_language(language)
        hooks = Hooks(stick, games)
        ui = I.Ui(hooks)

        def press(label):
            assert ui.press(label), (label, ui.page, ui.message, [b[1] for b in ui.buttons])
            end = time.time() + 60
            while ui.job:
                time.sleep(0.01)
                ui.tick()
                assert time.time() < end
            ui.render()
            boxes = [b[0] for b in ui.buttons if b[1]]
            assert all(b[0] >= 0 and b[2] < I.W - 8 for b in boxes), (ui.page, boxes)
            assert all(a[2] < b[0] or b[2] < a[0] or a[3] < b[1] or b[3] < a[1] for i, a in enumerate(boxes) for b in boxes[:i]), ui.page

        def choose():
            press("Start") if ui.page == "welcome" else ui.go_stick()
            ui.pick(0)
            press("Next")

        # a newer menu: nothing may change
        version = stick / "Menu/version.txt"
        version.write_text("99.0")
        before = files(stick)
        choose()
        assert ui.page == "update" and not ui.press("Update") and files(stick) == before
        press("Open web page")
        assert hooks.url == I.RELEASES_URL

        # version 1.0: stopped first, then finished
        version.unlink()
        (stick / "Menu/menu.py").write_text("old")
        choose()
        assert ui.page == "update"
        ui.render()
        assert ui.press("Update")
        ui.cancel.set()
        while ui.job:
            time.sleep(0.01)
            ui.tick()
        assert ui.page == "update" and ui.message and S.stick_version(stick) == "1.0"
        press("Update")
        assert ui.page == "done", (ui.page, ui.message)
        assert S.stick_version(stick) == S.VERSION and S.drive_speed(stick) == 100
        assert (stick / "Menu/menu.py").read_bytes() == (I.STICK_FILES / "Menu/menu.py").read_bytes()
        assert (stick / "Saves/A500-1.uss").read_bytes() == b"save" and (stick / "ADF/Z/Zool.adf").read_bytes() == disk(1)

        # the older Polish edition: updated
        old = Path(tmp) / "old"
        for name in ("Ulubione", "Zapisy", "Menu", "ADF/Z"):
            (old / name).mkdir(parents=True)
        (old / "ADF/Z/Zool.adf").write_bytes(disk(1))
        (old / "Menu/gry.txt").write_text("Logiczne | Zool | obie | ADF/Z/Zool.adf\n", "utf-8-sig")
        (old / "Menu/menu.py").write_text("old")
        hooks.stick = old
        choose()
        assert ui.page == "convert", ui.page
        press("Update")
        assert ui.page == "done" and S.stick_version(old) == S.VERSION, ui.message
        assert not S.old_edition(old)
        hooks.stick = stick

        # the same version: straight to the games; a changed game replaces the old one, then undo
        choose()
        assert ui.page == "games"
        press("Choose folder")
        press("Next")
        assert ui.page == "versions" and not ui.plan.replace
        press("Replace old")
        press("Keep both")
        assert not ui.plan.replace
        press("Replace old")
        press("Next")
        assert ui.page == "options"
        press("Insert disk!")
        assert ui.page == "done" and (stick / "ADF/Z/Zool.adf").read_bytes() == disk(2) and (stick / "ADF/A/Alpha.adf").is_file()
        press("Undo sorting")
        assert (stick / "ADF/Z/Zool.adf").read_bytes() == disk(1) and not (stick / "ADF/A").exists()
print("ok")
