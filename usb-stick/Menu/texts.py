"""Texts of the project in English and Polish. The programs use the English text; tr() finds the Polish one."""
from pathlib import Path

LANGUAGES = {"en": "English", "pl": "Polski"}
language = "en"


def set_language(code):
    global language
    language = code if code in LANGUAGES else "en"


def read_language(menu_dir):
    """The language chosen for a stick, or None."""
    p = Path(menu_dir) / "language.txt"
    code = p.read_text("ascii", "ignore").strip() if p.is_file() else None
    return code if code in LANGUAGES else None


def tr(text, **values):
    s = PL.get(text, text) if language == "pl" else text
    return s.format(**values) if values else s


def english(text):
    """The English text for a Polish one (genres in games.txt)."""
    return BACK.get(text, text)


def manual():
    return MANUAL_PL if language == "pl" else MANUAL


# manual pages of the menu (F1): title and up to 16 lines of 36 characters
MANUAL = (
    ("Moving around", """
Up / down        choose an entry
Left / right     previous or next
                 page
Enter or fire    open a list or
                 start a game
Esc              back to the list
                 above
A-Z              jump to games with
                 this letter
0-9              games with a digit

The joystick works like the arrows.
Left on the first page goes back to
the previous list.
Stop on a game and its picture
appears next to the list."""),
    ("Searching", """
F2               search for a game
Backspace        delete a letter
Arrows           choose a result
Enter or fire    start the game
F3               add to Favourites
Esc              back to the list
F2 again         new search

Type the title or a part of it.
The list changes as you type.

You can type several fragments
separated by spaces, in any order,
for example: isl mon"""),
    ("Favourites and starting games", """
Space or F3      adds the game to
                 Favourites, once
                 more removes it
\x03                favourite game

After you choose a game the Amiga
restarts and loads it from the disk.
This takes about as long as on a
real Amiga, so give it a moment.

Amiga+F8         back to the menu,
                 also during a game

Note: Amiga+F8 ends the game. If you
have not saved it, it is lost."""),
    ("Changing disks and settings", """
Amiga+F9         list of disks

When a game asks for another disk:
1. press Amiga+F9
2. open the folder with its letter
3. open the folder of the game
4. choose the disk: A is the first,
   B the second, C the third...

Amiga+F10        settings: gamepad,
                 joystick, processor

Game not working? Press Amiga+F4:
drive at 100% and restart. Amiga+F5:
200% again. Or try the other Amiga."""),
    ("Saving a game", """
Hold the Amiga key and press F:
Amiga+F6         save the game state
Amiga+F7         load the state

A game with a state is marked \x01.
Select it and press Amiga+F7 to load
the state at once. All of them are
on the Saved games list.

Each game has one state, separate
for the Amiga 500 and 1200. A new
state replaces the old one.

With no state Amiga+F7 starts anew.
Save when the drive is not working."""),
)

