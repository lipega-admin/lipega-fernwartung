# LIPEGA Fernwartung

Angepasster Client auf Basis von [RustDesk](https://github.com/rustdesk/rustdesk) (AGPL-3.0) für die
Fernwartung im LIPEGA HelpDesk. Dieser Quellcode ist nach AGPL-3.0 öffentlich.

## Änderungen gegenüber RustDesk
- `res/lipega/lipega.json`: fest eingebaute Konfiguration (Name, Server `support.lipega.org`, öffentlicher Schlüssel,
  nur eingehende Verbindungen, Annahme per Klick, Einstellungen ausgeblendet)
- `src/common.rs`: `load_custom_client` / `read_custom_client` wenden nur diese eingebaute Konfiguration an;
  URL-Schema ohne Leerzeichen (`lipega-fernwartung://`)
- Symbole (`res/`, `flutter/assets/icon.svg`, `flutter/windows/runner/resources/app_icon.ico`, `flutter/macos/Runner/AppIcon.icns`)
- Name in `flutter/windows/runner/Runner.rc` und `flutter/macos/Runner/Info.plist`
- Design: dunkles Design fest, Farben auf LIPEGA-Grün/-Blau (`flutter/lib/common.dart`);
  Annahmefenster mit HelpDesk-Symbol und grünem Kopf (`flutter/lib/desktop/pages/server_page.dart`)
- Startseite: Passwortfeld bei Annahme per Klick ausgeblendet, Einstellungsmenü aus
  (`flutter/lib/desktop/pages/desktop_home_page.dart`); Hinweistext in `src/lang/de.rs`, `src/lang/en.rs`
- Startseite: LIPEGA-Logo (`flutter/assets/logo.png`, wegen `*png` in `.gitignore` mit `git add -f`), darunter
  „Fernwartung“ und eigene Version (`kLipegaVersion` in `flutter/lib/common.dart`); ID mittig im Rahmen;
  ⓘ in der Fußzeile neben dem Status (`connection_page.dart`)
- EXE: Name `LIPEGA-Fernwartung.exe`, DMG `LIPEGA-Fernwartung-macos-<arch>.dmg`; Dateibeschreibung und Produktname
  „LIPEGA Fernwartung“ (`Cargo.toml`, `libs/portable/Cargo.toml`)
- „Powered by RustDesk“ ausgeblendet; stattdessen ⓘ → Seite „Über“ mit Herkunft (RustDesk, Purslane Tech),
  Lizenz (AGPL-3.0, ohne Gewährleistung) und Link auf dieses Repository (`flutter/lib/desktop/pages/desktop_setting_page.dart`)
- Einstellungen: nur „Über“, ohne Menü links; Konto abgeschaltet (`disable-account`)
- HelpDesk-Anbindung `src/lipega.rs`: Zeichen aus dem Dateinamen (`LIPEGA-Fernwartung-<zeichen>.exe`) bzw. aus dem
  App-Link `lipega-fernwartung://zeichen/<zeichen>` (macOS, `flutter/lib/common.dart`); meldet jede Minute die ID an
  `support.lipega.org/fernwartung/melden`, Beginn/Ende angenommener Verbindungen an `/fernwartung/sitzung`
  (Haken in `src/server.rs`, `src/server/connection.rs`)
- `.github/workflows/lipega-build.yml`: Build nur Windows x64 und macOS mit Apple-Chip (kein Intel-Mac), erzeugt mit `res/lipega/workflow_erzeugen.py`
- Automatisch startende Upstream-Workflows entfernt

## Bauen
GitHub → Actions → „LIPEGA Fernwartung bauen“ → Run workflow. Ergebnisse unter *Artifacts*.

## Upstream übernehmen
```
git fetch upstream && git merge upstream/master
python3 res/lipega/workflow_erzeugen.py
```
