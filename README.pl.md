# Insert Disk

[English version](README.md)

**Nostalgiczne menu gier dla THEA1200.**

Pamiętasz? Wkładało się dyskietkę, stacja stukała i czekało się, aż gra się wczyta. Insert Disk przywraca to na konsoli **THEA1200** firmy Retro Games: oryginalny ekran Kickstartu z dyskietką, dźwięk stacji i gry wczytywane z dyskietek. Do tego dochodzi menu, żeby gier nie trzeba było szukać.

Wybierasz „Amiga 500” albo „Amiga 1200”, widzisz ekran z dyskietką, naciskasz **Amiga+F8** i wybierasz grę z listy. Menu to prawdziwy program na procesor 68000. Działa na emulowanej Amidze, prosto z pendrive'a, na fabrycznym oprogramowaniu. Na konsoli niczego nie zmienia.

Projekt nie zawiera gier ani plików Kickstart.

> Nieoficjalny projekt hobbystyczny. Nie jest związany z Retro Games Ltd ani z właścicielami nazwy Amiga i nie ma ich poparcia.

## Zrzuty ekranu

Program dla Windows, który przygotowuje pendrive:

| Start i wybór języka | Plan przed układaniem | Opcje |
|---|---|---|
| ![Start i wybór języka](docs/start-pl.png) | ![Plan przed układaniem](docs/plan-pl.png) | ![Opcje](docs/options-pl.png) |

Menu na Amidze:

| Listy i gatunki | Gry ze zdjęciami | Wyszukiwarka i ulubione |
|---|---|---|
| ![Listy i gatunki](docs/menu-pl.png) | ![Gry ze zdjęciami](docs/list-pl.png) | ![Wyszukiwarka i ulubione](docs/search-pl.png) |

Gry i obrazki na zrzutach są zmyślone.

## Co potrafi

- Pokazuje wszystkie gry z folderu `ADF` według gatunków i alfabetycznie. Gra na kilku dyskietkach to jedna pozycja
- Szuka po dowolnym fragmencie tytułu (F2)
- Ma listę ulubionych
- Przechowuje jeden zapis na grę, osobny dla Amigi 500 i Amigi 1200
- Może pokazywać zdjęcia z gier obok listy
- Ma wbudowaną instrukcję (F1)
- Zachowuje oryginalny ekran z dyskietką z Kickstartu 1.3 albo 3.1, z małą podpowiedzią „Naciśnij Amiga+F8: menu gier”
- Działa po polsku i po angielsku

## Czego potrzebujesz

- THEA1200 z oprogramowaniem 1.0.3 lub nowszym (projekt powstał i był sprawdzany na 1.0.5)
- Pendrive'a w formacie exFAT lub FAT32 (sprawdzony był FAT32)
- Własnych obrazów dyskietek. Menu pokazuje pliki `.adf`, `.adz`, `.dms` i `.ipf`, ale sprawdzone są tylko `.adf`

## Instalacja w Windows

Pobierz `Insert Disk.exe` z działu Releases i uruchom. Na komputerze niczego nie instaluje. Na pierwszym ekranie wybierz **Polski** albo **English**: w tym języku będzie program i menu na Amidze. Potem program prowadzi przez trzy kroki:

1. **Pendrive.** Wybierz pendrive. Jego zawartość zostaje. Jeśli chcesz, program sformatuje go jako FAT32 (do 32 GB) albo exFAT. **Formatowanie kasuje wszystko z pendrive'a**, dlatego program pokazuje, co na nim jest, i prosi o wpisanie słowa FORMAT. Formatuje tylko pendrive'y, nigdy dyski stałe.
2. **Gry.** Wskaż folder z grami. Zanim cokolwiek się zmieni, zobaczysz cały plan.
3. **Opcje.** Zdjęcia z internetu, prędkość stacji (jak w 1990 albo dwa razy szybciej) i, jeśli chcesz, pliki Kickstart z oficjalnego pakietu.

Niczego więcej nie trzeba pobierać: przy pierwszym uruchomieniu konsola sama kopiuje swoje pliki Kickstart na pendrive. Jeśli wolisz mieć je od razu, wybierz w opcjach „Pobierz pakiet”. Program otworzy stronę Retro Games i rozpakuje pobrany stamtąd plik ZIP.

**Dodawanie gier.** Uruchom program jeszcze raz i wskaż folder z nowymi grami. Gry, które są już na pendrivie, zostaną pominięte. Jeśli dyskietka nazywa się tak samo, ale ma inną zawartość, na przykład jest nowszą wersją, możesz zostawić obie albo zastąpić starą. Stara trafia do folderu `Set aside/Replaced` i można to cofnąć. Dyskietka różni się też wtedy, gdy gra coś na niej zapisała, dlatego domyślnie zostają obie.

