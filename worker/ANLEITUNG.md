# Pförtner einrichten (sofortige Telegram-Befehle)

Ohne Pförtner liest der Bot Befehle nur alle 15 Minuten. Mit Pförtner startet
`/aktualisieren` sofort eine Suche, `/alle` schickt alle aktuell passenden
Wohnungen noch einmal, und `/pause`, `/weiter`, `/status` antworten nach etwa einer Minute.

Der Pförtner ist ein kleines, kostenloses Programm bei Cloudflare ([pfoertner.js](pfoertner.js)).
Er nimmt deine Telegram-Nachrichten an und startet den Crawler auf GitHub.

Dauer: etwa 15 Minuten. Du brauchst den **Telegram-Bot-Token** (den du bei GitHub als
`TELEGRAM_TOKEN` eingetragen hast; falls nicht mehr zur Hand: in Telegram bei **@BotFather**
→ `/mybots` → dein Bot → **API Token**) und deine **Chat-ID** (wie `TELEGRAM_CHAT_ID`).

## 1. GitHub-Schlüssel erstellen (darf nur Läufe starten)

1. Öffne <https://github.com/settings/personal-access-tokens/new>.
2. **Token name:** `Pförtner`
3. **Expiration:** 1 Jahr (danach einfach einen neuen erstellen; der Bot sagt Bescheid, wenn er abgelaufen ist).
4. **Repository access:** *Only select repositories* → `crawler`.
5. **Permissions → Repository permissions → Actions:** *Read and write*. Sonst nichts.
6. **Generate token** und den Schlüssel kopieren (er wird nur einmal angezeigt).

## 2. Pförtner bei Cloudflare anlegen

1. Kostenloses Konto anlegen: <https://dash.cloudflare.com/sign-up>
2. Links **Workers & Pages** (bzw. *Compute → Workers*) → **Create** → **Start with Hello World!**
3. Name: `wohnung-pfoertner` → **Deploy**.
4. **Edit code** → den ganzen Beispielcode löschen → den Inhalt von [pfoertner.js](pfoertner.js) einfügen → **Deploy**.
5. Zurück zum Worker → **Settings → Variables and Secrets → Add**. Vier Einträge, jeweils Typ **Secret**:

   | Name | Wert |
   |---|---|
   | `TELEGRAM_TOKEN` | Bot-Token von @BotFather |
   | `TELEGRAM_CHAT_ID` | deine Chat-ID |
   | `GITHUB_TOKEN` | der Schlüssel aus Schritt 1 |
   | `WEBHOOK_SECRET` | ein selbst ausgedachtes Geheimwort, mindestens 30 Zeichen, nur Buchstaben, Ziffern, `-` und `_` |

   → **Deploy**.

## 3. Telegram mit dem Pförtner verbinden

Die Adresse deines Workers steht oben auf der Worker-Seite, z. B.
`https://wohnung-pfoertner.DEINNAME.workers.dev`. Öffne im Browser einmal:

```
https://wohnung-pfoertner.DEINNAME.workers.dev/einrichten?schluessel=DEIN-WEBHOOK_SECRET
```

Es erscheint „✅ Fertig“. Schreib dem Bot jetzt `/status`: nach etwa einer Minute kommt die Antwort.
In Telegram erscheint außerdem ein Menü (Taste `/`) mit allen Befehlen.

## 4. Automatische Suche alle 15 Minuten

GitHubs eigener Zeitplan lässt viele Läufe ausfallen. Der Pförtner stößt die Suche deshalb selbst an:

1. Worker öffnen → **Settings → Trigger Events** (je nach Ansicht auch „Triggers“) → **Add → Cron Triggers**.
2. Bei „Cron“ eintragen: `*/15 * * * *` → **Add/Deploy**.

Ab jetzt startet alle 15 Minuten eine Suche. Klappt das Starten nicht (z. B. GitHub-Schlüssel abgelaufen),
kommt einmal am Morgen eine Warnung in Telegram.

## 5. Knöpfe unter den Wohnungen

Unter jeder neuen Wohnung erscheinen **✅ Angefragt**, **📅 Besichtigung** und **👎 Passt nicht**.
Ein Klick ändert die Nachricht sofort; gespeichert wird er etwa eine Minute später vom Workflow „Markieren“.

Einmalig nach dem Update:
1. Neuen Inhalt von [pfoertner.js](pfoertner.js) bei Cloudflare einfügen → **Deploy**.
2. Die Adresse aus Schritt 3 (`…/einrichten?schluessel=…`) noch einmal öffnen, damit Telegram auch Knopf-Klicks schickt.

## 6. Gemeinsame Gruppe (z. B. mit Mitbewohnerin)

1. In Telegram eine Gruppe anlegen, die andere Person und den Bot hinzufügen.
2. In der Gruppe `/id` schreiben. Der Bot antwortet mit einer Nummer, meist mit Minus davor (z. B. `-1001234567890`).
3. Diese Nummer (mit Minus) als `TELEGRAM_CHAT_ID` eintragen – **an zwei Stellen**:
   - GitHub: Repository → **Settings → Secrets and variables → Actions** → `TELEGRAM_CHAT_ID` → **Update**.
   - Cloudflare: Worker → **Settings → Variables and Secrets** → `TELEGRAM_CHAT_ID` ändern → **Deploy**.
4. In der Gruppe `/status` schreiben: nach etwa einer Minute antwortet der Bot dort.

Der Bot liest eure normalen Nachrichten in der Gruppe nicht mit (Telegram-Standard), nur Befehle und Knopf-Klicks.
Der Einzel-Chat mit dem Bot bekommt danach nichts mehr.

## Rückgängig machen

Worker bei Cloudflare löschen und einmal diese Adresse öffnen (Token einsetzen):
`https://api.telegram.org/botDEIN-TOKEN/deleteWebhook`. Danach liest der Bot Befehle wieder
alle 15 Minuten selbst.