MANUAL_PL = (
    ("Poruszanie się po menu", """
Góra / dół       wybór pozycji
Lewo / prawo     poprzednia albo
                 następna strona
Enter lub fire   otwiera listę albo
                 uruchamia grę
Esc              powrót do listy
                 wyżej
A-Z              skok do gier na tę
                 literę
0-9              gry na cyfrę

Zamiast strzałek działa joystick.
Lewo na pierwszej stronie cofa do
poprzedniej listy.
Zatrzymaj się na grze, a obok listy
pojawi się zdjęcie z gry."""),
    ("Szukanie gry", """
F2               szukaj gry
Backspace        kasuje literę
Strzałki         wybór z wyników
Enter lub fire   uruchamia grę
F3               dodaj do ulubionych
Esc              powrót do listy
F2 ponownie      nowe szukanie

Wpisz tytuł albo jego część, bez
polskich liter. Lista zmienia się
w trakcie pisania.

Można podać kilka fragmentów po
spacji, w dowolnej kolejności,
np.: isl mon"""),
    ("Ulubione i uruchamianie gier", """
Spacja lub F3    dodaje grę do listy
                 Ulubione, a drugi
                 raz ją usuwa
\x03                ulubiona gra

Po wybraniu gry Amiga uruchamia się
od nowa i wczytuje grę z dyskietki.
To trwa tyle, co na prawdziwej
Amidze, więc trzeba chwilę poczekać.

Amiga+F8         powrót do menu,
                 także w trakcie gry

Uwaga: Amiga+F8 przerywa grę. Stan
gry, którego nie zapisano, przepada."""),
    ("Zmiana dyskietki i ustawienia", """
Amiga+F9         lista dyskietek

Gdy gra prosi o kolejną dyskietkę:
1. naciśnij Amiga+F9
2. wejdź do folderu z literą gry
3. wejdź do folderu gry
4. wybierz dyskietkę: A to pierwsza,
   B druga, C trzecia itd.

Amiga+F10        ustawienia: pad,
                 joystick, procesor

Gra nie działa? Naciśnij Amiga+F4:
stacja 100% i restart. Amiga+F5 to
znów 200%. Albo druga Amiga."""),
    ("Zapis gry", """
Trzymaj klawisz Amiga i naciśnij F:
Amiga+F6         zapisz stan gry
Amiga+F7         wczytaj zapis

Gra z zapisem ma w menu znak \x01.
Zaznacz ją i naciśnij Amiga+F7:
zapis wczyta się od razu. Wszystkie
są na liście Zapisane gry.

Każda gra ma jeden zapis, osobny dla
Amigi 500 i 1200. Nowy zapis
zastępuje poprzedni.

Bez zapisu Amiga+F7 zaczyna od nowa.
Zapisuj, gdy stacja nie pracuje."""),
)

