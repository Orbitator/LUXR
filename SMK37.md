# LUXR auf dem SMK-37 (Beta)

LUXR läuft auch auf dem **SMK-37** – einem 37-Tasten-Keyboard mit demselben Chip (JieLi AC791N) wie der FM-1, aber mit
mehr Bedienelementen: 16 RGB-Pads mit Anschlag, 4 Fader, Pitch- und Mod-Rad, 8 Endlos-Drehregler und 18 Tasten. Die
FM-1-Firmware bleibt unverändert; alles für das SMK-37 steckt hinter `BOARD_SMK37` (CI prüft, dass App und Lader des
FM-1 bytegleich zu `main` bleiben). Die Boardschicht stammt aus
[genkigenki/fm1-to-smk37](https://github.com/genkigenki/fm1-to-smk37) bzw. Felucca 1.6 (Branch `smk37`), von Hand
übertragen; alle Entscheidungen stehen in [smk37-port.yaml](smk37-port.yaml).

**Status: auf dem Rechner geprüft (Typprüfung aller drei Modelle, Flash-Regeln über jeden Sektor, Installer-Regeln),
noch nie auf einem SMK-37 gelaufen.**

## Modelle

| Modell | Paket | Kennung |
| --- | --- | --- |
| SMK-37 Pro (auch Starrykey 37 Play) | `luxr-smk37.fwsc` | `SMK-37 Pro_870` |
| SMK-37 Elite | `luxr-smk37-elite.fwsc` | `SMK-37 Elite_870` |
| MKE-P37 | `luxr-smk37-mke.fwsc` | `MKE-P37_870` |

Alle drei sind dieselbe Hardware. Jedes Paket trägt den Namen seines Modells: Die Installer nehmen ein Paket **nur
für genau das angeschlossene Modell** an (ein Elite-Paket nicht auf einem Pro, ein FM-1-Paket auf keinem SMK, ein
SMK-Paket nicht auf dem FM-1), auch beim Fortsetzen eines abgebrochenen Updates. Weil das Gerät seinen Modellnamen
behält, nimmt das Update-Programm des Herstellers später auch wieder die Werksfirmware an.

## Bedienung

Die LUXR-Anleitung ([README.md](README.md)) gilt weiter; die Tasten heißen nur anders.

| SMK-37 | LUXR |
| --- | --- |
| **16 Pads** | die 16 Steps des gewählten Sounds im angezeigten Takt (1–8 obere Reihe, 9–16 untere). Antippen setzt einen Step mit der Anschlagstärke des Pads, nochmal antippen löscht ihn. Auf der SEQUENCER-Seite wie die weißen Tasten (Step halten + Regler = STEP EDIT). Leuchten in der Farbe des Sounds, Akzente heller, Lauflicht weiß |
| **< / >** | Takt der Pads zurück / vor (LED: es gibt einen Takt davor / danach) |
| **KNOB BANK** (gehalten) | SHIFT – wie GLOBE gehalten (LED an) |
| SHIFT + Pad 1–8 / 9–16 | Sound 1–8 wählen (ohne ihn auszulösen) / Sound 1–8 stumm schalten (rot) |
| **Fader 1–4** | Sounds 1–4; mit SHIFT + FADER BANK Sounds 5–8 (LED an). Ein Fader wirkt erst, wenn er bewegt wird (auch nach einem Bankwechsel): nichts springt |
| **FADER BANK** | was die Fader stellen: LEVEL → PAN → DELAY-Send → REVERB-Send |
| **Pitch-Rad** | Stimmung des gewählten Sounds ±12 Halbtöne, solange es ausgelenkt ist (federt zurück) |
| **Mod-Rad** | Master-Filter: nach oben schließt der Tiefpass (zum gespeicherten Filterwert hinzu) |
| Tasten **F3–G5** (die mittleren 27) | wie die 27 Tasten des FM-1, mit Anschlag (siehe KEY VELO) |
| **C3–E3** | Pattern 1–5 (beim Abspielen: als nächstes) |
| **G#5 / A5** | Pattern zurück / vor |
| **A#5** | CHAIN an / aus (wieder an: die letzte Länge, sonst 4) |
| **B5** | SONG an / aus |
| **C6** | FILL, solange gehalten |
| **K1** | MASTER (Lautstärke) |
| **K2 / K3 / K4** | SELECT / ALGORITHM / PRESETS |
| **K5–K8** | die vier Regler am Bildschirm (KNOB 1–4; der Bildschirm nennt sie K5–K8) |
| FX, SCALE, CHORD, NOTE REPEAT, PARA, GLOBE | FX, SCL, ENV, LFO, EDIT, GLO |
| PATCH / BT | HOME / SAVE |
| ARP / SEQ | ARP / SEQ |
| SEQ PLAY / SEQ REC | PLAY / REC |
| OCTAVE− / OCTAVE+ | OCT− / OCT+ (beide 5 s halten: Notfallmodus UBOOT) |

**KEY VELO** (PATCH → LUXR KIT, mit SHIFT: K8): DYNAMIC (die Werks-Anschlagkurven des Geräts), SOFT, HARD, FIXED 64,
FIXED 100, FIXED 127. Gilt für die Tasten; die Pads setzen Steps immer mit ihrer Anschlagstärke.

Nicht auf dem SMK-37: **kein TRS-MIDI-IN** (der Pin ist dort Teil der Tastenmatrix) – MIDI und Clock laufen über USB.
Die TRS-Buchse bleibt ungenutzt. Die Akku-Anzeige ist aus (die Messung ist für das SMK-37 nicht kalibriert).

Zum Ausprobieren ohne Gerät: die Demo-Seite `web/luxr-smk37-demo.html` (auf Pages unter `/smk37/demo.html`) – Pads,
Fader, Räder und äußere Tasten im Browser, mit vereinfachten Klängen.

## Speicher und Sicherheit

LUXR schreibt nur in eigene, im Code festgelegte Bereiche des 1-MiB-Flashs:

| Bereich | Inhalt |
| --- | --- |
| 0x04000–0x9CFFF | das Programm (nur beim Update, durch den Update-Lader) |
| 0x9D000–0xB9FFF | Einstellungen und Patches 1–14 |
| 0xBA000 | Besitzkennung `SMK37DATALUXR` |
| 0xBB000–0xBFFFF | Update-Zwischenspeicher |
| 0xC4000–0xE7FFF | Patches 15–32 |
| 0xEA000 | die Endmarke der Werksfirmware: einmal gelöscht, bevor LUXR zum ersten Mal Patches 15–32 schreibt, damit die Werksfirmware nach einer Rückkehr ihre Werksbelegung neu anlegt |

**Nie beschrieben:** der Kopf (0x00000–0x03FFF), BTIF (Bluetooth-Kopplung) und **USRTRIM (die Werkskalibrierung von
Tasten, Pads und Rädern)** 0xC0000–0xC1FFF, die Werksressourcen 0xF4000–0xFDFFF, der Geräteschlüssel ab 0xFF000.
Zusätzlich bleiben **0xC2000–0xC3FFF und 0xE8000–0xE9FFF als Abstand frei** – dafür gibt es 32 statt 34 Patch-Plätze.
Das sichern drei Ebenen: Compile-Zeit-Prüfungen (`_Static_assert`), eine Positivliste in LUXRs Flash-Treiber
(`firmware/src/lxrfm1.c`) und eine zweite, unabhängige Sperre im RAM-Flash-Treiber (`fm1_flash_map.h` `FL_GUARD`).
`tests/smk_flash_test.c` prüft alle 256 Sektoren.

Beim ersten Start räumt LUXR die Daten der Werksfirmware in seinen Fenstern ab (sie würden sonst als LUXR-Daten
gelesen) und schreibt seine Besitzkennung. Die Werkskalibrierung liest LUXR nur (für die Anschlagkurven).

## Installieren

**Vorher:** ein vollständiges Flash-Backup (1 MiB) des Geräts. Läuft schon LUXR (ab der Version mit dem
Flash-Lesebefehl (0x42, Platz 255)), liest die Installationsseite das ganze Flash selbst aus und speichert es vor jeder Installation,
dazu die Patches als `.luxr`-Datei (nach dem Update zurückgespielt). Auf der Original-Firmware: im UBOOT-Modus mit
jl-uboot-tool (`read 0 0x100000 smk37-flash-backup.bin`); die Installationsseite prüft die Datei. Netzteil bzw. Akku geladen,
USB-Datenkabel direkt am Computer, andere MIDI-Programme schließen.

- **Installationsseite:** **https://orbitator.github.io/LUXR/smk37/** in Chrome oder Edge öffnen (sobald der Port
  in `main` ist; bis dahin liegt sie mit den drei Paketen im CI-Artefakt `luxr-smk37` des Branches `smk37`, dort
  `index.html` öffnen und das Paket wählen). Verbinden, Backup bestätigen, „Installieren“ zweimal drücken. Die Seite
  lädt das Paket des angeschlossenen Modells und lehnt jedes andere ab.
