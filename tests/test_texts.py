"""Every text of the programs must have a Polish translation with the same fields."""
import ast
import string
import sys
from pathlib import Path

HOME = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HOME / "usb-stick" / "Menu"))
import texts  # noqa: E402

fields = lambda s: sorted(f for _, f, _, _ in string.Formatter().parse(s) if f)
for en, pl in texts.PL.items():
    assert fields(en) == fields(pl), en
used = set()
for file in [*(HOME / "usb-stick" / "Menu").glob("*.py"), *(HOME / "app").glob("*.py")]:
    for node in ast.walk(ast.parse(file.read_text("utf-8"))):
        if isinstance(node, ast.Call) and getattr(node.func, "id", getattr(node.func, "attr", "")) == "tr" and node.args:
            arg = node.args[0]
            for part in [arg, *getattr(arg, "values", [])]:              # tr("text") or tr(x or "text")
                if isinstance(part, ast.Constant) and isinstance(part.value, str):
                    used.add(part.value)
missing = {t for t in used if t.strip() and t not in texts.PL}
assert not missing, missing
for pages in (texts.MANUAL, texts.MANUAL_PL):
    assert len(pages) == len(texts.MANUAL) and all(len(line) <= 36 for _, body in pages for line in body.strip("\n").split("\n"))
print("ok")
