# Zbuduj Patronusa — instrukcja krok po kroku

Ta instrukcja prowadzi Cię od pudełka z częściami do działającego Patronusa.
Nie musisz nic wiedzieć o programowaniu ani elektronice — wystarczy robić kroki po kolei.
Wszystko robimy na komputerze z **Windows**.

**Czym jest Patronus?** To mały „hologram”. W środku jest ekran, a nad nim przezroczysta folia.
Obraz odbija się w folii i wygląda, jakby unosił się w powietrzu.
Patronusem steruje mały komputerek **XIAO ESP32S3** z kamerą (tzw. mikrokontroler).
Patronus pokazuje animacje (GIF-y), a kamerą potrafi „przenieść” do środka Twój rysunek z kartki.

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

W nawiasie nazwy „magiczne” z warsztatów (lista z obrazkami: [`instrukcja - lista.pdf`](../instrukcja%20-%20lista.pdf)).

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
| [`v1.zip`](https://nc.atos-iks.de/index.php/s/Gd4sx3geRppJ74q/download?path=%2F&files=v1.zip) | ten sam kod spakowany bez folderu w środku — wystarczy jeden z dwóch zipów |
| [`arkusz z markerami.png`](https://nc.atos-iks.de/index.php/s/Gd4sx3geRppJ74q/download?path=%2F&files=arkusz%20z%20markerami.png) | formularz do rysowania (2 na kartce A4) |

Załóż na pulpicie folder, np. **`Patronus`**, i zapisz w nim wszystkie pliki.
Potem kliknij prawym przyciskiem na każdy plik `.zip` → **Wyodrębnij wszystkie…** → **Wyodrębnij**.

---

## 3. Krok 1: Thonny

**Thonny** to prosty program do pisania kodu w Pythonie i rozmawiania z płytką.

1. Wejdź na <https://thonny.org> i pobierz wersję dla Windows (na warsztatach używamy wersji **Portable** —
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

5. Gdy skończy, wpisz drugą komendę (znowu ze swoim portem) i naciśnij Enter.
   Ta komenda wgrywa firmware — potrwa ok. minuty:

   ```bat
   esptool.exe --chip esp32s3 --port COM5 --baud 460800 write-flash 0x0 ESP32_GENERIC_S3-SPIRAM_OCT-XIAO_CAM-mlyny.bin
   ```

6. Jeśli na końcu widzisz **`Hash of data verified.`** — udało się!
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

   Jeśli wypisze **`OK`** — wszystko gra.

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

Na ekranie Patronusa pojawi się ekran ładowania, a potem animacja. W konsoli Thonny po chwili zobaczysz
informację o WiFi z adresem strony Patronusa (np. `http://192.168.4.1/`) — przyda się w rozdziale 8.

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

### Przenieś swój rysunek do Patronusa

1. Wydrukuj [`arkusz z markerami.png`](https://nc.atos-iks.de/index.php/s/Gd4sx3geRppJ74q/download?path=%2F&files=arkusz%20z%20markerami.png)
   na kartce A4 (w ustawieniach drukarki wybierz skalę **100%**).
2. Narysuj swojego Patronusa w **dużym białym kwadracie**. Ciemny flamaster działa najlepiej.
   Nie rysuj po czarnych kwadracikach w rogach ani po trzech kreskach nad ramką — po nich kamera rozpoznaje kartkę.
3. Dotknij i przytrzymaj **B2**. Na ekranie zobaczysz obraz z kamery i napis **SEEK** (szukam).
4. Skieruj kamerę na kartkę tak, żeby widać było **wszystkie 4 kwadraciki** w rogach. Trzymaj kartkę prosto
   (kreski u góry) i zadbaj o dobre światło.
5. Gdy Patronus rozpozna kartkę, pojawi się napis **LOCK** i zielona ramka — Twój rysunek od razu pojawi się na ekranie!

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

Na warsztatach możesz potem podłączyć Patronusa do sieci warsztatowej
**`codeby.org.pl`** (hasło **`codebywifi`**) — w sekcji **WiFi** na stronie.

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
| Obraz w folii jest odwrócony | Zapytaj prowadzącego — da się to zmienić w `config.py`. |
| Nie ma animacji / błąd karty SD | Karta musi być włożona **przed** włączeniem i sformatowana jako FAT32. |
| Nie łączy się z WiFi | Patronus działa tylko z sieciami 2,4 GHz. Połącz się z jego własną siecią `mlyny-cam-…` i ustaw WiFi na stronie. |
| Przyciski nie reagują | Sprawdź, czy przyciski dotykowe dobrze siedzą w płytce PCB. Spróbuj przycisków na stronie. |
| Skanowanie nie wykrywa kartki | Więcej światła, cała kartka w kadrze, bez odblasków, wydruk w skali 100%, kreski u góry. |
| Patronus sam się restartuje | To zabezpieczenie przed zawieszeniem — po restarcie powinien działać dalej. Jeśli dzieje się to ciągle, zapytaj prowadzącego. |

Pomoc: <https://codeby.org.pl/pomoc.html>

---

Szczegóły techniczne (budowanie firmware, struktura kodu, API) są w [`DLA-PROGRAMISTOW.md`](DLA-PROGRAMISTOW.md).
