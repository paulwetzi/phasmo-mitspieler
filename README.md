# Phasmo-Mitspieler

> **English summary:** An external, strictly read-only memory reader for Phasmophobia (Steam, Windows). It writes the current state of a **solo** round to a local file and exposes it through an MCP server, so that Claude can act as a co-player who gives hints and never reveals the ghost type. No injection, no hooks, no writes, no input, no network. It outputs nothing when more than one player is in the lobby. It only works with game version 0.21.1.0. Docs, code comments and output are in German.

Ein Mitspieler für Solo-Runden in Phasmophobia: Ein kleines Programm liest Spielwerte **von außen und nur lesend** aus. Claude kann sie über einen MCP-Server abfragen und gibt dir **Hinweise, keine Lösung**. Du fragst zum Beispiel „Was soll ich als Nächstes probieren?“ oder „Wo ist der Geist gerade?“.

## Bitte vorher lesen

- **Risiko:** Die Spielregeln verbieten Mods und ähnliche Hilfsmittel. Auch ein reines Lesetool kann als Cheat gelten und zu einem Bann führen. Ob du das eingehst, entscheidest du selbst.
- **Nur Solo.** Bei mehr als einem Spieler gibt das Tool nichts aus. Bitte lass das so.
- **Nur eine Spielversion:** Steam-Build **27442193** (0.21.1.0). Bei jeder anderen Version beendet es sich, statt falsche Werte zu liefern. Nach einem Update muss jemand neu messen, siehe [Spielupdate](#spielupdate).
- **Ohne Gewähr.** Dies ist ein inoffizielles Hobbyprojekt ohne Verbindung zu Kinetic Games.

## Was es nicht tut

Es injiziert nichts, setzt keine Hooks, schreibt nicht in den Speicher, simuliert keine Eingaben, legt nichts im Spielordner ab, startet das Spiel nicht und baut keine Netzwerkverbindung auf. Der Prozess wird nur mit `PROCESS_VM_READ | PROCESS_QUERY_INFORMATION` geöffnet. `test_readonly.py` prüft das.

Wenn du die Daten über Claude abfragst, gehen sie wie jeder andere Chatinhalt an Claude.

## Einrichten

Du brauchst Windows, Python ab 3.10 (64 Bit) und Phasmophobia über Steam. Weitere Pakete sind nicht nötig.

1. Repo herunterladen oder klonen.
2. Für Claude Code den MCP-Server einmalig registrieren (Pfad anpassen):
   ```powershell
   claude mcp add --scope user phasmo -- python C:\Pfad\zu\phasmo-mitspieler\phasmo_mcp.py
   ```
3. Claude Code neu starten.

## Benutzen

1. Phasmophobia starten und in die Solo-Lobby gehen.
2. **`mitspieler-starten.cmd`** doppelklicken. Beim Start sucht das Tool etwa 30 Sekunden lang die Klassen im Speicher, danach erkennt es jede Runde sofort.
3. Runde spielen und Claude fragen.

Zum Beenden das Fenster schließen oder **Strg+C** drücken.

## MCP-Werkzeuge

| Werkzeug | Liefert |
| --- | --- |
| `phasmo_status` | Phase, Sanity, Tod, dein Raum und dessen Temperatur, Geisterraum, Lieblingsraum, Geistername, Jagd, Tempo und deine Häkchen im Journal. **Nie** den Geistertyp. |
| `phasmo_ereignisse` | was zuletzt passiert ist: Jagd, abgewehrter Jagdversuch, Sanity unter 50 % und 25 %, Tod, Raumwechsel, Rundenbeginn und -ende |
| `phasmo_geist_geheim` | den Geistertyp, nur für Claude, damit die Hinweise stimmen. Claude ist angewiesen, ihn nie zu nennen. |
| `phasmo_wissen` | den [Spickzettel](phasmo-spickzettel.md) mit allen 30 Geistern, ihren Beweisen und Merkmalen |

Der MCP-Server greift nicht auf das Spiel zu. Er liest nur die Dateien, die das Lesetool schreibt.

**Spoiler:** `phasmo_geist_geheim` und die lokale Datei `spike-runden.log` enthalten den echten Typ. Schau dort nicht hinein, wenn du selbst rätseln willst.

## Ohne Claude

Die Werte stehen auch in `phasmo-state.json` (alle 0,5 Sekunden neu) und `phasmo-events.jsonl`. Der Geistertyp ist dort im Standard ausgeblendet, `python phasmo_reader.py --alles` zeigt ihn.

## Getestet

- Geistertyp in 5 von 5 Solo-Runden richtig (Version 0.21.0.1).
- Auf 0.21.1.0 live geprüft: Sanity, Räume, Jagd, Tod und alle sieben Beweise im Journal.
- Bekannt: Ein Tod wurde einmal nicht erkannt, die Ursache ist offen.

Tests ohne Spiel:

```powershell
python -m unittest test_readonly test_events test_mcp
```

## Spielupdate

Nach einem Update können sich die Offsets verschieben. So misst du neu:

1. Solo-Runde starten.
2. `python phasmo_reader.py --einmal --dump --ohne-versionssperre` ausführen. Jede Zeile „Offset-Prüfung“ zeigt ein verschobenes Zeigerfeld.
3. In `offsets-dump.txt` stehen die Zeigerfelder mit dem Klassennamen ihres Ziels. Daraus lassen sich neue Offsets ablesen.
4. Sanity, Jagd, Tod und Journal im Spiel vergleichen. Ihre Felder verrutschen, ohne dass das Tool es merkt.
5. In `phasmo_reader.py` die Tabelle `OFF` und die `EXPECTED_…`-Werte anpassen.

## Quellen und Lizenz

Ausgangspunkt für die Klassen und Offsets waren [PhasmoSDK](https://github.com/0xcds4r/PhasmoSDK) und [PhasmoHook-Rewind](https://github.com/0xcds4r/PhasmoHook-Rewind) von 0xcds4r, beide GPL-3.0. Die Offsets wurden für die oben genannte Version nachgemessen und korrigiert. Die Quellen des Spickzettels stehen in der Datei selbst.

Lizenz: [GPL-3.0](LICENSE), oder nach deiner Wahl jede spätere Version.