PL = {
    # --- menu on the Amiga
    "Shooters": "Strzelanki", "Platform games": "Platformowe", "Adventures": "Przygodowe", "RPG": "RPG", "Sports": "Sportowe",
    "Racing": "Wyścigi", "Strategy": "Strategiczne", "Puzzle games": "Logiczne", "Fighting": "Bijatyki", "Simulators": "Symulatory",
    "Arcade": "Zręcznościowe", "Cards and board games": "Karciane i planszowe", "Educational and quizzes": "Edukacyjne i quizy",
    "Other": "Inne", "Cards, board, quiz, learning": "Karty, plansze, quizy, nauka", "both": "obie",
    "# genre | title in the menu | amiga (A500, A1200 or both) | file": "# gatunek | tytuł w menu | amiga (A500, A1200 albo obie) | plik",
    "# You can change the first three columns. Then run menu.py again (Refresh menu.bat)":
        "# Możesz zmieniać trzy pierwsze kolumny. Potem uruchom ponownie menu.py (Refresh menu.bat)",
    "Enter:play F3:\x03 Bksp:delete Esc:back": "Enter:graj F3:\x03 Backspace:kasuj Esc:wróć",
    "Type the title or a part of it": "Wpisz tytuł lub jego część", "No such game": "Nie ma takiej gry",
    "         Games found:": "          Znaleziono:", "Starting the game...": "Uruchamiam grę...",
    "No connection (F0:???? EF:????)": "Brak połączenia (F0:???? EF:????)", "Disk error (L:0000 D:0000)": "Błąd dyskietki (L:0000 D:0000)",
    "No saved games. In a game: Amiga+F6": "Brak zapisów. W grze: Amiga+F6", "No favourites. Add a game: Space": "Brak ulubionych. Dodaj grę: Spacja",
    "The list of favourites is full": "Lista ulubionych jest pełna", "Favourites were not saved": "Nie zapisano ulubionych",
    "Saved: Amiga+F7": "Zapis: Amiga+F7", "No picture": "Brak podglądu", "  USER MANUAL": "  INSTRUKCJA OBSŁUGI", "◄ ►: other pages": "◄ ►: następna strona",
    "Esc, Enter or F1: back to the menu": "Esc, Enter lub F1: powrót do menu", "Choose a list": "Wybierz listę", "Favourites": "Ulubione",
    "Saved games": "Zapisane gry", "Search:": "Szukaj:", "Alphabetical (A-Z)": "Alfabetycznie (A-Z)", "  GAME LIST": "  LISTA GIER",
    "F2:search Enter:OK Space:\x03 Esc:back": "F2:szukaj Enter:OK Spacja:\x03 Esc:wróć", "F1:help  Amiga+ F9:disks F10:options": "F1:pomoc  Amiga+ F9:dyski F10:opcje",
    "Press Amiga+F8: game menu": "Naciśnij Amiga+F8: menu gier",
    "Too many games for one menu disk.": "Za dużo gier na jedną dyskietkę z menu.", "Folder with the games:": "Folder z grami:",
    "SKIPPED (not plain ASCII, or name too long):": "POMINIĘTO (nietypowe litery albo za długa nazwa):",
    "{machine}: no games, no menu was made": "{machine}: brak gier, menu nie powstało", "{machine}: {n} games": "{machine}, liczba gier: {n}",
    "WARNING: {title}: missing disk {disks}": "UWAGA: {title}: brakuje dyskietki {disks}",
    "WARNING: picture not found:": "UWAGA: nie ma zdjęcia:", "Pictures: {have} of {all} games, new: {new}": "Zdjęcia: {have} z {all} gier, nowe: {new}",
    # --- sorting
    "This is not a valid ZIP file.": "To nie jest prawidłowy plik ZIP.", "This ZIP is not the THEA1200 WHDLoad package.": "Ten ZIP to nie jest pakiet THEA1200 WHDLoad.",
    "The ZIP contains unsafe file names.": "Ten ZIP zawiera niebezpieczne nazwy plików.",
    "This ZIP is too big to be the THEA1200 WHDLoad package.": "Ten ZIP jest za duży jak na pakiet THEA1200 WHDLoad.",
    "Looking at the games on the stick": "Przeglądam gry na pendrivie", "Choose a folder outside of the stick's ADF folder.": "Wybierz folder poza folderem ADF na pendrivie.",
    "{file}: no disk images inside": "{file}: nie ma w środku obrazów dyskietek", "{file}: cannot be unpacked ({error})": "{file}: nie da się rozpakować ({error})",
    "{file}: cannot be read ({error})": "{file}: nie da się odczytać ({error})", "{file}: incomplete disk image": "{file}: niepełny obraz dyskietki",
    "{file}: blank disk": "{file}: pusta dyskietka", "{file}: duplicate": "{file}: powtórka", "{file}: {n} disks kept together as one game": "{file}: {n} dyskietki razem, jako jedna gra",
    "Kept as separate games: {names}": "Zostają osobnymi grami: {names}", "{file}: the name has no usable characters": "{file}: w nazwie nie ma liter ani cyfr",
    "{game}: missing disk {disks}": "{game}: brakuje dyskietki {disks}", "{game}: only disk {disk} found": "{game}: jest tylko dyskietka {disk}",
    "Not enough free space: {n} MB needed.": "Za mało wolnego miejsca: potrzeba {n} MB.", "There is nothing to undo.": "Nie ma czego cofnąć.",
    "Undo": "Cofanie", "The undo file is damaged.": "Plik z listą zmian jest uszkodzony.", "{file}: not found": "{file}: nie znaleziono",
    "{file}: its old place is taken": "{file}: jego stare miejsce jest zajęte", "{file}: changed since, not removed": "{file}: zmieniony później, nie usunięto",
    "Getting the list of pictures": "Pobieram listę zdjęć", "Pictures": "Zdjęcia",
    "The list of pictures could not be downloaded. Check the internet connection.": "Nie udało się pobrać listy zdjęć. Sprawdź połączenie z internetem.",
    "The pictures could not be downloaded. Check the internet connection.": "Nie udało się pobrać zdjęć. Sprawdź połączenie z internetem.",
    "There is no folder {folder}": "Nie ma folderu {folder}", "Stick:": "Pendrive:", "Nothing was changed.": "Niczego nie zmieniono.",
    "Sort the games like this? [y/N] ": "Ułożyć gry w ten sposób? [t/N] ",
    "Download pictures of the games from the internet (GitHub, libretro-thumbnails)? [y/N] ": "Pobrać zdjęcia gier z internetu (GitHub, libretro-thumbnails)? [t/N] ",
    "Pictures downloaded: {new}. Games with a picture: {have} of {all}": "Pobrane zdjęcia: {new}. Gry ze zdjęciem: {have} z {all}",
    "Games to sort: {games} ({disks} disks). Already in place: {sorted} disks.": "Gry do ułożenia: {games} (dyskietki: {disks}). Już na miejscu: {sorted}.",
    "Duplicates: {dupes}. Problems: {bad}.": "Powtórki: {dupes}. Problemy: {bad}.", "Please check:": "Sprawdź:", "Problems:": "Problemy:",
    # --- updating
    "Other versions of disks on the stick: {n}": "Inne wersje dyskietek z pendrive'a: {n}", "they replace the old ones": "zastąpią stare", "both are kept": "zostaną obie",
    "The menu on the stick is newer ({stick}) than this program ({program}).": "Menu na pendrivie jest nowsze ({stick}) niż ten program ({program}).",
    "Menu {stick} is on this stick, this program has version {program}.": "Na tym pendrivie jest menu {stick}, a ten program ma wersję {program}.",
    "The stick has a newer menu": "Na pendrivie jest nowsze menu", "The menu on the stick can be updated": "Można zaktualizować menu na pendrivie",
    "On the stick: version {v}": "Na pendrivie: wersja {v}", "This program: version {v}": "Ten program: wersja {v}",
    "Nothing was changed on it. Please download": "Niczego na nim nie zmieniono. Pobierz nowszy", "the newer Insert Disk and use that one.": "program Insert Disk i użyj właśnie jego.",
    "These stay as they are: games, favourites, saved": "Bez zmian zostają: gry, ulubione, zapisy gier,", "games, pictures and the drive speed.": "zdjęcia i szybkość stacji.",
    "If you changed a settings file (.cfg) or genres.txt,": "Jeśli zmieniono pliki .cfg albo genres.txt,", "your version is kept next to it as .old.": "tamta wersja zostanie obok jako .old.",
    "The menu will change its language to: {language}": "Menu zmieni język na: {language}", "You can add games after the update.": "Po aktualizacji możesz dodać gry.",
    "Update": "Aktualizuj", "The menu now has version {v}": "Menu ma teraz wersję {v}", "Stopped. Press Update to finish it.": "Przerwane. Naciśnij Aktualizuj, aby dokończyć.",
    "Other versions of games on the stick": "Inne wersje gier z pendrive'a", "Same name, other contents. Disks: {n}": "Ta sama nazwa, inna zawartość. Dyskietki: {n}",
    "Keep both": "Zostaw obie", "Replace old": "Zastąp stare", "Replace old: the game stays in favourites, the old": "Zastąp stare: gra zostaje w ulubionych, a stara",
    "disk goes to the folder Set aside. You can undo it.": "dyskietka trafia do Set aside. Można to cofnąć.",
    "Careful: a disk also differs if a game saved to it.": "Uwaga: dyskietka różni się też po zapisie z gry.", "Old saved states may not fit a new version.": "Stare zapisy stanu mogą nie pasować do nowej.",
    "This stick has the older Polish menu. Update it with the Windows program Insert Disk.": "Na tym pendrivie jest starsze polskie menu. Zaktualizuj je programem Insert Disk dla Windows.",
    "The older Polish menu is on this stick. Press Next to update it.": "Na tym pendrivie jest starsze polskie menu. Naciśnij Dalej, aby je zaktualizować.",
    "The older Polish menu is on this stick": "Na pendrivie jest starsze polskie menu", "This program changes it into version {v}.": "Program zamieni je na wersję {v}.",
    "Games, genres, pictures, favourites, saved games and": "Przejdą: gry, gatunki, zdjęcia, ulubione, zapisy gier", "the drive speed are taken over.": "i prędkość stacji.",
    "The old folders Ulubione and Zapisy stay as a copy.": "Stare foldery Ulubione i Zapisy zostaną jako kopia.", "Other old files go to the folder Set aside.": "Inne stare pliki trafią do folderu Set aside.",
    "Updating the older menu": "Aktualizuję starsze menu",
    "Saved games: {saves}, favourites: {favourites}": "Zapisy gier: {saves}, ulubione: {favourites}",
    # --- formatting
    "This drive must not be formatted.": "Tego dysku nie wolno formatować.", "Only removable USB sticks can be formatted here.": "Można tu formatować tylko pendrive'y.",
    "Choose FAT32 or exFAT.": "Wybierz FAT32 albo exFAT.", "This stick is bigger than 32 GB: use exFAT.": "Ten pendrive ma ponad 32 GB: wybierz exFAT.",
    "The stick has been changed or removed. Nothing was formatted. Choose it again.": "Pendrive został zmieniony albo wyjęty. Niczego nie sformatowano. Wybierz go ponownie.",
    "Windows could not format the stick.": "Windows nie mógł sformatować pendrive'a.",
    "Windows did not format the stick. Close programs that use it and check that it is not write-protected, or press Windows format.":
        "Windows nie sformatował pendrive'a. Zamknij programy, które go używają, i sprawdź, czy nie ma blokady zapisu, albo naciśnij Format Windows.",
    # --- the Windows program (one text = one line of the window)
    "Stick": "Pendrive", "Games": "Gry", "Options": "Opcje", "Ready": "Gotowe", "Sound: on": "Dźwięk: tak", "Sound: off": "Dźwięk: nie",
    "Back to the Amiga days": "Powrót do czasów Amigi",
    "Remember? You put in a disk, heard the drive": "Pamiętasz? Wkładało się dyskietkę, stacja stukała", "and waited for the game to load.": "i czekało się, aż gra się wczyta.",
    "This program prepares a USB stick, so that your": "Ten program przygotuje pendrive, z którym THEA1200", "THEA1200 plays your own games the same way.": "zagra w Twoje gry tak samo jak dawniej.",
    "Nothing on the console is changed.": "Na konsoli niczego nie zmieniamy.", "Start": "Start", "Unofficial hobby project by GuMa. Version {v}": "Nieoficjalny projekt hobbystyczny, GuMa. Wersja {v}",
    "Which USB stick is for the THEA1200?": "Który pendrive jest dla THEA1200?", "{n} GB free": "{n} GB wolne",
    "No USB stick found. Plug it in and press Look again.": "Nie ma pendrive'a. Włóż go i naciśnij Szukaj.",
    "The stick must be formatted as exFAT or FAT32.": "Pendrive musi mieć format exFAT albo FAT32.", "Its contents stay as they are, unless you format it.": "Zawartość zostaje, chyba że go sformatujesz.",
    "Look again": "Szukaj", "Other folder": "Inny folder", "Format...": "Formatuj...", "Next": "Dalej", "Back": "Wstecz", "this stick": "tego pendrive'a", "not formatted": "bez formatu",
    "The console cannot read {fs}. It has to be formatted as exFAT or FAT32.": "Konsola nie odczyta {fs}. Potrzebny jest format exFAT albo FAT32.",
    "This stick has a GPT partition table. The console may not see it; an MBR one is needed.": "Ten pendrive ma tablicę partycji GPT. Konsola może go nie zobaczyć, bo potrzebuje MBR.",
    "(cannot be read)": "(nie da się odczytać)",
    "This stick holds the older Polish edition with its favourites and saves. Update it instead of formatting.": "Na tym pendrivie jest starsza polska wersja z ulubionymi i zapisami. Zamiast formatować, zaktualizuj ją.",
    "Format the stick": "Formatowanie pendrive'a", "Drive {drive} {label}{size}": "Dysk {drive} {label}{size}", "(no name)": "(bez nazwy)",
    "Formatting ERASES EVERYTHING on it. No undo.": "Formatowanie KASUJE WSZYSTKO, bez cofania.", "Now on the stick: {n} files and folders:": "Teraz na pendrivie (pliki i foldery: {n}):",
    "The stick looks empty.": "Pendrive wygląda na pusty.", "up to 32 GB": "do 32 GB", "any size": "każdy rozmiar", "yes": "tak",
    "To go on, type the word FORMAT:": "Aby zacząć, wpisz słowo FORMAT:", "Windows format": "Format Windows", "Format now": "Formatuj teraz",
    "The stick is formatted as {fs}.": "Pendrive ma teraz format {fs}.", "Press Next.": "Naciśnij Dalej.", "Formatting the stick": "Formatuję pendrive",
    "The stick, or a folder to try things out": "Pendrive albo folder na próbę", "Chosen: {folder}": "Wybrano: {folder}",
    "This folder holds other files. Choose an empty folder or your THEA1200 stick.": "W tym folderze są inne pliki. Wybierz pusty folder albo pendrive do THEA1200.",
    "Copying the menu files": "Kopiuję pliki menu", "Your games": "Twoje gry",
    "Choose the folder with new disk images (ADF, ZIP).": "Wskaż folder z nowymi dyskietkami (ADF, ZIP).", "They are copied and sorted from A to Z;": "Program skopiuje je i ułoży od A do Z,",
    "the disks of one game are put together.": "a dyskietki jednej gry połączy razem.", "Your folder itself is not changed.": "Twój folder się nie zmieni.",
    "Are the games already in the ADF folder of the stick?": "Gry są już w folderze ADF na pendrivie?", "Then press Use the stick.": "Naciśnij Użyj pendrive'a.",
    "You will see the plan before anything is moved.": "Przed zmianami zobaczysz cały plan.", "Choose folder": "Wybierz folder", "Use the stick": "Użyj pendrive'a",
    "Undo last sorting": "Cofnij układanie", "Undo sorting": "Cofnij układanie", "Folder with your games": "Folder z Twoimi grami", "Looking at your games": "Przeglądam Twoje gry", "Games:": "Gry:",
    "New games: {games} ({disks} disks). In place: {sorted} disks.": "Nowe gry: {games} (dyskietki: {disks}). Ułożone: {sorted}.",
    "Duplicates: {dupes}. Problems: {bad}. Nothing is deleted.": "Powtórki: {dupes}. Problemy: {bad}. Nic nie kasuję.",
    "No new games. The menu can still be refreshed.": "Nie ma nowych gier. Menu można odświeżyć.",
    "Pictures of the games": "Zdjęcia z gier", "From GitHub (libretro-thumbnails), only for the games": "Z GitHuba (libretro-thumbnails), tylko dla gier,",
    "you have. Titles are compared on this computer.": "które masz. Tytuły porównuje ten komputer.", "Download pictures": "Pobierz zdjęcia", "No pictures": "Bez zdjęć",
    "Disk drive": "Stacja dyskietek", "As in 1990: like a real Amiga. Faster: twice that.": "Jak w 1990: prawdziwa Amiga. Szybciej: dwa razy.", "As in 1990": "Jak w 1990", "Faster": "Szybciej",
    "Kickstart files": "Pliki Kickstart", "Already on the stick": "Są już na pendrivie", "The console copies them at the first start. Or get": "Konsola skopiuje je przy pierwszym starcie.",
    "them now, with the package from Retro Games:": "Możesz też wziąć je teraz z pakietu Retro Games:", "Get the package": "Pobierz pakiet",
    "Do not remove the stick until the program is ready.": "Nie wyjmuj pendrive'a, dopóki program nie skończy.", "Insert disk!": "Włóż dyskietkę!",
    "The THEA1200 WHDLoad package (optional)": "Pakiet THEA1200 WHDLoad (nieobowiązkowy)", "It holds the Kickstart files, and with it the console": "Zawiera pliki Kickstart, a konsola uruchomi z nim",
    "can also play WHDLoad games (.lha).": "także gry WHDLoad (.lha).", "1. Open the web page and press Download there.": "1. Otwórz stronę i naciśnij tam Download.",
    "2. Come back, press Choose ZIP and pick that file.": "2. Wróć, naciśnij Wskaż ZIP i wybierz ten plik.", "   This program unpacks it for you.": "   Program sam go rozpakuje.",
    "Kickstart for {amiga}": "Kickstart dla {amiga}", "Open web page": "Otwórz stronę", "Choose ZIP": "Wskaż ZIP", "Done": "Gotowe",
    "No luck? Go back: the console has these files, too.": "Nie działa? Wróć: konsola też ma te pliki.", "Unpacking the package": "Rozpakowuję pakiet", "THEA1200 WHDLoad package": "Pakiet THEA1200 WHDLoad",
    "ZIP file": "Plik ZIP", "Sorting the games": "Układam gry", "Getting the pictures": "Pobieram zdjęcia", "Building the menu": "Buduję menu",
    "This can take a few minutes with many pictures": "Przy wielu zdjęciach potrwa to kilka minut", "Pictures: {have} of {all} games": "Zdjęcia: {have} z {all} gier",
    "READY": "GOTOWE", "Your disk is ready!": "Dyskietka gotowa!", "1. Eject the stick and put it in the THEA1200.": "1. Wysuń pendrive i włóż go do THEA1200.",
    "2. Media Access, A, choose Amiga 500, A, then HOME.": "2. Media Access, A, wybierz Amiga 500, A i HOME.", "3. On the insert-disk screen press Amiga+F8.": "3. Na ekranie z dyskietką naciśnij Amiga+F8.",
    "The first start takes a little longer: the console": "Pierwszy start trwa trochę dłużej: konsola", "copies its own Kickstart files to the stick.": "kopiuje swoje pliki Kickstart na pendrive.",
    "Dim the lights, pick a game and enjoy the wait.": "Zgaś światło, wybierz grę i ciesz się czekaniem.", "Add games": "Dodaj gry", "Close": "Zamknij",
    "The files are back in their old places.": "Pliki wróciły na stare miejsca.", "Undone, except for {n} files: {first}": "Cofnięte, oprócz plików ({n}): {first}",
    "Undoing the last sorting": "Cofam ostatnie układanie", "Track {n}/79": "Ścieżka {n}/79", "{done} of {total}": "{done} z {total}", "Stop": "Przerwij", "Stopping": "Przerywam",
    "Software Failure": "Błąd programu", "Nothing is lost: sorting can be undone at any time,": "Nic nie przepadło: układanie można zawsze cofnąć",
    "or you can start this step again.": "albo zacząć ten krok jeszcze raz.", "OK": "OK",
    "No access to a file. Is it open in another program, or is the stick write-protected? {file}": "Brak dostępu do pliku. Może jest otwarty w innym programie albo pendrive ma blokadę zapisu? {file}",
    "The stick or a file could not be read or written: {error} {file}": "Nie udało się odczytać albo zapisać pendrive'a lub pliku: {error} {file}",
    "Unexpected error: {error}": "Nieoczekiwany błąd: {error}", "Stopped. What was sorted so far can be undone.": "Przerwane. To, co już ułożono, można cofnąć.",
}
BACK = {v: k for k, v in PL.items() if "{" not in k}
