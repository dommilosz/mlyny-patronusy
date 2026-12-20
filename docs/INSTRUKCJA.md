# Zbuduj Patronusa — instrukcja krok po kroku

Ta instrukcja prowadzi Cię od pudełka z częściami do działającego Patronusa.
Nie musisz nic wiedzieć o programowaniu ani elektronice — wystarczy robić kroki po kolei.
Wszystko robimy na komputerze z **Windows**.

**Czym jest Patronus?** To mały „hologram”. W środku jest ekran, a nad nim przezroczysta folia.
Obraz odbija się w folii i wygląda, jakby unosił się w powietrzu.
Patronusem steruje mały komputerek **XIAO ESP32S3** z kamerą (tzw. mikrokontroler).
Patronus pokazuje animacje (GIF-y), a kamerą potrafi „przenieść” do środka Twój rysunek z kartki.

> Obrazki ekranu w tej instrukcji to **symulacje** odtworzone z kodu — pokazują, co zobaczysz
> w folii Patronusa. Na żywo kolory i ostrość mogą się trochę różnić.

Spis treści:

1. [Co jest w zestawie](#1-co-jest-w-zestawie)
2. [Pliki do pobrania](#2-pliki-do-pobrania)
3. [Krok 1: Thonny](#3-krok-1-thonny)
4. [Krok 2: Wgranie firmware](#4-krok-2-wgranie-firmware)
5. [Krok 3: Wgranie kodu Patronusa](#5-krok-3-wgranie-kodu-patronusa)
6. [Krok 4: Uruchomienie](#6-krok-4-uruchomienie)
7. [Jak używać Patronusa](#7-jak-używać-patronusa)
8. [Strona Patronusa w przeglądarce](#8-strona-patronusa-w-przeglądarce)
9. [Coś nie działa?](#9-coś-nie-działa)

Słowniczek na start:

- **Mikrokontroler** — malutki komputer na jednej płytce. U nas to XIAO ESP32S3.
- **Firmware** — podstawowe oprogramowanie mikrokontrolera, coś jak system operacyjny.
  U nas to **MicroPython**, czyli Python dla mikrokontrolerów.
- **Kod** — nasze pliki `.py`, które mówią Patronusowi, co ma robić.
- **Port COM** — „gniazdko” w Windows, przez które komputer rozmawia z płytką po kablu USB.

---

## 1. Co jest w zestawie

W nawiasie nazwy „magiczne” (lista z obrazkami: [`instrukcja - lista.pdf`](../instrukcja%20-%20lista.pdf)).

| Część | Do czego służy |
|-------|----------------|
| XIAO ESP32S3 + kamera (*Kontroler magii*) | „mózg” Patronusa i jego oko |
| Wyświetlacz 240×320 (*Projektor obrazu magicznego*) | pokazuje obraz |
| Folia rozdzielająca wiązkę (*Powłoka projekcyjna*) | robi z obrazu „hologram” |
| 2 × przycisk dotykowy (*Elementy magii dotykowej*) | przyciski **B1** i **B2** — wystarczy dotknąć |
| Płytka PCB (*Łączący układ międzymagiczny*) | łączy wszystkie części — nie trzeba nic łączyć kabelkami |
| Komora projekcyjna, górna osłona, stabilizatory (druk 3D) | obudowa i uchwyty |
| Kabel USB‑C (*Connexio Signalus*) | zasilanie i połączenie z komputerem |
| Karta microSD + adapter (*Pergamin Cyfrowy*) | tu Patronus trzyma animacje i rysunki |
| Formularz (*Transmitto*) | kartka, na której rysujesz swojego Patronusa |

---

## 2. Pliki do pobrania

Wszystko jest w jednym folderze: **<https://nc.atos-iks.de/index.php/s/Gd4sx3geRppJ74q>**

| Plik | Co to jest |
|------|------------|
| [`ESP32_GENERIC_S3-SPIRAM_OCT-XIAO_CAM-mlyny.bin`](https://nc.atos-iks.de/index.php/s/Gd4sx3geRppJ74q/download?path=%2F&files=ESP32_GENERIC_S3-SPIRAM_OCT-XIAO_CAM-mlyny.bin) | firmware (MicroPython dla Patronusa) |
| [`esptool-v5.6.0-windows-amd64.zip`](https://nc.atos-iks.de/index.php/s/Gd4sx3geRppJ74q/download?path=%2F&files=esptool-v5.6.0-windows-amd64.zip) | program do wgrania firmware |
| [`micropython.zip`](https://nc.atos-iks.de/index.php/s/Gd4sx3geRppJ74q/download?path=%2F&files=micropython.zip) | kod Patronusa |
| [`arkusz z markerami.png`](https://nc.atos-iks.de/index.php/s/Gd4sx3geRppJ74q/download?path=%2F&files=arkusz%20z%20markerami.png) | formularz do rysowania (2 na kartce A4) |

Załóż na pulpicie folder, np. **`Patronus`**, i zapisz w nim wszystkie pliki.
Potem kliknij prawym przyciskiem na każdy plik `.zip` → **Wyodrębnij wszystkie…** → **Wyodrębnij**.

---

## 3. Krok 1: Thonny

**Thonny** to prosty program do pisania kodu w Pythonie i rozmawiania z płytką.

1. Wejdź na <https://thonny.org> i pobierz wersję dla Windows (najprościej wersję **Portable** —
   nie trzeba jej instalować, wystarczy rozpakować i uruchomić `thonny.exe`).
2. Uruchom Thonny. Jeśli zapyta o język — wybierz polski.

Na razie to wszystko. Płytkę z Thonny połączymy w kroku 3.

---

## 4. Krok 2: Wgranie firmware

Ten krok robi się **raz** dla każdej nowej płytki. Wgrywamy MicroPython, żeby płytka rozumiała Pythona.

**Ważne:** zamknij Thonny na czas tego kroku — Thonny „zajmuje” płytkę i esptool nie mógłby się z nią połączyć.

### 4.1. Włącz płytkę w trybie wgrywania

Na płytce XIAO są dwa malutkie przyciski: **B** (BOOT) i **R** (RESET).

1. Przytrzymaj przycisk **B**.
2. Trzymając go, podłącz płytkę kablem USB do komputera.
3. Puść przycisk **B**.

### 4.2. Sprawdź numer portu COM

1. Kliknij prawym przyciskiem na **Start** → **Menedżer urządzeń**.
2. Rozwiń **Porty (COM i LPT)**.
3. Zapamiętaj numer, np. **COM5**. (Jeśli nie wiesz, który to — odłącz płytkę i zobacz, który zniknie.)

Nie widzisz żadnego portu? Spróbuj innego kabla — niektóre kable USB tylko ładują i nie przesyłają danych.

### 4.3. Wgraj firmware

1. Otwórz rozpakowany folder z esptool (ten, w którym jest plik **`esptool.exe`**).
2. Skopiuj do tego folderu plik **`ESP32_GENERIC_S3-SPIRAM_OCT-XIAO_CAM-mlyny.bin`**.
3. Kliknij w pasek adresu na górze okna folderu, wpisz **`cmd`** i naciśnij **Enter**.
   Otworzy się czarne okno — to **Wiersz polecenia**.
4. Wpisz (albo wklej) poniższą komendę, **zamień `COM5` na swój port** i naciśnij Enter.
   Ta komenda czyści pamięć płytki:

   ```bat
   esptool.exe --chip esp32s3 --port COM5 erase-flash
   ```

   Na końcu zobaczysz mniej więcej:

   ```text
   Connected to ESP32-S3 on COM5:
   ...
   Erasing flash memory (this may take a while)...
   Flash memory erased successfully in 6.1 seconds.
   ```

5. Gdy skończy, wpisz drugą komendę (znowu ze swoim portem) i naciśnij Enter.
   Ta komenda wgrywa firmware — potrwa ok. minuty:

   ```bat
   esptool.exe --chip esp32s3 --port COM5 --baud 460800 write-flash 0x0 ESP32_GENERIC_S3-SPIRAM_OCT-XIAO_CAM-mlyny.bin
   ```

6. Jeśli na końcu widzisz **`Hash of data verified.`** — udało się! Wygląda to mniej więcej tak
   (liczby mogą być inne):

   ```text
   Writing at 0x001cc000 [==============================] 100.0% 1120000/1120000 bytes...
   Wrote 1892224 bytes (1120000 compressed) at 0x00000000 in 24.8 seconds (610.3 kbit/s).
   Hash of data verified.

   Hard resetting via RTS pin...
   ```

7. Odłącz kabel USB i podłącz go ponownie (już **bez** trzymania przycisku B).

---

## 5. Krok 3: Wgranie kodu Patronusa

### 5.1. Połącz Thonny z płytką

1. Uruchom Thonny.
2. Kliknij w **prawy dolny róg** okna Thonny (tam, gdzie jest nazwa interpretera)
   i wybierz **MicroPython (ESP32) • COM5** (z Twoim numerem portu).
   Jeśli tego nie ma: **Narzędzia → Opcje → Interpreter**, wybierz **MicroPython (ESP32)** i swój port.
3. Na dole okna, w części **Konsola** (Shell), powinien pojawić się napis `MicroPython …` i znak `>>>`.
4. Sprawdź, czy firmware jest dobry — wpisz w konsoli i naciśnij Enter:

   ```python
   import mlyny, camera; print("OK")
   ```

   Jeśli wypisze **`OK`** — wszystko gra. W konsoli będzie to wyglądać tak:

   ```text
   MicroPython v1.xx on 2026-xx-xx; Generic ESP32S3 module with Octal-SPIRAM with ESP32S3
   Type "help()" for more information.
   >>> import mlyny, camera; print("OK")
   OK
   >>>
   ```

### 5.2. Prześlij pliki

1. W Thonny wybierz **Widok → Pliki**. Po lewej pojawi się panel z plikami:
   u góry pliki na **komputerze**, na dole pliki na **płytce** (*MicroPython device*).
2. W górnej części przejdź do rozpakowanego folderu z kodem (`Patronus\micropython\micropython`).
3. Zaznacz (z wciśniętym **Ctrl**) te pliki i foldery:
   `app`, `hw`, `lib`, `tools`, `util`, `www`, `config.py`, `main.py`, `start.py`.
   **Nie** zaznaczaj folderów `sd` ani `ram`.
4. Kliknij prawym przyciskiem na zaznaczone → **Prześlij do /**.
5. Poczekaj, aż wszystko się skopiuje (może to potrwać minutę lub dwie).
6. W dolnej części panelu (na płytce) powinny być teraz te same pliki i foldery.

### 5.3. Karta microSD

1. Karta powinna być sformatowana jako **FAT32** (nowe karty zwykle są). Nic nie musisz na nią kopiować.
2. Włóż kartę microSD do slotu na płytce z kamerą (doczepionej do XIAO).

---

## 6. Krok 4: Uruchomienie

W konsoli Thonny wpisz i naciśnij Enter:

```python
import start; start.run()
```

Na ekranie Patronusa pojawi się **ekran ładowania**. Każda linijka to jeden etap startu:
zielona z `+` — gotowe, żółta z `>` — w trakcie, czerwona z `!` — błąd.

![Ekran ładowania](img/ekran-start.png)

Po kilku sekundach zacznie się **animacja** (przy pierwszym starcie może jej nie być, dopóki nie wgrasz
GIF-a — rozdział 8):

![Animacja](img/ekran-animacja.png)

W konsoli Thonny po chwili zobaczysz informację o WiFi z adresem strony Patronusa — przyda się w rozdziale 8.
Na przykład (gdy Patronus nie zna jeszcze żadnej sieci WiFi):

```text
>>> import start; start.run()
>>> WiFi STA connecting → (empty)
WiFi STA failed: (empty)
WiFi AP: SSID=mlyny-cam-A1B2C3  PASS=mlyny1234  http://192.168.4.1/
webserver http://192.168.4.1:80/  ui=/www/index.html.gz
```

### Żeby Patronus uruchamiał się sam

Teraz Patronus startuje tylko wtedy, gdy wpiszesz `start.run()` w Thonny. Żeby działał sam po podłączeniu zasilania:

1. W Thonny, w dolnej części panelu plików (na płytce), kliknij dwukrotnie **`config.py`**.
2. Znajdź linijkę `AUTORUN = False` i zmień ją na `AUTORUN = True`.
3. Zapisz: **Ctrl+S**.
4. Odłącz i podłącz kabel USB.

Jeśli później zechcesz coś zmienić w kodzie, a Thonny nie może połączyć się z płytką,
kliknij w Thonny czerwony przycisk **Stop** (kilka razy) i zmień z powrotem `AUTORUN = False`.

---

## 7. Jak używać Patronusa

### Przyciski

Przyciski są dotykowe — wystarczy dotknąć palcem.

| Przycisk | Krótkie dotknięcie | Dotknij i przytrzymaj (1 sekunda) |
|----------|--------------------|-----------------------------------|
| **B1** | poprzednia animacja | pokaż informacje o WiFi (adres strony) |
| **B2** | następna animacja | skanuj rysunek kamerą |

Żeby wyjść z ekranu WiFi albo przerwać skanowanie — dotknij krótko dowolny przycisk.

Tak wygląda **ekran WiFi** (przytrzymanie B1). Gdy Patronus ma własną sieć (`mode: ap`):

![Ekran WiFi — własna sieć Patronusa](img/ekran-wifi-ap.png)

A tak, gdy jest połączony z Twoją siecią domową (`mode: sta`; `RSSI` to siła sygnału — im bliżej zera, tym lepiej):

![Ekran WiFi — sieć domowa](img/ekran-wifi-dom.png)

### Przenieś swój rysunek do Patronusa

1. Wydrukuj [`arkusz z markerami.png`](https://nc.atos-iks.de/index.php/s/Gd4sx3geRppJ74q/download?path=%2F&files=arkusz%20z%20markerami.png)
   na kartce A4 (w ustawieniach drukarki wybierz skalę **100%**).
2. Narysuj swojego Patronusa w **dużym białym kwadracie**. Ciemny flamaster działa najlepiej.
   Nie rysuj po czarnych kwadracikach w rogach ani po trzech kreskach nad ramką — po nich kamera rozpoznaje kartkę.
3. Dotknij i przytrzymaj **B2**. Na ekranie zobaczysz obraz z kamery i napis **SEEK** (szukam).
4. Skieruj kamerę na kartkę tak, żeby widać było **wszystkie 4 kwadraciki** w rogach. Trzymaj kartkę prosto
   (kreski u góry) i zadbaj o dobre światło. Znalezione kwadraciki Patronus zaznacza niebieskimi krzyżykami,
   a pole z rysunkiem — żółtą ramką:

   ![Skanowanie — SEEK](img/ekran-skanowanie.png)

5. Gdy Patronus rozpozna kartkę, pojawi się napis **LOCK** i zielona ramka:

   ![Kartka rozpoznana — LOCK](img/ekran-lock.png)

6. Chwilę później Twój rysunek pojawi się na ekranie — wyprostowany i przycięty do białego pola:

   ![Twój rysunek w Patronusie](img/ekran-rysunek.png)

Do rysunku możesz wrócić przyciskami B1/B2. Nowy skan zastępuje poprzedni rysunek.

---

## 8. Strona Patronusa w przeglądarce

Patronus ma własną stronę, na której możesz wgrać animacje i ustawić WiFi.

### Jak się połączyć

Jeśli Patronus nie zna Twojej sieci WiFi, tworzy **własną sieć**:

- nazwa sieci: **`mlyny-cam-`** i 6 znaków (np. `mlyny-cam-A1B2C3`),
- hasło: **`mlyny1234`**.

1. Połącz komputer albo telefon z tą siecią.
2. Otwórz przeglądarkę i wpisz adres **`http://192.168.4.1/`**.

Adres i nazwę sieci zobaczysz też na ekranie Patronusa — przytrzymaj **B1**.

Potem możesz podłączyć Patronusa do swojej domowej sieci WiFi — w sekcji **WiFi** na stronie.

### Co jest na stronie

- **Wgraj animację GIF** — kliknij **Plik**, wybierz GIF z komputera, wpisz nazwę (np. `kot.bin`)
  i kliknij **Wyślij na urządzenie**. Mniejsza liczba w *Maks. klatek* = szybsze wgrywanie.
- **Pliki na SD** — lista animacji. **Play** włącza animację, **Usuń** ją kasuje.
- **WiFi** — kliknij **Skanuj**, wybierz sieć, wpisz hasło i kliknij **Zapisz**. Patronus połączy się z tą siecią
  i dostanie nowy adres — sprawdź go, przytrzymując **B1**, i otwórz ten adres w przeglądarce
  (komputer musi być w tej samej sieci).
- **Kamera / znacznik** — podgląd z kamery (zaznacz **Live**). Pomaga ustawić kamerę przy skanowaniu.
- **Przyciski (symulacja)** — przyciski B1 i B2 do klikania myszką.

---

## 9. Coś nie działa?

| Problem | Co zrobić |
|---------|-----------|
| Nie widać portu COM / esptool pisze „Failed to connect” | Użyj innego kabla USB (musi przesyłać dane). Zamknij Thonny. Wejdź w tryb wgrywania jeszcze raz (rozdział 4.1). |
| Thonny nie łączy się z płytką | Sprawdź port w prawym dolnym rogu. Kliknij **Stop**. Odłącz i podłącz kabel. |
| W konsoli błąd `no module named 'camera'` albo `'mlyny'` | Wgrany jest zły plik firmware — powtórz rozdział 4 z plikiem `…XIAO_CAM-mlyny.bin`. |
| Po podłączeniu ekran jest czarny | Uruchom Patronusa z Thonny: `import start; start.run()`, albo ustaw autostart (rozdział 6). |
| Ekran dalej czarny | Sprawdź, czy wyświetlacz dobrze siedzi w płytce PCB. |
| Obraz w folii jest odwrócony | Da się to zmienić w `config.py` — opis w [`DLA-PROGRAMISTOW.md`](DLA-PROGRAMISTOW.md#orientacja-obrazu). |
| Nie ma animacji / błąd karty SD | Karta musi być włożona **przed** włączeniem i sformatowana jako FAT32. |
| Nie łączy się z WiFi | Patronus działa tylko z sieciami 2,4 GHz. Połącz się z jego własną siecią `mlyny-cam-…` i ustaw WiFi na stronie. |
| Przyciski nie reagują | Sprawdź, czy przyciski dotykowe dobrze siedzą w płytce PCB. Spróbuj przycisków na stronie. |
| Skanowanie nie wykrywa kartki | Więcej światła, cała kartka w kadrze, bez odblasków, wydruk w skali 100%, kreski u góry. |
| Patronus sam się restartuje | To zabezpieczenie przed zawieszeniem — po restarcie powinien działać dalej. Jeśli dzieje się to ciągle, wgraj kod jeszcze raz (rozdział 5). |

Szczegóły techniczne (budowanie firmware, struktura kodu, API) są w [`DLA-PROGRAMISTOW.md`](DLA-PROGRAMISTOW.md).
