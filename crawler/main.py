import os
import re
import sys
import time
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Callable

import requests

from crawler.filter import endfilter, extras, hinweise, vorfilter
from crawler import markierungen
from crawler.infos import infos
from crawler.quellen import alle_quellen
from crawler.state import Zustand, ZustandKaputt, laden, speichern
from crawler.befehle import abschluss, pfoertner_befehl, verarbeiten
from crawler.telegram import anfrage_text, knoepfe, nachricht_formatieren, nachrichten_holen, senden
from crawler.wochenbericht import bericht, faellig

STATE_PFAD = Path("data/state.json")
KAPUTT_PFAD = Path("data/state.kaputt.json")
WARN_AB = 2


def schluessel(a) -> str | None:
    """Straße + Hausnummer + gerundete Fläche, um dieselbe Wohnung bei zwei Anbietern zu erkennen.
    Ohne Hausnummer oder Fläche kein Schlüssel: lieber doppelt melden als falsch zusammenlegen."""
    if a.flaeche is None:
        return None
    teil = a.adresse.split(",")[0].lower()
    teil = re.sub(r"\b\d{5}\b.*", "", teil)              # PLZ und Ort abschneiden
    teil = re.sub(r"stra(ß|ss)e\b|str\.", "str", teil)
    treffer = re.match(r"(.*?)(\d+)\s*([a-z]?)\b", teil)
    if not treffer or not re.search(r"[a-zäöü]", treffer.group(1)):
        return None
    strasse = re.sub(r"[^a-zäöü]", "", treffer.group(1))
    return f"{strasse}{treffer.group(2)}{treffer.group(3)}|{round(a.flaeche)}"


def _quelle_pruefen(quelle, zustand: Zustand, sende, session) -> list:
    name = quelle.NAME
    try:
        angebote = quelle.abrufen(session)
    except Exception as fehler:  # jede Störung einer Quelle darf die anderen nicht aufhalten
        zustand.fehler[name] = zustand.fehler.get(name, 0) + 1
        print(f"{name}: {type(fehler).__name__}: {fehler}", file=sys.stderr)
        warn_ab = getattr(quelle, "WARN_AB", WARN_AB)  # eine Quelle mit häufigen Aussetzern darf später warnen
        if zustand.fehler[name] >= warn_ab and name not in zustand.gewarnt:
            sende(f"⚠️ Crawler: Quelle {name} funktioniert seit {warn_ab} Läufen nicht "
                  f"({type(fehler).__name__}). Bitte prüfen.")
            zustand.gewarnt.add(name)
        return []
    zustand.fehler[name] = 0
    if name in zustand.gewarnt:
        sende(f"✅ Crawler: Quelle {name} läuft wieder.")
        zustand.gewarnt.discard(name)
    return angebote


def lauf(quellen, zustand: Zustand, sende: Callable[[str], None], session, pause: float = 1.0,
         sichern: Callable[[Zustand], None] = lambda z: None, stumm: bool = False,
         vorlage: str = "", alle: bool = False, ausblenden: set[str] = frozenset(),
         knoepfe: Callable[[str], dict | None] = lambda angebot_id: None) -> Zustand:
    """sichern() läuft nach jeder gesendeten Nachricht, damit ein abgebrochener Lauf nichts doppelt schickt.
    stumm=True merkt sich alle aktuellen Angebote, ohne etwas zu schicken (Neustart nach kaputtem Zustand).
    vorlage: persönliche Anfrage; ausgefüllt als zweite Nachricht zum Kopieren.
    alle=True (per /alle): auch schon bekannte passende Wohnungen nochmal schicken, ohne Anfrage-Vorlage.
    ausblenden: per 👎 als unpassend markierte Wohnungen, die /alle nicht nochmal schickt.
    knoepfe(id): Telegram-Knöpfe unter der Wohnungsnachricht (nicht unter Anfrage oder Doppelt-Hinweis)."""
    zustand.gesendet_jetzt = 0
    diesmal: set[str] = set()  # dieselbe Anzeige steckt oft in mehreren Alarm-Mails
    for quelle in quellen:
        try:
            angebote = _quelle_pruefen(quelle, zustand, sende, session)
        except Exception as fehler:  # Warnung ließ sich nicht senden: nächster Lauf versucht es erneut
            print(f"Warnung für {quelle.NAME} nicht gesendet: {fehler}", file=sys.stderr)
            continue
        for angebot in angebote:
            if angebot.id in diesmal:
                continue
            diesmal.add(angebot.id)
            bekannt = angebot.id in zustand.gesehen
            if bekannt and (not alle or angebot.id in ausblenden):
                continue
            if stumm:
                zustand.gesehen.add(angebot.id)
                continue
            if not vorfilter(angebot):
                zustand.gesehen.add(angebot.id)
                continue
            try:
                angebot = quelle.details_abrufen(session, angebot)
            except Exception as fehler:
                print(f"{quelle.NAME} {angebot.id}: Details fehlen ({fehler})", file=sys.stderr)
            time.sleep(pause)
            if not endfilter(angebot):
                zustand.gesehen.add(angebot.id)
                continue
            k = schluessel(angebot)
            doppelt = k is not None and zustand.adressen.get(k, angebot.id) != angebot.id
            text = (f"↪️ Dieselbe Wohnung ({angebot.adresse}) gibt es auch bei {angebot.quelle}:\n{angebot.url}"
                    if doppelt else nachricht_formatieren(angebot, hinweise(angebot), extras(angebot), infos(angebot)))
            knopf = None if doppelt else knoepfe(angebot.id)
            try:
                sende(text, knopf) if knopf else sende(text)
            except Exception as fehler:
                print(f"Senden fehlgeschlagen für {angebot.id}: {fehler}", file=sys.stderr)
                continue
            zustand.gesehen.add(angebot.id)
            if not doppelt:
                zustand.gesendet_jetzt += 1
                if not bekannt:
                    zustand.treffer_zeiten.append(datetime.now(timezone.utc).isoformat(timespec="seconds"))
                if k:
                    zustand.adressen[k] = angebot.id
            sichern(zustand)
            if vorlage and not doppelt and not bekannt:
                try:
                    sende(anfrage_text(vorlage, angebot))
                except Exception as fehler:  # Angebot ist schon gemeldet, die Vorlage ist nur Komfort
                    print(f"Anfrage für {angebot.id} nicht gesendet: {fehler}", file=sys.stderr)
    return zustand


