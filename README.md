# Wohnungs-Crawler Lübeck

Prüft alle 15 Minuten die Wohnungsangebote von **TRAVE**, **NEUE LÜBECKER**, **Lübecker Bauverein**, **VBL**, **Wentzel Dr.**, **Bergerhoff Immobilien** und **Semmelhaack** – und auf Wunsch die Suchauftrags-Mails der großen Portale – und schickt jede neue passende Wohnung als Telegram-Nachricht aufs Handy.

**Gesucht wird:** Lübeck (PLZ 235xx, ohne Travemünde) · mindestens 3 Zimmer · ab 70 m² · höchstens 1.212 € bruttokalt (Kaltmiete + kalte Nebenkosten) · ohne WBS · ohne Vonovia · ohne ausdrückliches Tierverbot. Markiert werden: 🐾 Haustiere erlaubt, 🚗 Stellplatz möglich, 🌿 Balkon/Terrasse/Garten. Dazu, wenn in der Anzeige angegeben: 📍 Stadtteil, Etage und Aufzug, frei ab, Kaution.
Fehlen in einer Anzeige Angaben (z. B. Nebenkosten), kommt sie trotzdem – mit einem ⚠️-Hinweis.

ImmoScout24, Immowelt, Kleinanzeigen und WG-Gesucht werden **nicht** ausgelesen. Stattdessen schicken sie ihre Suchauftrags-Mails an ein eigenes Gmail-Postfach, das der Crawler liest (Schritt 5 und [PORTALE.md](PORTALE.md)).

## Einrichtung (einmalig, ca. 10 Minuten)

### 1. Telegram-Bot anlegen
1. In Telegram den Kontakt **@BotFather** öffnen und `/newbot` schicken.
2. Einen Namen (z. B. „Wohnungssuche Lübeck“) und einen Benutzernamen, der auf `bot` endet, vergeben.
3. BotFather schickt dir ein **Token** (sieht aus wie `123456789:ABC…`). Das ist wie ein Passwort – nicht weitergeben.
4. Deinen neuen Bot in Telegram öffnen und ihm „Hallo“ schreiben.

### 2. Chat-ID herausfinden
Im Browser diese Adresse öffnen (Token einsetzen):
`https://api.telegram.org/bot<DEIN-TOKEN>/getUpdates`
Dort steht bei `"chat":{"id": …}` eine Zahl – das ist deine Chat-ID.
(Alternativ auf dem PC: `python -m crawler.chat_id <DEIN-TOKEN>`.)

### 3. Beides bei GitHub hinterlegen
Im Repo auf GitHub: **Settings → Secrets and variables → Actions → New repository secret**
- Name `TELEGRAM_TOKEN`, Wert: das Token
- Name `TELEGRAM_CHAT_ID`, Wert: die Chat-ID

### 4. (Optional) Portal-Mails einsammeln
1. Eine **eigene Gmail-Adresse nur für die Wohnungssuche** anlegen.
2. Dort die **Bestätigung in zwei Schritten** einschalten (Google-Konto → Sicherheit).
3. Unter Google-Konto → Sicherheit → **App-Passwörter** ein Passwort mit dem Namen „Crawler“ erzeugen (16 Zeichen).
4. Bei GitHub zwei weitere Secrets anlegen:
   - `GMAIL_ADRESSE`: die neue Adresse
   - `GMAIL_APP_PASSWORT`: das App-Passwort (ohne Leerzeichen)
5. Auf den Portalen die Suchaufträge mit dieser Adresse anlegen (siehe [PORTALE.md](PORTALE.md)).

Der Crawler liest nur Mails der Portale aus den letzten 3 Tagen und verändert nichts im Postfach.

### Optional: fertiger Anfragetext
Wenn das Secret `ANFRAGE_VORLAGE` gesetzt ist, kommt nach jeder neuen Wohnung eine zweite Nachricht mit deinem ausgefüllten Anfragetext zum Kopieren. Platzhalter im Text:
- `{wohnung}` → z. B. „3-Zimmer-Wohnung (Moislinger Allee 12)“
- `{zimmer}`, `{adresse}`, `{titel}`

Persönliche Angaben (Namen, Telefon) gehören nur in das Secret, nie ins Repo.

### 5. Starten
Im Repo auf **Actions → „Wohnungen prüfen“ → Run workflow** klicken. Nach etwa einer Minute kommen die aktuell passenden Wohnungen aufs Handy. Danach läuft alles automatisch alle 15 Minuten.

## Gut zu wissen
- **Steuern per Telegram:** `/aktualisieren` (sofort suchen), `/alle` (alle passenden Wohnungen nochmal schicken), `/pause`, `/weiter`, `/status`. Ohne Pförtner antwortet der Bot beim nächsten Lauf (bis zu 15 Minuten), mit Pförtner sofort – Einrichtung: [worker/ANLEITUNG.md](worker/ANLEITUNG.md).
- **Knöpfe unter jeder Wohnung** (nur mit Pförtner): ✅ Angefragt, 📅 Besichtigung, 👎 Passt nicht (klappt die Nachricht ein), ↩️ Rückgängig. Gespeichert in `data/markierungen/`; der Wochenbericht listet die Anfragen und Besichtigungen der Woche, `/alle` überspringt „Passt nicht“.
- **Gemeinsame Gruppe:** Bot in eine Telegram-Gruppe aufnehmen, dort `/id` schreiben und die Nummer als `TELEGRAM_CHAT_ID` eintragen (siehe [worker/ANLEITUNG.md](worker/ANLEITUNG.md)).
- GitHub startet die Läufe manchmal ein paar Minuten später als geplant.
- **Jeden Sonntag gegen 18 Uhr** kommt ein 💚 Wochenbericht: ob alles läuft und wie viele Treffer es gab.
- Bei Portal-Mails ist der Preis oft nicht als „kalt“ oder „warm“ beschriftet. Solche Angebote kommen mit dem Hinweis „nur Warmmiete bekannt“ – bitte selbst nachrechnen.
- Funktioniert eine Vermieterseite zweimal hintereinander nicht, bekommst du eine ⚠️-Warnung (und ein ✅, sobald sie wieder geht).
- **Intervall ändern:** in `.github/workflows/crawl.yml` die Zeile `cron`. Solange das Repo öffentlich ist, sind die GitHub-Minuten kostenlos; bei einem privaten Repo bitte auf 30 Minuten zurückgehen.
- **Kriterien ändern:** `crawler/filter.py` (`MAX_BRUTTOKALT`, `MIN_ZIMMER`).
- Genossenschaftsanteile werden in der Nachricht angezeigt, damit du die Kosten vorab kennst.

## Entwicklung
```
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\python -m pytest
```
