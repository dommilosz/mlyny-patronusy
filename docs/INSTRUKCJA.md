# Młyny — instrukcja: firmware, wgranie kodu, obsługa

Urządzenie: **Seeed XIAO ESP32S3 Sense** (kamera OV2640 + slot microSD) z wyświetlaczem
**ST7789 240×320** i dwoma przyciskami. Oprogramowanie to MicroPython z własnym modułem C
(`mlyny` — wykrywanie znacznika) i sterownikiem kamery.

Spis:

1. [Co jest potrzebne](#1-co-jest-potrzebne)
2. [Wgranie firmware (MicroPython)](#2-wgranie-firmware-micropython)
3. [Wgranie kodu aplikacji](#3-wgranie-kodu-aplikacji)
4. [Karta SD i WiFi](#4-karta-sd-i-wifi)
5. [Obsługa urządzenia](#5-obsługa-urządzenia)
6. [Panel WWW](#6-panel-www)
7. [Rozwiązywanie problemów](#7-rozwiązywanie-problemów)
8. [Dla programistów: przebudowa firmware i WWW](#8-dla-programistów)

---

## 1. Co jest potrzebne

- Kabel USB‑C **z transmisją danych** (nie tylko ładujący).
- Python 3.10+ na komputerze i dwa narzędzia:

  ```bash
  pip install esptool mpremote
  ```

- Karta microSD sformatowana jako **FAT32**.
- Opcjonalnie Thonny (zamiast `mpremote`).

Port szeregowy płytki: w Windows `COMx` (Menedżer urządzeń → Porty), w Linux
`/dev/ttyACM0`, w macOS `/dev/cu.usbmodem…`. Poniżej zamień `PORT` na swój.

### Podłączenie (z `micropython/config.py`)

| Element            | GPIO | Pin XIAO |
|--------------------|------|----------|
| Wyświetlacz SCK    | 4    | D3       |
| Wyświetlacz MOSI   | 5    | D4       |
| Wyświetlacz RESET  | 6    | D5       |
| Wyświetlacz DC     | 43   | D6       |
| Przycisk B1 (D0)   | 1    | D0       |
| Przycisk B2 (D1)   | 2    | D1       |
| Karta SD           | 7/8/9 (SDMMC, wbudowane w płytkę Sense) | — |

Przyciski zwierają pin do **3V3** (`BTN_ACTIVE_LOW = False`, wewnętrzny pull‑down).

---

## 2. Wgranie firmware (MicroPython)

Gotowe obrazy są w `marker-detector/firmware/`:

| Plik | Co zawiera | Adres |
|------|------------|-------|
| **`ESP32_GENERIC_S3-SPIRAM_OCT-XIAO_CAM-mlyny.bin`** | MicroPython + PSRAM OCT + kamera XIAO + moduł `mlyny` — **ten wgrywamy** | `0x0` |
| `ESP32_GENERIC_S3-SPIRAM_OCT-mlyny.bin` | jak wyżej, ale **bez kamery** (kod aplikacji nie zadziała: brak `camera`) | `0x0` |
| `micropython.bin` | sama aplikacja bez bootloadera i tablicy partycji — tylko do podmiany na już wgranym systemie | `0x10000` |

Kroki:

1. **Tryb bootloadera:** przytrzymaj przycisk **BOOT** (B) na XIAO, podłącz USB, puść BOOT.
   (Jeśli płytka już jest podłączona: trzymaj BOOT, wciśnij i puść RESET (R), puść BOOT.)
2. Wyczyść flash (usuwa też stary kod i pliki z pamięci płytki):

   ```bash
   esptool --chip esp32s3 --port PORT erase-flash
   ```

3. Wgraj obraz:

   ```bash
   esptool --chip esp32s3 --port PORT --baud 460800 write-flash 0x0 \
       marker-detector/firmware/ESP32_GENERIC_S3-SPIRAM_OCT-XIAO_CAM-mlyny.bin
   ```

   Starsze esptool (v4) używają `erase_flash` / `write_flash` i polecenia `esptool.py`.
4. Wciśnij **RESET** (albo odłącz i podłącz USB). Płytka powinna pojawić się jako nowy port szeregowy.
5. Sprawdzenie:

   ```bash
   mpremote connect PORT exec "import mlyny, camera; print('OK')"
   ```

   `OK` = firmware z kamerą i modułem `mlyny` działa.

---

## 3. Wgranie kodu aplikacji

Na **flash płytki** (root, `/`) kopiujemy zawartość katalogu `micropython/` — **bez** podkatalogu `sd/`
(on idzie na kartę SD, patrz rozdział 4).

Z katalogu `micropython/`:

```bash
cd micropython
mpremote connect PORT \
  cp config.py main.py start.py : + \
  cp -r app hw lib util www tools :
mpremote connect PORT reset
```

Po skopiowaniu na płytce powinno być: `/main.py`, `/config.py`, `/start.py`, `/app`, `/hw`, `/lib`,
`/util`, `/www`, `/tools`. Sprawdzenie: `mpremote connect PORT ls :`.

Uwagi:

- Panel WWW serwowany jest z `/www` na flashu (pliki `*.gz`). Jeśli zmieniasz pliki w `www/`,
  najpierw uruchom `python tools/pack_www.py` (patrz rozdział 8).
- `config.AUTORUN = True` (domyślnie) — `main.py` sam uruchamia aplikację po włączeniu zasilania.
- **Aktualizacja kodu na działającym urządzeniu:** aplikacja chodzi w wątkach i ma włączone WiFi,
  co na ESP32‑S3 potrafi zrywać połączenie USB z `mpremote`/Thonny. Jeśli kopiowanie się wiesza:
  - spróbuj kilka razy zaraz po wciśnięciu RESET, albo
  - na czas pracy ustaw w `config.py` `AUTORUN = False` (wtedy uruchamiasz ręcznie: `import start; start.run()`),
    a przed oddaniem urządzenia przywróć `True`, albo
  - w ostateczności powtórz rozdział 2 (erase + firmware) i wgraj kod od nowa na czystą płytkę.

### Thonny (alternatywa)

1. Narzędzia → Opcje → Interpreter: *MicroPython (ESP32)*, wybierz port.
2. Widok → Pliki. Zaznacz po lewej `config.py`, `main.py`, `start.py`, `app`, `hw`, `lib`, `util`,
   `www`, `tools` → prawy przycisk → *Prześlij do /*.
3. Przy pracy w Thonny ustaw `AUTORUN = False` (i ewentualnie `START_WEBSERVER = False`),
   a aplikację odpalaj z Shella: `import start; start.run()`.

---

## 4. Karta SD i WiFi

Karta SD (FAT32) montowana jest pod `/sd`. Trzymamy na niej animacje i konfigurację:

| Plik na SD | Opis |
|------------|------|
| `wifi.txt` | linia 1 = SSID, linia 2 = hasło (wzór: `micropython/sd/wifi.txt.example`). Opcjonalny — można ustawić przez panel WWW. |
| `*.bin` | animacje (GIF przekonwertowany w panelu WWW na RGB565 240×240) |
| `drawing.pgm` | ostatni zeskanowany rysunek (tworzy się sam) |
| `current.txt` | co jest aktualnie odtwarzane (tworzy się sam) |

Najprościej: włóż pustą kartę FAT32, a WiFi i animacje dodaj przez panel WWW.

### Jak urządzenie łączy się z siecią

1. Próbuje połączyć się z siecią z `wifi.txt` (ok. 4 s przy starcie).
2. Jeśli się nie uda — uruchamia **własny punkt dostępowy**:
   - SSID: `mlyny-cam-XXXXXX` (6 znaków unikalnych dla płytki),
   - hasło: `mlyny1234`,
   - adres panelu: `http://192.168.4.1/`.

Aktualny tryb, SSID i adres IP pokazuje ekran WiFi (długie przytrzymanie B1, rozdział 5).

---

## 5. Obsługa urządzenia

### Uruchomienie

Po podłączeniu zasilania pojawia się ekran ładowania (RAM, core, media, WiFi), a potem odtwarzana
jest ostatnio wybrana animacja. WiFi i panel WWW startują w tle.

### Przyciski

| Przycisk | Krótkie naciśnięcie | Długie (≥ 1 s) |
|----------|---------------------|----------------|
| **B1 (D0)** | poprzednia animacja | ekran WiFi (tryb, SSID, IP, RSSI) — włącz/wyłącz |
| **B2 (D1)** | następna animacja | **skanowanie rysunku** (tryb SEEK) — włącz/wyłącz |

Gdy otwarty jest ekran WiFi albo trwa skanowanie, **krótkie** naciśnięcie dowolnego przycisku
zamyka go i wraca do animacji.

### Skanowanie rysunku (znacznik)

1. Wydrukuj szablon `marker-detector/assets/marker_a4_blank.png` (A4, 100% skali, bez „dopasuj do strony”, jeśli się da).
2. Narysuj coś długopisem/flamastrem w **białym kwadracie** w środku. Nie zamazuj czterech
   kwadratów w rogach ani trzech kresek nad ramką (wyznaczają orientację — kreski mają być u góry).
3. Przytrzymaj **B2** ≥ 1 s. Na ekranie pojawia się podgląd z kamery i napis **SEEK**;
   wykryte narożniki są zaznaczane krzyżykami, a pole rysunku żółtą ramką.
4. Celuj kamerą tak, żeby cała kartka (wszystkie 4 kwadraty) była w kadrze, przy dobrym, równym świetle.
5. Po wykryciu: napis **LOCK** i zielona ramka. Rysunek jest prostowany, zapisywany jako
   `/sd/drawing.pgm` i od razu wyświetlany.
6. Aby przerwać skanowanie — krótko naciśnij dowolny przycisk albo ponownie przytrzymaj B2.

Do rysunku wracasz przyciskami prev/next (jest na liście obok animacji `.bin`).

---

## 6. Panel WWW

Otwórz w przeglądarce adres IP urządzenia (z ekranu WiFi), np. `http://192.168.0.122/`,
albo `http://192.168.4.1/` w trybie punktu dostępowego. Sekcje:

- **Wgraj animację GIF** — wybierz plik GIF, podaj nazwę (np. `kot.bin`), ustaw
  *Maks. klatek* (mniej = mniejszy plik i szybsze wgrywanie). Konwersja do 240×240 robi się
  w przeglądarce. *Podgląd* — pokaż wynik, *Pobierz .bin* — zapisz na dysk,
  *Wyślij na urządzenie* — wgraj na SD (z zaznaczonym *Odtwarzaj zaraz po wgraniu* od razu się włączy).
- **Pliki na SD** — lista animacji: odtwórz albo usuń. *Odśwież* przeładowuje listę.
- **WiFi** — status, *Skanuj* sieci, wpisz SSID i hasło, *Zapisz* (z *Połącz od razu po zapisie*
  urządzenie od razu przełącza się na nową sieć — wtedy zmienia się jego adres IP, sprawdź go na ekranie WiFi).
- **Kamera / znacznik** — *Klatka* (pojedyncze zdjęcie), *Live* (podgląd ciągły),
  *Wykryj* (pokazuje wykryte narożniki znacznika). Przydatne do ustawienia kamery.
- **Zaawansowane · adres serwera** — gdy panel otwierasz z innego miejsca niż z urządzenia, wpisz tu jego adres.

Proste API (np. do skryptów): `GET /status`, `GET /files`, `GET /play?name=kot.bin`,
`GET /delete?name=kot.bin`, `GET /pullplay?url=…&name=…` (pobiera plik z internetu na SD i odtwarza),
`POST /upload?name=…&play=1`. Pliki `wifi.txt` i `current.txt` są chronione przed usunięciem.

---

## 7. Rozwiązywanie problemów

| Objaw | Co zrobić |
|-------|-----------|
| `esptool` nie widzi płytki / „Failed to connect” | Wejdź w tryb bootloadera (BOOT + RESET), użyj innego kabla/portu USB. |
| Po starcie `ImportError: no module named 'camera'` lub `'mlyny'` | Wgrany zły obraz — użyj `…XIAO_CAM-mlyny.bin` (rozdział 2). |
| Czarny ekran | Sprawdź piny wyświetlacza (tabela w rozdz. 1). Test: `from tools import test_display` (paski kolorów). |
| Brak animacji / błąd SD | Karta musi być FAT32 i włożona przed włączeniem. Sprawdź `mpremote connect PORT exec "import os; from hw import sd; sd.init(); print(os.listdir('/sd'))"`. |
| Nie łączy się z WiFi | Sprawdź `wifi.txt` (SSID w 1. linii, hasło w 2.; sieć 2,4 GHz). Urządzenie przejdzie w tryb AP `mlyny-cam-…` — połącz się i ustaw sieć w panelu. |
| `mpremote`/Thonny traci połączenie | Patrz uwagi w rozdziale 3 (`AUTORUN = False` na czas pracy). |
| Skanowanie nie łapie LOCK | Więcej światła, cała kartka w kadrze, bez odblasków, wydruk w 100% skali, kreski orientacji u góry. Sprawdź w panelu *Kamera / znacznik → Wykryj*. |
| Urządzenie samo się restartuje | Działa watchdog (12 s) — restart po zawieszeniu jest celowy. Jeśli się powtarza, podłącz `mpremote connect PORT` i odczytaj błędy (`config.VERBOSE = True` daje więcej logów). |

---

## 8. Dla programistów

### Przebudowa panelu WWW

Edytujesz `micropython/www/*.html|*.js`, potem:

```bash
cd micropython
python tools/pack_www.py      # tworzy *.gz
mpremote connect PORT cp -r www :
```

### Przebudowa firmware

Skrypty w `marker-detector/micropython_c/` są pisane pod kontener z ESP‑IDF, w którym:
MicroPython jest w `/project`, to repo (`marker-detector`) w `/mlyny`, a sterownik kamery
w `/esp32-camera` i `/camera-api`.

- `build_s3_oct_cam.sh` — pełny build z kamerą XIAO (to, czego używamy),
- `rebuild_cam.sh` — szybki przyrostowy rebuild,
- `build_s3_oct.sh` — build bez kamery.

Wynik: `ports/esp32/build-ESP32_GENERIC_S3-SPIRAM_OCT-XIAO_CAM/firmware.bin` — wgrywasz go
pod `0x0` jak w rozdziale 2. Opis API modułu `mlyny`: `marker-detector/micropython_c/README.md`.

### Przydatne komendy w REPL

```python
import start; start.run()     # uruchom aplikację (gdy AUTORUN = False)
start.ls(); start.now()       # lista animacji, co gra
start.play("kot.bin"); start.next(); start.prev()
from tools import test_display        # test wyświetlacza
from tools.benchmark import run; run()
```