**Aktualizacja menu.** Uruchom nowy program, wybierz pendrive i naciśnij „Dalej”. Jeśli menu na pendrivie jest starsze, program zaproponuje aktualizację. Gry, ulubione, zapisy, zdjęcia i prędkość stacji zostaną. Pendrive z nowszym menu nie zostanie zmieniony. Co nowego: [lista zmian](CHANGELOG.md).

**Zmiana języka.** Wybierz język na pierwszym ekranie, potem pendrive i „Użyj pendrive'a”.

**„System Windows ochronił ten komputer”.** Program nie ma płatnego podpisu cyfrowego, więc Windows może pokazać taki komunikat, a niektóre antywirusy mogą być podejrzliwe. Możesz porównać plik z sumą SHA-256 podaną w dziale Releases, zbudować program samodzielnie (opis niżej) albo użyć skryptów.

## Instalacja skryptami (każdy system)

Potrzebny jest [Python](https://www.python.org/downloads/) 3.9 lub nowszy, a do zdjęć także `pip install pillow`. Skrypty były sprawdzane w Windows.

1. Skopiuj zawartość folderu `usb-stick` z tego projektu do głównego katalogu pendrive'a.
2. Wrzuć gry do folderu `ADF` na pendrivie, w dowolnym układzie.
3. Uruchom:

   ```
   python Menu/setup_games.py E:\ --lang pl
   ```

   Zamiast `E:\` podaj literę albo folder swojego pendrive'a. Skrypt pokaże plan, zapyta o zgodę, ułoży gry, zaproponuje pobranie zdjęć i zbuduje menu. Utworzy też folder `THEA1200`, którego potrzebuje konsola. Język wystarczy podać raz. Później można uruchamiać `Menu/Setup games.bat`.

W konsoli zostaw tylko ten jeden pendrive, bo wpisy zakładają, że jest pierwszym dyskiem USB.

**Powtórz krok 3 po każdym dodaniu lub usunięciu gier.**

## Uruchamianie

1. W karuzeli wybierz **Media Access** i naciśnij **A**.
2. Wybierz „Amiga 500 - menu gier Amiga+F8” albo „Amiga 1200 - menu gier Amiga+F8”, naciśnij **A**, a potem **HOME**.
3. Na ekranie z dyskietką naciśnij **Amiga+F8**.

Większość starszych gier powstała dla Amigi 500, więc zacznij od niej. Jeśli gra nie działa, spróbuj drugiej Amigi.

Jeśli obraz nie wypełnia ekranu, naciśnij na padzie **HOME + Y** i wybierz pełny ekran.

## Klawisze

Przytrzymaj klawisz **Amiga** i naciśnij klawisz funkcyjny. Same klawisze funkcyjne trafiają do gry.

| Klawisze | Działanie |
|---|---|
| Amiga+F8 | menu gier. Przerywa uruchomioną grę |
| Amiga+F9 | lista dyskietek, do zmiany dyskietki w trakcie gry |
| Amiga+F10 | ustawienia emulatora: pad, joystick, procesor |
| Amiga+F6 | zapis stanu gry |
| Amiga+F7 | wczytanie zapisu |
| Amiga+F4 | stacja 100% i restart, dla gier, które nie działają przy 200% |
| Amiga+F5 | stacja 200% (tak jest domyślnie) |

W menu:

| Klawisze | Działanie |
|---|---|
| Strzałki lub joystick | ruch po liście; lewo i prawo zmienia stronę |
| Enter lub fire | otwiera listę albo uruchamia grę |
| Esc | powrót |
| Spacja lub F3 | dodaje do ulubionych albo usuwa (w wyszukiwarce tylko F3) |
| F2 | szukanie |
| A-Z, 0-9 | skok do litery albo do gier na cyfrę |
| F1 | instrukcja |

## Skąd legalnie wziąć gry

- **Własne dyskietki.** Ze stacją dyskietek i przejściówką, taką jak [Greaseweazle](https://github.com/keirf/greaseweazle), odczytasz stare dyskietki z Amigi na komputerze i zapiszesz je jako `.adf`.
- **[Aminet](https://aminet.net/)**, wielkie archiwum Amigi, ma dużo darmowych gier. Większość jest spakowana w `.lha` na twardy dysk, więc szukaj tych, które są obrazem dyskietki.
- **Nowe gry.** Ludzie wciąż piszą gry na Amigę. Wielu autorów udostępnia je na [itch.io](https://itch.io/games/tag-amiga), za darmo albo za niewielką opłatą, często jako `.adf`.

Stara gra, której nikt już nie sprzedaje, nie staje się przez to darmowa. W razie wątpliwości poszukaj informacji od autora lub wydawcy.

## Jak układane są gry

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

- Każda litera ma swój folder, a cyfry mają `0-9`. Gra na kilku dyskietkach dostaje własny folder, a jej dyskietki nazywają się `A`, `B`, `C`...
- Program rozpoznaje dyskietki po nazwach takich jak `(Disk 1 of 2)`, `Disk1` albo `A`, `B`. Dodatkowa dyskietka, na przykład `Gra (Wydawca) save`, trafia do swojej gry. Pliki ZIP są rozpakowywane.
- Układanie było sprawdzane na dużych kolekcjach z dwoma sposobami nazywania plików:
  - `Tytuł (Wydawca) A.adf`, `Tytuł (Wydawca) B.adf`
  - `Tytuł (Rok)(Wydawca)(Disk 1 of 2)[uwagi].adf`, jak w TOSEC
- `Turrican1` i `Turrican2` to mogą być dwie gry albo dwie dyskietki. Takie pliki zostają osobnymi grami i trafiają na listę „Sprawdź”.
- **Nic nie jest kasowane.** Powtórki oraz uszkodzone i puste obrazy z folderu `ADF` trafiają do `Set aside`. Pliki z innego folderu są tylko kopiowane.
- **Układanie można cofnąć**, także po przerwaniu: przyciskiem w programie albo poleceniem `python Menu/setup_games.py E:\ --undo`.
- Gry już ułożone zostają na miejscu.
- Nazwy są zamieniane na zwykłe litery, bez polskich znaków.

**Nie zmieniaj nazwy ani miejsca gry, która ma zapis albo jest w ulubionych.** Zapisy, ulubione i zdjęcia są powiązane z jej położeniem.

## Gatunki i tytuły

Pierwsze uruchomienie tworzy plik `Menu/games.txt`, z jednym wierszem na grę:

```
gatunek | tytuł w menu | amiga (A500, A1200 albo obie) | plik
```

Trzy pierwsze kolumny możesz zmieniać. Potem uruchom ponownie `menu.py`, a Twoje zmiany zostaną. Domyślne gatunki pochodzą z pliku `Menu/genres.txt` i zależą od początku nazwy pliku. Nieznane gry trafiają do „Inne”.

## Zdjęcia z gier (dla chętnych)

Program może pobrać zdjęcia z kolekcji [libretro-thumbnails](https://github.com/libretro-thumbnails/Commodore_-_Amiga) na GitHubie. Kolekcja nie ma podanej licencji, dlatego zdjęć nie ma w tym projekcie. Pobierane są tylko zdjęcia do Twoich gier, a tytuły porównuje Twój komputer. Nie każda gra ma zdjęcie, a czasem może trafić się niewłaściwe.

- W pliku `Menu/pictures.txt` widać, które zdjęcie należy do której gry. Można to tam poprawić.
- Możesz też dodać własne pliki PNG do folderu `Game pictures`, nazwane tak jak gra, na przykład `Another World.png`.

## Pliki

| Plik w `Menu` | Do czego służy |
|---|---|
| `menu.py` | tworzy dyskietki z menu `ADF/menu-a500.adf` i `ADF/menu-a1200.adf` oraz te same programy jako pliki `.prg`, do szybkiego wczytywania |
| `pictures.py` | przerabia zdjęcia na potrzeby menu (używa go `menu.py`) |
| `setup_games.py` | układa gry, pobiera zdjęcia i buduje menu; `--replace` zastępuje stare dyskietki nowymi wersjami, `--undo` cofa układanie, `--lang` zmienia język |
| `hintdisk.py` | tworzy dwie dyskietki, które dodają podpowiedź na ekranie z dyskietką |
| `texts.py` | wszystkie teksty po angielsku i po polsku |
| `font.txt` | czcionka menu zapisana jako tekst, narysowana dla tego projektu |
| `genres.txt` | domyślne gatunki |

W trakcie używania na pendrivie powstają: `Favourites` (ulubione), `Saves` (zapisy), `Set aside` (odłożone pliki), `Menu/games.txt`, `Menu/language.txt`, `Menu/undo.jsonl`, a przy zdjęciach także `Game pictures`, `Menu/pictures.txt` i `ADF/previews.dat`.

Program dla Windows to `app/insert_disk.py`. Używa tych samych plików. Żeby go zbudować, wpisz `pip install pillow pyinstaller`, a potem `python app/build.py`.

## Jak to działa

- Każdy wpis to plik `.cfg` i plik `.adf` o tej samej nazwie. Dzięki temu widać go w Media Access.
- Menu to program na procesor 68000, tworzony przez mały asembler w pliku `menu.py`. Krótki program z dyskietki wczytuje je prosto z pendrive'a. Jeśli to się nie uda, używa wolniejszej kopii z dyskietki.
- Żeby uruchomić grę, menu prosi emulator o włożenie obrazu dyskietki do DF0 i restartuje Amigę. Emulator konsoli różni się tu od publicznego kodu Amiberry: używa wywołania 127 z blokadą AmigaDOS, tak samo jak fabryczny System Manager.
- Podpowiedź na ekranie dodaje sektor startowy dyskietki. Wywołuje procedurę Kickstartu, która rysuje ekran, dopisuje tekst i wraca tak, jakby dyskietka nie była startowa. Plik Kickstart zostaje bez zmian.
- Amiga+F6 zapisuje plik `Saves/current-A500.uss` (albo `-A1200`). Przy następnym starcie menu rozpoznaje grę i zmienia nazwę pliku.

## Folder THEA1200 i gry WHDLoad

Konsola otwiera Media Access tylko wtedy, gdy na pendrivie jest folder `THEA1200` o określonym układzie. Insert Disk tworzy go z małymi plikami zastępczymi. Konsola sama kopiuje tam potem swoje pliki Kickstart. W projekcie ich nie ma.

To wystarcza do obrazów dyskietek. Jeśli chcesz uruchamiać też gry WHDLoad (`.lha`), rozpakuj oficjalny [pakiet THEA1200 WHDLoad](https://retrogames.biz/links/thea1200/whdload) do głównego katalogu pendrive'a i pozwól mu zastąpić pliki w `THEA1200`. Możesz też użyć przycisku „Pobierz pakiet” w programie dla Windows. Jeśli pakiet już jest na pendrivie, Insert Disk go nie rusza.

## Gdy coś nie działa

| Problem | Co zrobić |
|---|---|
| Konsola nie widzi pendrive'a | potrzebuje formatu FAT32 lub exFAT i tablicy partycji MBR. Program ostrzega o tablicy GPT, ale jej nie zmienia |
| Czarny ekran albo powrót do karuzeli | zostaw tylko jeden pendrive. Po pierwszym uruchomieniu w `THEA1200/Kickstarts` powinny być pliki `kick34005.A500` i `kick40068.A1200` |
| Amiga+F8 nie pokazuje menu | uruchom ponownie Insert Disk albo `setup_games.py` i sprawdź, czy są pliki `ADF/menu-a500.adf` i `ADF/menu-a1200.adf` |
| „Błąd dyskietki” | plik zmienił nazwę albo zniknął po zbudowaniu menu: uruchom ponownie Insert Disk albo `setup_games.py` |
| Gra się nie wczytuje | naciśnij Amiga+F4 albo spróbuj drugiej Amigi |
| Nie widać nowych gier | uruchom ponownie Insert Disk albo `setup_games.py` |
| Zapisu nie widać w menu | po zapisaniu wróć do menu klawiszami Amiga+F8 |

## Ograniczenia

- Konsola nie uruchomi tego menu sama po włączeniu.
- Formatowanie zmienia tylko system plików, a nie tablicę partycji.
- Projekt był sprawdzany na jednej konsoli THEA1200 z oprogramowaniem 1.0.5. Inne wersje mogą działać inaczej.

## Testy

Programy z folderu `tests` pracują na wymyślonych plikach w folderze tymczasowym. Nie potrzebują gier, plików Kickstart ani internetu.

## Licencja

[MIT](LICENSE): możesz używać tego kodu, zmieniać go i rozpowszechniać, jeśli zachowasz informację o autorze i treść licencji. Kod jest udostępniany bez gwarancji. Wiążący jest angielski tekst w pliku `LICENSE`.

Autor: GuMa, z pomocą Claude, asystenta AI firmy Anthropic.

Program dla Windows zawiera Pythona, Tcl/Tk i Pillow, zobacz [THIRD-PARTY.md](THIRD-PARTY.md). Czcionka, rysunki i dźwięki powstały dla tego projektu.

Amiga, Kickstart, THEA1200 i nazwy gier należą do ich właścicieli. Używaj tylko gier, do których masz prawo.

