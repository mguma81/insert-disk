"""Game picture -> 144x120, 28 Amiga colours (12 bit), 5 bitplanes. Colours 0-3 are left for the menu."""
import re, struct, sys, unicodedata, zlib
from pathlib import Path

from texts import tr
try:
    from PIL import Image, ImageChops
except ImportError:                     # without Pillow only pictures converted earlier are used
    Image = None

HERE = Path(__file__).resolve().parent
INDEX = HERE / "pictures.txt"
PICTURE_DIR = HERE.parent / "Game pictures"
W, H, COLOURS, FIRST_COLOUR = 144, 120, 28, 4
RECORD = 64 + W // 8 * H * 5               # game CRC, palette, CRC of the picture name, picture


def trim(im):
    """Removes a plain border around the picture (at most 20% on each side)."""
    w, h = im.size
    corner = im.getpixel((0, 0))
    if max(corner) > 24:
        return im
    r = ImageChops.difference(im, Image.new("RGB", im.size, corner)).convert("L").point(lambda v: 255 * (v > 16)).getbbox()
    if not r:
        return im
    return im.crop((min(r[0], w // 5), min(r[1], h // 5), max(r[2], w - w // 5), max(r[3], h - h // 5)))


def shrink(file):
    im = Image.open(file).convert("RGB")
    w, h = im.size
    if w >= 600 and h <= 300:
        im = im.resize((w, h * 2), 0)
    im = trim(im)
    w, h = im.size
    s = min(W / w, H / h)
    return im.resize((max(1, round(w * s)), max(1, round(h * s))), Image.LANCZOS)


def record(z):
    file, crc, picture_crc = z
    im = shrink(file)
    q = im.quantize(COLOURS, Image.MEDIANCUT, kmeans=3, dither=0)
    p = (q.getpalette() + [0] * 768)[:3 * COLOURS]
    p4 = [min(15, (v + 8) // 17) for v in p]
    # match again to the colours the Amiga can really show
    pal = Image.new("P", (1, 1))
    pal.putpalette([v * 17 for v in p4] + [v * 17 for v in p4[-3:]] * (256 - COLOURS))
    q = im.quantize(palette=pal, dither=0)
    pix = [[2] * W for _ in range(H)]    # 2 = menu background
    x0, y0 = (W - im.width) // 2, (H - im.height) // 2
    d = q.load()
    for y in range(im.height):
        for x in range(im.width):
            pix[y0 + y][x0 + x] = FIRST_COLOUR + min(d[x, y], COLOURS - 1)
    out = struct.pack(">I", crc) + b"".join(struct.pack(">H", p4[i] << 8 | p4[i + 1] << 4 | p4[i + 2])
                                             for i in range(0, 3 * COLOURS, 3))
    out = bytearray(out + struct.pack(">I", picture_crc))
    for b in range(5):
        for w in pix:
            out += int("".join("1" if v >> b & 1 else "0" for v in w), 2).to_bytes(W // 8, "big")
    assert len(out) == RECORD
    return bytes(out)


def key(s):
    """Name without brackets, articles and signs; II = 2."""
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[(\[].*", "", s).replace("'", "").replace("_", " ") or s
    roman = {"i": "1", "ii": "2", "iii": "3", "iv": "4", "v": "5", "vi": "6"}
    return "".join(roman.get(w, w) for w in re.findall(r"[a-z0-9]+", s) if w not in ("the", "a", "an", "and", "of", "n"))


def build_previews(games, target):
    """Gives each game its picture number and builds previews.dat. Finished pictures are reused."""
    old = {}
    if target.exists():
        d = target.read_bytes()
        for i in range(0, len(d) - RECORD + 1, RECORD):
            old[d[i:i + 4]] = d[i:i + RECORD]
    index = {}
    if INDEX.exists():
        for x in INDEX.read_text("utf-8-sig").splitlines():
            if "|" in x and not x.startswith("#"):
                file, _, picture = x.partition("|")
                index[file.strip()] = picture.strip()
    can_convert = Image is not None and PICTURE_DIR.is_dir()
    if can_convert:                                   # new games: a picture with the same name
        names = {}
        for n in sorted((p.stem for p in PICTURE_DIR.glob("*.png")), key=lambda n: (len(n), n), reverse=True):
            names[key(n)] = n
        fresh = [g for g in games if g["file"] not in index]
        for g in fresh:
            index[g["file"]] = names.get(key(g["title"]), "")
        if fresh:
            INDEX.write_text('# game file | picture name in the folder "Game pictures" (without .png); empty = no preview\n'
                            + "".join(f"{k} | {v}\n" for k, v in sorted(index.items())), "utf-8-sig")
    records, todo = {}, []
    for g in games:
        file, picture = g["file"], index.get(g["file"], "")
        k = struct.pack(">I", zlib.crc32(file.encode()))
        picture_crc = zlib.crc32(picture.encode())
        st = old.get(k)
        if file in index and not picture:
            continue
        if st and (not can_convert or st[60:64] == struct.pack(">I", picture_crc)):
            records[file] = st
        elif picture and can_convert:
            p = PICTURE_DIR / (picture + ".png")
            if p.is_file():
                todo.append((file, (p, zlib.crc32(file.encode()), picture_crc)))
            else:
                print(tr("WARNING: picture not found:"), p.name.encode("ascii", "replace").decode())
    if len(todo) > 40:
        if getattr(sys, "frozen", False):       # inside the .exe: threads instead of more copies of the program
            from multiprocessing.pool import ThreadPool as Pool
        else:
            from multiprocessing import Pool
        from multiprocessing import cpu_count
        with Pool(max(1, min(8, cpu_count() - 1))) as pool:
            results = pool.map(record, [z for _, z in todo], 8)
    else:
        results = [record(z) for _, z in todo]
    records.update(zip((p for p, _ in todo), results))
    data = bytearray()
    for g in games:
        if g["file"] in records:
            g["picture"] = len(data) // RECORD
            data += records[g["file"]]
    if not target.exists() or target.read_bytes() != data:
        tmp = target.with_suffix(".tmp")
        tmp.write_bytes(data)
        tmp.replace(target)
    print(tr("Pictures: {have} of {all} games, new: {new}", have=len(records), all=len(games), new=len(todo)))
