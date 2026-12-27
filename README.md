# Insert Disk

[Wersja polska](README.pl.md)

**A nostalgic game menu for THEA1200.**

Remember? You put in a disk, heard the drive and waited for the game to load. Insert Disk brings that back on the Retro Games **THEA1200**: the original Kickstart insert-disk screen, the sound of the drive and games that load from disks, plus a menu so that you do not have to look for them.

You choose an "Amiga 500" or "Amiga 1200" entry, see the insert-disk screen, press **Amiga+F8** and pick a game from a list. The menu is a real 68000 program that runs on the emulated Amiga, straight from a USB stick, on the standard firmware. Nothing on the console is changed.

No games and no Kickstart files are included.

> Unofficial hobby project. It is not connected with or endorsed by Retro Games Ltd or the owners of the Amiga name.

## Screenshots

The Windows program that prepares the stick:

| Start and language | The plan before sorting | Options |
|---|---|---|
| ![Start and language](docs/start-en.png) | ![The plan before sorting](docs/plan-en.png) | ![Options](docs/options-en.png) |

The menu on the Amiga:

| Lists and genres | Games with pictures | Search and favourites |
|---|---|---|
| ![Lists and genres](docs/menu-en.png) | ![Games with pictures](docs/list-en.png) | ![Search and favourites](docs/search-en.png) |

The games and pictures shown here are made up.

## What it does

- Lists all games in the `ADF` folder by genre and alphabetically, with multi-disk games shown as one entry
- Search by any part of the title (F2)
- Favourites
- One saved state per game, separate for the Amiga 500 and the Amiga 1200
- Optional game pictures next to the list
- Built-in manual (F1)
- The original insert-disk screen of Kickstart 1.3 or 3.1, with a small hint: "Press Amiga+F8: game menu"
- In English and Polish

## What you need

- THEA1200 with firmware 1.0.3 or newer (made and tested with 1.0.5)
- A USB stick formatted as exFAT or FAT32 (tested with FAT32)
- Your own disk images. The menu lists `.adf`, `.adz`, `.dms` and `.ipf` files, but only `.adf` has been tested

## Installation on Windows

Download `Insert Disk.exe` from the Releases page and start it. There is nothing to install on the computer. On the first screen choose **English** or **Polski**: the program and the menu on the Amiga will use that language. The program then takes you through three steps:

1. **Stick.** Choose the USB stick. Its contents stay as they are. If you want, the program can format it as FAT32 (up to 32 GB) or exFAT. **Formatting erases everything on the stick**, so the program shows what is on it and asks you to type FORMAT. It formats only removable USB sticks.
2. **Games.** Choose the folder with your games. You see the whole plan before anything is moved.
3. **Options.** Pictures from the internet, the drive speed (as in 1990, or twice as fast) and, if you like, the Kickstart files from the official package.

You do not have to download anything else: when you start an entry for the first time, the console copies its own Kickstart files to the stick. If you would rather have them there right away, choose "Get the package" in the options. The program opens the Retro Games page and unpacks the ZIP file you download there.

**Adding games later.** Start the program again and choose the folder with the new games. Games that are already on the stick are skipped. If a disk has the same name but other contents, for example a newer version, you can keep both or replace the old one. The old disk is moved to `Set aside/Replaced`, and you can undo it. A disk also differs if a game saved something to it, so "Keep both" is the default.

**Updating the menu.** Start the new program, choose the stick and press "Next". If the menu on the stick is older, the program offers an update. Games, favourites, saves, pictures and the drive speed are kept. A stick with a newer menu is not changed. See the [changelog](CHANGELOG.md) for what is new.

**Changing the language.** Choose the language on the first screen, then the stick and "Use the stick".

**"Windows protected your PC".** The program has no paid digital signature, so Windows may show this message, and some antivirus programs may be suspicious. You can compare the file with the SHA-256 sum given on the Releases page, build the program yourself (see below), or use the scripts.

## Installation with the scripts (any system)