def main() -> int:
    token = os.environ["TELEGRAM_TOKEN"]
    chat_id = os.environ["TELEGRAM_CHAT_ID"]

    def sende(text: str, knopf: dict | None = None) -> None:
        senden(text, token, chat_id, knoepfe=knopf)

    try:
        zustand = laden(STATE_PFAD)
        # Fehlt der Zustand, obwohl schon einmal einer kaputtging, still neu anfangen.
        stumm = zustand.erster_lauf and KAPUTT_PFAD.exists()
    except ZustandKaputt:
        # Kaputte Datei beiseitelegen und neu anfangen; aktuelle Angebote still übernehmen,
        # damit nichts doppelt kommt und die Warnung nur einmal erscheint.
        STATE_PFAD.replace(KAPUTT_PFAD)
        try:
            sende("⚠️ Crawler: data/state.json war beschädigt und wurde neu angelegt "
                  "(alte Datei: data/state.kaputt.json). Aktuelle Angebote wurden still übernommen.")
        except Exception as fehler:
            print(f"Warnung nicht gesendet: {fehler}", file=sys.stderr)
        zustand, stumm = laden(STATE_PFAD), True
    quellen = alle_quellen()
    namen = [q.NAME for q in quellen]
    befehl = os.environ.get("BEFEHL", "").strip()  # vom Cloudflare-Pförtner (worker/)
    try:
        antworten = verarbeiten(zustand, nachrichten_holen(token, zustand.telegram_offset), chat_id, namen)
        if befehl:
            antworten += pfoertner_befehl(zustand, befehl, chat_id, namen)
        for antwort in antworten:
            sende(antwort)
    except Exception as fehler:  # Befehle sind Komfort; die Suche läuft trotzdem
        print(f"Telegram-Befehle nicht verarbeitet: {fehler}", file=sys.stderr)
    speichern(zustand, STATE_PFAD, date.today())
    if zustand.pausiert:
        print("Pausiert per /pause – keine Suche.")
        return 0
    markiert = markierungen.laden()
    with requests.Session() as session:
        zustand = lauf(quellen, zustand, sende, session, stumm=stumm,
                       vorlage=os.environ.get("ANFRAGE_VORLAGE", "").strip(), alle=zustand.alle_schicken,
                       ausblenden=markierungen.ausgeblendet(markiert), knoepfe=knoepfe,
                       sichern=lambda z: speichern(z, STATE_PFAD, date.today()))
    meldung = abschluss(befehl.split(" ")[0].lower(), zustand.gesendet_jetzt) if befehl else None
    if meldung:
        try:
            sende(meldung)
        except Exception as fehler:
            print(f"Abschlussmeldung nicht gesendet: {fehler}", file=sys.stderr)
    jetzt = datetime.now(timezone.utc)
    if faellig(jetzt, zustand.letzte_wochenmeldung):
        try:
            sende(bericht(zustand, namen, markiert, jetzt))
            zustand.letzte_wochenmeldung = jetzt.date().isoformat()
        except Exception as fehler:
            print(f"Wochenbericht nicht gesendet: {fehler}", file=sys.stderr)
    speichern(zustand, STATE_PFAD, date.today())
    return 0


if __name__ == "__main__":
    sys.exit(main())