- **Kommandozeile:** `python3 tools/fm1_install.py luxr-smk37.fwsc` (braucht `pip3 install mido python-rtmidi`).

## Zurück zur Werksfirmware

Mit dem Update-Programm des Herstellers und der Werksdatei des eigenen Modells – das geht direkt, weil LUXR den
Modellnamen behält. Die Installationsseite und `tools/fm1_install.py` installieren außerdem die unveränderte
offizielle `SMK-37_Pro_016.fwsc` (SHA-256 geprüft). Startet das Gerät nicht: OCTAVE− und OCTAVE+ 5 s halten
(oder zwei Abstürze in den ersten 30 s) → Notfallmodus UBOOT; dort nimmt das Hersteller-Programm die Werksdatei an.

## Bauen

Wie in [README.md](README.md) (JieLi-Toolchain, AC79-SDK; auf GitHub baut CI alle drei Pakete):

```sh
python3 tools/build.py --app lxr --board smk37               # build/luxr-smk37.fwsc
python3 tools/build.py --app lxr --board smk37 --model elite # build/luxr-smk37-elite.fwsc
python3 tools/build.py --app lxr --board smk37 --model mke   # build/luxr-smk37-mke.fwsc
python3 web/make_luxr_smk37_install.py                       # build/web/luxr-smk37-install.html
```

Firmware anderer Hersteller zu installieren geschieht auf eigenes Risiko.
