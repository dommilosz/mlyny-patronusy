# Patronus (Młyny) — instrukcja: części, firmware, wgranie kodu, obsługa

Patronus to „hologram” w obudowie z druku 3D: obraz z wyświetlacza odbija się w folii
rozdzielającej wiązkę i unosi się w komorze projekcyjnej. Sterownik to **Seeed XIAO ESP32S3 Sense**
(kamera OV2640 + slot microSD) z MicroPythonem, własnym modułem C `mlyny` (wykrywanie znacznika)
i sterownikiem kamery. Patronus wyświetla animacje GIF i potrafi zeskanować kamerą rysunek z kartki.

Materiały warsztatowe w repo: prezentacja [`Zbuduj patronusa.pptx`](../Zbuduj%20patronusa.pptx)
i lista części [`instrukcja - lista.pdf`](../instrukcja%20-%20lista.pdf).

Spis:

0. [Pliki do pobrania](#0-pliki-do-pobrania)
1. [Lista części](#1-lista-części)
2. [Co jest potrzebne na komputerze](#2-co-jest-potrzebne-na-komputerze)
3. [Wgranie firmware (MicroPython)](#3-wgranie-firmware-micropython)
4. [Wgranie kodu aplikacji](#4-wgranie-kodu-aplikacji)
5. [Karta SD i WiFi](#5-karta-sd-i-wifi)
6. [Obsługa urządzenia](#6-obsługa-urządzenia)
7. [Panel WWW](#7-panel-www)
8. [Rozwiązywanie problemów](#8-rozwiązywanie-problemów)
9. [Dla programistów](#9-dla-programistów)

---

## 0. Pliki do pobrania

Wszystko do warsztatów jest w folderze: **<https://nc.atos-iks.de/index.php/s/Gd4sx3geRppJ74q>**

| Plik | Co to jest | Gdzie użyć |
|------|------------|------------|
| [`ESP32_GENERIC_S3-SPIRAM_OCT-XIAO_CAM-mlyny.bin`](https://nc.atos-iks.de/index.php/s/Gd4sx3geRppJ74q/download?path=%2F&files=ESP32_GENERIC_S3-SPIRAM_OCT-XIAO_CAM-mlyny.bin) | firmware MicroPython z kamerą i modułem `mlyny` | rozdział 3 |
| [`esptool-v5.6.0-windows-amd64.zip`](https://nc.atos-iks.de/index.php/s/Gd4sx3geRppJ74q/download?path=%2F&files=esptool-v5.6.0-windows-amd64.zip) | esptool dla Windows (bez instalowania Pythona) — rozpakuj i używaj `esptool.exe` | rozdział 3 |
| [`micropython.zip`](https://nc.atos-iks.de/index.php/s/Gd4sx3geRppJ74q/download?path=%2F&files=micropython.zip) | kod aplikacji w folderze `micropython/` | rozdział 4 |
| [`v1.zip`](https://nc.atos-iks.de/index.php/s/Gd4sx3geRppJ74q/download?path=%2F&files=v1.zip) | kod aplikacji bez folderu nadrzędnego (pliki od razu w środku) | rozdział 4 |
| [`arkusz z markerami.png`](https://nc.atos-iks.de/index.php/s/Gd4sx3geRppJ74q/download?path=%2F&files=arkusz%20z%20markerami.png) | szablon do rysowania, 2 formularze na A4 | rozdział 6 |

Thonny (wersja Portable) pobierasz ze strony <https://thonny.org>.

---

## 1. Lista części

Według `instrukcja - lista.pdf` (w nawiasie nazwy „magiczne” z warsztatów):

| Część | Do czego służy |
|-------|----------------|
| Kod (*Magiczne DNA Patronusa*) | MicroPython + aplikacja z tego repo |
| XIAO ESP32S3 + kamera (*Kontroler magii*) | sterownik, kamera do skanowania rysunków |
| Komora projekcyjna | obudowa (druk 3D), w której widać obraz |
| Górna osłona projekcyjna | pokrywa komory (druk 3D) |
| Wyświetlacz IPS TFT 240×320, ST7789 (*Projektor obrazu magicznego*) | źródło obrazu |
| Stabilizator projektora obrazu | uchwyt wyświetlacza (druk 3D) |
| Folia rozdzielająca wiązkę (*Powłoka projekcyjna*) | półprzezroczyste lustro tworzące „hologram” |
| 2 × dotykowy przycisk pojemnościowy (*Elementy magii dotykowej*) | przyciski B1 i B2 (moduły TTP223) |
| Płytka PCB (*Łączący układ międzymagiczny*) | łączy XIAO, wyświetlacz i przyciski |
| Stabilizator kontrolera magii | uchwyt na XIAO (druk 3D) |
| Kabel USB‑C (*Connexio Signalus*) | zasilanie i programowanie — **musi przesyłać dane** |
| Formularz transportu (*Transmitto*) | wydrukowany szablon do rysowania (znacznik) |
| Karta microSD + adapter (*Pergamin Cyfrowy*) | animacje, rysunki, konfiguracja WiFi |

### Orientacja obrazu

Obraz jest obracany i odbijany w poziomie, żeby po odbiciu w folii był prosty:
`DISPLAY_ROTATION = 270`, `DISPLAY_HFLIP = True` (ekran pracuje w poziomie, 320×240).
Jeśli w Twojej obudowie obraz jest do góry nogami albo lustrzany, zmień te dwie wartości
w `config.py` (rotacja 0/90/180/270, `DISPLAY_HFLIP` / `DISPLAY_VFLIP`).

---

## 2. Co jest potrzebne na komputerze

- **Thonny** (na warsztatach wersja Portable, <https://thonny.org>) — edytor + konsola MicroPythona + menedżer plików.
- **esptool** do wgrania firmware — gotowy `esptool.exe` z
  [`esptool-v5.6.0-windows-amd64.zip`](https://nc.atos-iks.de/index.php/s/Gd4sx3geRppJ74q/download?path=%2F&files=esptool-v5.6.0-windows-amd64.zip)
  (nie trzeba instalować Pythona).

Instrukcja jest pisana pod **Windows**. Port płytki to `COMx`: otwórz *Menedżer urządzeń → Porty (COM i LPT)*,
podłącz płytkę i zobacz, który port się pojawił (np. `COM5`).

---

## 3. Wgranie firmware (MicroPython)

Firmware pobierz z [folderu z plikami](https://nc.atos-iks.de/index.php/s/Gd4sx3geRppJ74q) albo weź z repo (`marker-detector/firmware/`):

| Plik | Co zawiera | Adres |
|------|------------|-------|
| **`ESP32_GENERIC_S3-SPIRAM_OCT-XIAO_CAM-mlyny.bin`** | MicroPython + PSRAM OCT + kamera XIAO + moduł `mlyny` — **ten wgrywamy** | `0x0` |
| `ESP32_GENERIC_S3-SPIRAM_OCT-mlyny.bin` | jak wyżej, ale **bez kamery** (aplikacja nie zadziała: brak `camera`) | `0x0` |
| `micropython.bin` | sama aplikacja, bez bootloadera i tablicy partycji — tylko do podmiany na już wgranym systemie | `0x10000` |

**Tryb bootloadera:** przytrzymaj przycisk **BOOT** (B) na XIAO, podłącz USB, puść BOOT.
(Jeśli płytka już jest podłączona: trzymaj BOOT, wciśnij i puść RESET (R), puść BOOT.)

Firmware wgrywamy przez **esptool**:

1. Rozpakuj `esptool-v5.6.0-windows-amd64.zip` i skopiuj plik
   `ESP32_GENERIC_S3-SPIRAM_OCT-XIAO_CAM-mlyny.bin` do folderu, w którym jest `esptool.exe`.
2. W tym folderze kliknij pasek adresu w Eksploratorze, wpisz `cmd` i naciśnij Enter —
   otworzy się Wiersz polecenia w tym folderze.
3. Wejdź w tryb bootloadera (wyżej) i sprawdź numer portu w Menedżerze urządzeń.
4. Wyczyść pamięć (zamień `COM5` na swój port):

   ```bat
   esptool.exe --chip esp32s3 --port COM5 erase-flash
   ```

5. Wgraj firmware:

   ```bat
   esptool.exe --chip esp32s3 --port COM5 --baud 460800 write-flash 0x0 ESP32_GENERIC_S3-SPIRAM_OCT-XIAO_CAM-mlyny.bin
   ```

   Na końcu powinno być `Hash of data verified.`

Po wgraniu wciśnij **RESET** (albo odłącz i podłącz USB). Sprawdzenie w konsoli Thonny:

```python
import mlyny, camera; print("OK")
```

`OK` = firmware z kamerą i modułem `mlyny` działa.

---

## 4. Wgranie kodu aplikacji

Kod pobierz jako [`micropython.zip`](https://nc.atos-iks.de/index.php/s/Gd4sx3geRppJ74q/download?path=%2F&files=micropython.zip) (albo `v1.zip`) i rozpakuj, albo weź katalog `micropython/` z repo.

Na **flash płytki** (root `/`) kopiujemy zawartość katalogu `micropython/` — **bez** podkatalogu `sd/`
(ten idzie na kartę SD, rozdział 5).

Kod wgrywamy przez **Thonny**:

1. Narzędzia → Opcje → Interpreter: *MicroPython (ESP32)*, wybierz port. W konsoli pojawia się `>>>`.
2. Widok → Pliki. Po lewej otwórz katalog `micropython/`, zaznacz `config.py`, `main.py`, `start.py`,
   `app`, `hw`, `lib`, `util`, `www`, `tools` → prawy przycisk → *Prześlij do /*.
3. Uruchom aplikację w konsoli:

   ```python
   import start; start.run()
   ```

W panelu plików Thonny (dolna część, *MicroPython device*) powinny być widoczne: `main.py`, `config.py`,
`start.py`, `app`, `hw`, `lib`, `util`, `www`, `tools`.

### Autostart (`AUTORUN`)

W repo jest teraz `AUTORUN = False` w `config.py`: po włączeniu zasilania aplikacja **nie startuje sama**,
trzeba ją odpalić z Thonny (`import start; start.run()`). Tak jest wygodniej przy programowaniu,
bo WiFi na ESP32‑S3 potrafi zrywać połączenie USB z Thonny.

Gdy Patronus ma działać samodzielnie (np. zasilany z ładowarki), ustaw w `config.py`
na płytce `AUTORUN = True` i wciśnij RESET. Żeby potem znowu wgrywać pliki, przywróć `False`
(jeśli Thonny nie może się połączyć — wciśnij RESET i od razu Stop/Ctrl‑C w Thonny; w ostateczności
powtórz rozdział 3 i wgraj kod od nowa).

---

## 5. Karta SD i WiFi

Karta microSD (**FAT32**) montowana jest pod `/sd`:

| Plik na SD | Opis |
|------------|------|
| `wifi.txt` | linia 1 = SSID, linia 2 = hasło (wzór: `micropython/sd/wifi.txt.example`). Opcjonalny — można ustawić w panelu WWW. |
| `*.bin` | animacje (GIF przekonwertowany w panelu WWW na RGB565 240×240) |
| `drawing.pgm` | ostatni zeskanowany rysunek (tworzy się sam; przykładowy jest w `micropython/sd/`) |
| `current.txt` | co jest aktualnie odtwarzane (tworzy się sam) |

Najprościej: włóż pustą kartę FAT32 (opcjonalnie z `wifi.txt`), a animacje dodaj przez panel WWW.

**Sieć na warsztatach** (z listy części): SSID `codeby.org.pl`, hasło `codebywifi`.
Wsparcie: <https://codeby.org.pl/pomoc.html>.

### Jak urządzenie łączy się z siecią

1. Próbuje połączyć się z siecią z `wifi.txt` (ok. 4 s przy starcie).
2. Jeśli się nie uda — uruchamia **własny punkt dostępowy**:
   - SSID: `mlyny-cam-XXXXXX` (6 znaków unikalnych dla płytki),
   - hasło: `mlyny1234`,
   - adres panelu: `http://192.168.4.1/`.

Adres IP widać w konsoli Thonny (`WiFi STA connected: … ip=…` albo `WiFi AP: SSID=… PASS=… http://…/`)
oraz na ekranie WiFi urządzenia (długie dotknięcie B1, rozdział 6).

---

## 6. Obsługa urządzenia

### Uruchomienie

Po starcie aplikacji pojawia się ekran ładowania (RAM, core, media, WiFi), a potem odtwarzana
jest ostatnio wybrana animacja. WiFi i panel WWW startują w tle.

### Przyciski dotykowe

| Przycisk | Krótkie dotknięcie | Długie (≥ 1 s) |
|----------|--------------------|----------------|
| **B1 (D0)** | poprzednia animacja | ekran WiFi (tryb, SSID, IP, RSSI) — włącz/wyłącz |
| **B2 (D1)** | następna animacja | **skanowanie rysunku** (SEEK) — włącz/wyłącz |

Gdy otwarty jest ekran WiFi albo trwa skanowanie, **krótkie** dotknięcie dowolnego przycisku
zamyka go i wraca do animacji. Te same akcje są w panelu WWW (*Przyciski (symulacja)*).

### Skanowanie rysunku (formularz *Transmitto*)

1. Wydrukuj szablon (A4, skala 100%):
   - `marker-detector/assets/marker_a4_blank.png` — jeden formularz na kartce,
   - `marker-detector/assets/marker_a4_blank2.png` (= [`arkusz z markerami.png`](https://nc.atos-iks.de/index.php/s/Gd4sx3geRppJ74q/download?path=%2F&files=arkusz%20z%20markerami.png)) — dwa formularze na kartce (można przeciąć na pół).
2. Narysuj swojego patronusa w **białym kwadracie**. Nie zamazuj czterech kwadratów w rogach ani
   trzech kresek nad ramką (wyznaczają orientację — kreski mają być u góry).
3. Przytrzymaj **B2** ≥ 1 s. Na ekranie pojawia się podgląd z kamery i napis **SEEK**;
   wykryte narożniki są zaznaczane krzyżykami, a pole rysunku żółtą ramką.
4. Celuj kamerą tak, żeby cały formularz (wszystkie 4 kwadraty) był w kadrze, przy dobrym, równym świetle.
5. Po wykryciu: napis **LOCK** i zielona ramka. Rysunek jest prostowany, zapisywany jako
   `/sd/drawing.pgm` i od razu wyświetlany.
6. Aby przerwać skanowanie — krótko dotknij dowolny przycisk albo ponownie przytrzymaj B2.

Do rysunku wracasz przyciskami poprzednia/następna (jest na liście obok animacji `.bin`).
Nowy skan nadpisuje poprzedni `drawing.pgm`.

---

## 7. Panel WWW

Otwórz w przeglądarce adres IP urządzenia, np. `http://192.168.0.122/`,
albo `http://192.168.4.1/` w trybie punktu dostępowego. Sekcje:

- **Wgraj animację GIF** — wybierz GIF, podaj nazwę (np. `kot.bin`), ustaw *Maks. klatek*
  (mniej = mniejszy plik i szybsze wgrywanie). Konwersja do 240×240 dzieje się w przeglądarce.
  *Podgląd* — pokaż wynik, *Pobierz .bin* — zapisz na dysk, *Wyślij na urządzenie* — wgraj na SD
  (z *Odtwarzaj zaraz po wgraniu* od razu się włączy).
- **Pliki na SD** — lista animacji: *Play* albo *Usuń*. *Odśwież* przeładowuje listę.
- **WiFi** — status, *Skanuj* sieci, wpisz SSID i hasło, *Zapisz* (z *Połącz od razu po zapisie*
  urządzenie przełącza się na nową sieć — zmienia się wtedy jego adres IP).
- **Kamera / znacznik** — *Klatka* (zdjęcie), *Live* (podgląd ciągły), *Wykryj* (wykryte narożniki
  formularza). Przydatne do ustawienia kamery.
- **Przyciski (symulacja)** — te same akcje co B1/B2: *Klik · prev*, *Przytrzymaj · WiFi*,
  *Klik · next*, *Przytrzymaj · detekcja*.
- **Zaawansowane · adres serwera** — gdy panel otwierasz z innego miejsca niż z urządzenia.

Proste API (np. do skryptów): `GET /status`, `GET /files`, `GET /play?name=kot.bin`,
`GET /delete?name=kot.bin`, `GET /pullplay?url=…&name=…` (pobiera plik z internetu na SD i odtwarza),
`POST /upload?name=…&play=1`, `POST /buttons` z JSON `{"action": "prev|next|wifi|seek"}`
albo `{"btn": "d0|d1", "press": "short|long"}`. Pliki `wifi.txt` i `current.txt` są chronione przed usunięciem.

---

## 8. Rozwiązywanie problemów

| Objaw | Co zrobić |
|-------|-----------|
| esptool nie widzi płytki, „Failed to connect” | Tryb bootloadera (BOOT + RESET), inny kabel (z danymi!) lub port USB, sprawdź numer `COM` w Menedżerze urządzeń. Zamknij Thonny — zajmuje port. |
| `ImportError: no module named 'camera'` lub `'mlyny'` | Wgrany zły obraz — użyj `…XIAO_CAM-mlyny.bin` (rozdział 3). |
| Po włączeniu nic się nie dzieje, ekran czarny | Przy `AUTORUN = False` trzeba uruchomić `import start; start.run()` (rozdział 4). |
| Czarny ekran mimo uruchomienia | Sprawdź, czy wyświetlacz dobrze siedzi w płytce PCB. Test: `import tools.test_display` (paski kolorów). |
| Obraz w folii jest lustrzany / obrócony | Zmień `DISPLAY_ROTATION` i `DISPLAY_HFLIP` w `config.py` (rozdział 1). |
| Brak animacji / błąd SD | Karta FAT32, włożona przed startem. Test: `import os; from hw import sd; sd.init(); print(os.listdir('/sd'))`. |
| Nie łączy się z WiFi | Sprawdź `wifi.txt` (SSID w 1. linii, hasło w 2.; sieć 2,4 GHz). Urządzenie przejdzie w tryb AP `mlyny-cam-…` — połącz się i ustaw sieć w panelu. |
| Thonny traci połączenie | Na czas pracy `AUTORUN = False`; w Thonny wciśnij Stop i połącz ponownie. |
| Przyciski nie reagują | Sprawdź, czy moduły dotykowe są dobrze osadzone w płytce PCB. Przetestuj akcje z panelu WWW. |
| Skanowanie nie łapie LOCK | Więcej światła, cały formularz w kadrze, bez odblasków, wydruk w 100%, kreski orientacji u góry. Sprawdź w panelu *Kamera / znacznik → Wykryj*. |
| Urządzenie samo się restartuje | Działa watchdog (12 s) — restart po zawieszeniu jest celowy. Jeśli się powtarza, odczytaj błędy w konsoli (`VERBOSE = True` w `config.py` daje więcej logów). |

---

## 9. Dla programistów

### Przebudowa panelu WWW

Edytujesz `micropython/www/*.html|*.js`, potem:

```bat
cd micropython
python tools\pack_www.py
:: tworzy pliki *.gz
```

Potem w Thonny prześlij katalog `www` na płytkę (*Prześlij do /*).

### Przebudowa firmware

Skrypty w `marker-detector/micropython_c/` to skrypty bash uruchamiane w kontenerze (Docker / WSL) z ESP‑IDF, w którym
MicroPython jest w `/project`, katalog `marker-detector` w `/mlyny`, a sterownik kamery
w `/esp32-camera` i `/camera-api`:

- `build_s3_oct_cam.sh` — pełny build z kamerą XIAO (to, czego używamy),
- `rebuild_cam.sh` — szybki przyrostowy rebuild,
- `build_s3_oct.sh` — build bez kamery.

Wynik: `ports/esp32/build-ESP32_GENERIC_S3-SPIRAM_OCT-XIAO_CAM/firmware.bin` — wgrywasz go
pod `0x0` jak w rozdziale 3. API modułu `mlyny`: `marker-detector/micropython_c/README.md`.

### Struktura kodu (`micropython/`)

```
main.py     start (gdy AUTORUN = True)
start.py    start.run() — wątki: gif, przyciski, marker, WiFi + web
config.py   piny, rotacja ekranu, sieć, ścieżki
app/        gif, marker, webserver, ui, buttons, drawing, watchdog
hw/         display, sd, ram, camera, wifi
lib/        st7789, sdcard, micropyserver
util/ tools/ www/ sd/
```

### Przydatne komendy w REPL

```python
import start; start.run()     # uruchom aplikację
start.ls(); start.now()       # lista animacji, co gra
start.play("kot.bin"); start.next(); start.prev()
import tools.test_display     # test wyświetlacza
from tools.benchmark import run; run()
from app import buttons; buttons.simulate("seek")   # symulacja przycisku
```