You need [Python](https://www.python.org/downloads/) 3.9 or newer and, for pictures, `pip install pillow`. The scripts were tested on Windows.

1. Copy everything from the `usb-stick` folder of this project to the root of the stick.
2. Put your games in the `ADF` folder on the stick, in any order.
3. Run `Menu/Setup games.bat` on the stick, or

   ```
   python Menu/setup_games.py E:\
   ```

   with the drive letter or folder of your stick. It shows a plan, asks, sorts the games, offers to download pictures and builds the menu. It also makes the `THEA1200` folder that the console needs. Add `--lang pl` once for a Polish menu.

Use only this one stick in the console. The entries expect it to be the first USB drive.

**Run step 3 again whenever you add or remove games.**

## Starting it

1. In the carousel choose **Media Access** and press **A**.
2. Choose "Amiga 500 - game menu Amiga+F8" or "Amiga 1200 - game menu Amiga+F8", press **A**, then **HOME**.
3. On the insert-disk screen press **Amiga+F8**.

Most older games were written for the Amiga 500, so try that entry first. If a game does not work, try the other one.

If the picture does not fill the screen, press **HOME + Y** on the gamepad and choose full screen.

## Keys

Hold the **Amiga** key together with the function key. Plain function keys go to the game.

| Keys | Action |
|---|---|
| Amiga+F8 | game menu. Ends the running game |
| Amiga+F9 | list of disks, to change the disk during a game |
| Amiga+F10 | emulator settings: gamepad, joystick, processor |
| Amiga+F6 | save the state of the game |
| Amiga+F7 | load the saved state |
| Amiga+F4 | drive speed 100% and restart, for games that fail at 200% |
| Amiga+F5 | drive speed 200% (the default) |

In the menu:

| Keys | Action |
|---|---|
| Arrows or joystick | move; left and right change the page |
| Enter or fire | open a list or start a game |
| Esc | back |
| Space or F3 | add to or remove from favourites (in the search only F3) |
| F2 | search |
| A-Z, 0-9 | jump to a letter or to games with a digit |
| F1 | manual |

## Where to get games legally

- **Your own disks.** With a floppy drive and an adapter such as [Greaseweazle](https://github.com/keirf/greaseweazle) you can read your old Amiga disks on a computer and save them as `.adf` files.
- **[Aminet](https://aminet.net/)**, the big Amiga archive, has many free games. Most of them are packed as `.lha` for a hard disk, so look for the ones that come as a disk image.
- **New games.** People still write games for the Amiga. Many authors offer them on [itch.io](https://itch.io/games/tag-amiga), free or for a small price, often as `.adf`.

An old game that is no longer sold is not automatically free. If you are not sure, look for a statement of the author or publisher.

## How the games are sorted

```
ADF/
  A/
    Another World/
      Another World A.adf
      Another World B.adf
    Arkanoid.adf
  0-9/
    1943.adf
```

- One folder per letter, `0-9` for digits. A game with more disks gets its own folder, with the disks named `A`, `B`, `C`...
- Disks are recognised by names such as `(Disk 1 of 2)`, `Disk1` or `A`, `B`. An extra disk such as `Game (Publisher) save` joins its game. ZIP files are unpacked.
- Tested with large collections that use these two ways of naming files:
  - `Title (Publisher) A.adf`, `Title (Publisher) B.adf`
  - `Title (Year)(Publisher)(Disk 1 of 2)[notes].adf`, as in TOSEC
- `Turrican1` and `Turrican2` could be two games or two disks. Such files are kept as separate games and listed under "Please check".
- **Nothing is deleted.** Duplicates and damaged or blank images from the `ADF` folder go to `Set aside`. Files from any other folder are only copied.
- **Sorting can be undone**, also after an interruption: use the button in the program or `python Menu/setup_games.py E:\ --undo`.
- Games that are already sorted are not moved.
- Names are changed to plain ASCII letters.

**Do not rename or move a game once you have saved it or added it to favourites.** Saves, favourites and pictures are tied to its path.

## Genres and titles

The first run creates `Menu/games.txt`, one line per game:

```
genre | title in the menu | amiga (A500, A1200 or both) | file
```

Change the first three columns as you like and run `menu.py` again; your changes are kept. Default genres come from `Menu/genres.txt`, by the beginning of the file name. Unknown games go to "Other".

## Game pictures (optional)

The program can download screenshots from the [libretro-thumbnails](https://github.com/libretro-thumbnails/Commodore_-_Amiga) collection on GitHub. That collection states no licence, so the pictures are not part of this project. Only pictures for your games are downloaded; the titles are compared on your computer. Not every game has a picture, and now and then one may be wrong.

- `Menu/pictures.txt` shows which picture belongs to which game, and you can correct it there.
- You can also put your own PNG files in the folder `Game pictures`, named after the game, for example `Another World.png`.

## Files

| File in `Menu` | Purpose |
|---|---|
| `menu.py` | builds the menu disks `ADF/menu-a500.adf` and `ADF/menu-a1200.adf`, and the same programs as `.prg` files for fast loading |
| `pictures.py` | converts pictures for the menu (used by `menu.py`) |
| `setup_games.py` | sorts the games, downloads pictures and builds the menu; `--replace` puts new versions of disks in place of the old ones, `--undo` reverses the sorting, `--lang` changes the language |
| `hintdisk.py` | makes the two disks that add the hint to the insert-disk screen |
| `texts.py` | all texts in English and Polish |
| `font.txt` | the menu font as text, drawn for this project |
| `genres.txt` | default genres |

Created on the stick while you use it: `Favourites`, `Saves`, `Set aside`, `Menu/games.txt`, `Menu/language.txt`, `Menu/undo.jsonl` and, with pictures, `Game pictures`, `Menu/pictures.txt` and `ADF/previews.dat`.

The Windows program is `app/insert_disk.py`. It uses the same files. To build it: `pip install pillow pyinstaller`, then `python app/build.py`.

## How it works

- Each entry is a `.cfg` file with an `.adf` file of the same name, which makes it appear in Media Access.
- The menu is a 68000 program, generated by the small assembler inside `menu.py`. A tiny loader on the menu disk loads it directly from the stick. If that fails, the loader uses the slower copy on the disk.
- To start a game the menu asks the emulator to insert the disk image into DF0 and resets the Amiga. The console's emulator differs from the public Amiberry source here: it uses call 127 with an AmigaDOS lock, as its own System Manager does.
- The hint is added by a boot sector. It calls the Kickstart routine that draws the insert-disk screen, adds the text and returns as if the disk was not bootable. The Kickstart file is not modified.
- Amiga+F6 writes `Saves/current-A500.uss` (or `-A1200`). The next time the menu starts, it recognises the game and renames the file.

## The THEA1200 folder and WHDLoad games

The console opens Media Access only if the stick has a folder `THEA1200` with a certain layout. Insert Disk makes it with small stand-in files. The console then copies its own Kickstart files there; the project contains none.

This is enough for disk images. If you also want to play WHDLoad games (`.lha`), unpack the official [THEA1200 WHDLoad package](https://retrogames.biz/links/thea1200/whdload) to the root of the stick and let it replace the files in `THEA1200`, or use "Get the package" in the Windows program. Insert Disk leaves an existing package alone.

## Troubleshooting

| Problem | What to try |
|---|---|
| The console does not see the stick | it needs FAT32 or exFAT and an MBR partition table. The program warns you about a GPT one, but does not change it |
| Black screen, or back to the carousel | use only one stick. After the first start `THEA1200/Kickstarts` on the stick should hold `kick34005.A500` and `kick40068.A1200` |
| Amiga+F8 does not show the menu | start Insert Disk or `setup_games.py` again and check that `ADF/menu-a500.adf` and `ADF/menu-a1200.adf` exist |
| "Disk error" | the file was renamed or removed after the menu was built: start Insert Disk or `setup_games.py` again |
| A game does not load | press Amiga+F4, or try the other Amiga |
| New games are missing | start Insert Disk or `setup_games.py` again |
| A saved state is not marked in the menu | return to the menu with Amiga+F8 after saving |

## Limits

- The console cannot start this menu by itself at power-on.
- Formatting changes only the file system, not the partition table.
- Tested on one THEA1200 with firmware 1.0.5. Other firmware versions may behave differently.

## Tests

The programs in the `tests` folder work with made-up files in a temporary folder. They need no games, no Kickstart files and no internet connection.

## Licence

[MIT](LICENSE). Created by GuMa with the help of Claude, Anthropic's AI assistant.

The Windows program contains Python, Tcl/Tk and Pillow, see [THIRD-PARTY.md](THIRD-PARTY.md). The font, the drawings and the sounds were made for this project.

Amiga, Kickstart, THEA1200 and game names belong to their owners. Please use only games you have the right to use.
