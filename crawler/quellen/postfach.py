"""Portal-Benachrichtigungen aus einem eigenen Gmail-Postfach.

Die großen Portale werden nicht ausgelesen. Stattdessen schicken sie ihre
Suchauftrags-Mails an ein Postfach nur für die Wohnungssuche, und dieses
Modul liest die Mails per IMAP. Jedes Angebot läuft danach durch denselben
Filter wie alles andere. Lässt sich eine Mail nicht zerlegen, wird sie als
Ganzes gemeldet, damit nichts verloren geht.
"""
import email
import hashlib
import email.policy
import imaplib
import os
import re
from datetime import date, timedelta
from email.message import EmailMessage
from email.utils import parseaddr
from urllib.parse import unquote

from bs4 import BeautifulSoup

from crawler.models import Angebot, zahl
from crawler.quellen import sauber

NAME = "Portal-Mails"
TAGE_ZURUECK = 3

# Absender-Domain -> (Anzeigename, Kürzel, Muster für Anzeigen-Link mit ID in Gruppe 1,
#                     Vorlage für den sauberen Link; None = gefundenen Link übernehmen)
PORTALE = {
    "immobilienscout24.de": ("ImmoScout24", "is24",
                             r"(?:immobilienscout24\.de|push\.search\.is24\.de/email)/expose/(\d+)",
                             "https://www.immobilienscout24.de/expose/{}"),
    "immowelt.de": ("Immowelt", "iw",
                    r"immowelt\.(?:de|at)/expose/([0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}|[A-Za-z0-9]+)",
                    "https://www.immowelt.de/expose/{}"),
    "immonet.de": ("Immonet", "in", r"immonet\.de/angebot/(\d+)", "https://www.immonet.de/angebot/{}"),
    "kleinanzeigen.de": ("Kleinanzeigen", "ka", r"kleinanzeigen\.de/s-anzeige/[^/?#]+/(\d+)(?:-\d+)*", None),
    "wg-gesucht.de": ("WG-Gesucht", "wgg", r"wg-gesucht\.de/(?:[a-z]{2}/)?[^/?#\s\"]+?\.(\d{5,})\.html", None),
}

_EURO = re.compile(r"(\d{1,3}(?:\.\d{3})+(?:,\d{1,2})?|\d+(?:,\d{1,2})?)\s*(?:€|eur\b)", re.I)
_ZIMMER = re.compile(r"(\d+(?:,\d)?)\s*(?:-\s*)?(?:zimmer|zi\b|zi\.)", re.I)
_KONTO_MAIL = re.compile(r"bestätig|willkommen|registrier|passwort|konto|anmeld|verifizier|aktivier|"
                         r"newsletter|datenschutz|sicherheit|e-mail-adresse|"
                         r"erwartung|umfrage|feedback|zufrieden|bewerte|meinung", re.I)
_FLAECHE = re.compile(r"(\d+(?:,\d+)?)\s*(?:m²|m2\b|qm\b)", re.I)


def _portal(absender: str):
    domain = parseaddr(absender)[1].rsplit("@", 1)[-1].lower()
    for endung, daten in PORTALE.items():
        if domain == endung or domain.endswith("." + endung):
            return daten
    return None


def _ziel(href: str, muster: str, vorlage: str | None = None) -> tuple[str, str] | None:
    """(Anzeigen-ID, sauberer Link), auch aus Tracking-Links, in denen das Ziel kodiert steckt."""
    for _ in range(3):
        treffer = re.search(muster, href)
        if treffer:
            link = vorlage.format(treffer.group(1)) if vorlage else "https://www." + treffer.group(0)
            return treffer.group(1), link
        href = unquote(href)
    return None


def _ziel_id(href: str, muster: str) -> str | None:
    ziel = _ziel(href, muster)
    return ziel[0] if ziel else None


def _preise(text: str, unbeschriftet_kalt: bool = False) -> tuple[float | None, float | None]:
    """(kaltmiete, gesamtmiete).

    Kaltmiete nur, wenn der Betrag eindeutig so beschriftet ist. Ein unbeschrifteter
    Betrag landet bei der Gesamtmiete: damit wird nichts aussortiert, die Nachricht
    bekommt nur den Hinweis "nur Warmmiete bekannt". Ausnahme: Portale, deren Mails
    unbeschriftet die Kaltmiete zeigen (ImmoScout24), mit unbeschriftet_kalt=True.
    Kaution, Provision, Kaufpreis und Suchgrenzen ("bis 1.000 €") werden übersprungen."""
    kalt = warm = None
    for treffer in _EURO.finditer(text):
        vorher = text[max(0, treffer.start() - 14):treffer.start()].lower()
        nachher = text[treffer.end():treffer.end() + 14].lower()
        if re.search(r"kaution|provision|kauf", vorher) or re.search(r"\b(bis|ab)\s*$", vorher):
            continue
        betrag = zahl(treffer.group(1))
        beschriftet_warm = re.search(r"warm|gesamt|inkl", vorher) or re.match(r"\s*(warm|gesamt|inkl)", nachher)
        if re.search(r"kalt|netto|grundmiete", vorher) or re.match(r"\s*(kalt|netto|grundmiete)", nachher) \
                or (unbeschriftet_kalt and not beschriftet_warm):
            kalt = kalt if kalt is not None else betrag
        else:
            warm = warm if warm is not None else betrag
    return kalt, warm


def _plz(text: str) -> str | None:
    """Lübecker Postleitzahl, "23570" für Travemünde (wird aussortiert), oder "235xx",
    wenn nur "Lübeck" dasteht. None heißt: kein Hinweis auf Lübeck. Portal-Mails nennen
    immer den Ort, so ein Angebot liegt also woanders (z. B. wenn im Suchauftrag der Ort fehlt)."""
    treffer = re.search(r"\b(235\d\d)\b", text)
    if treffer:
        return treffer.group(1)
    if re.search(r"travemünde|travemuende", text, re.I):
        return "23570"
    if re.search(r"lübeck|luebeck", text, re.I):
        return "235xx"
    return None


def _kennung(nachricht: EmailMessage) -> str:
    roh = "|".join(str(nachricht.get(k, "")) for k in ("Message-ID", "Date", "From", "Subject"))
    return hashlib.sha1(roh.encode("utf-8", "replace")).hexdigest()[:16]


def _mail_meldung(nachricht: EmailMessage, name: str, text: str = "") -> Angebot:
    return Angebot(quelle=name, id=f"mail:{_kennung(nachricht)}",
                   titel=sauber(str(nachricht.get("Subject", ""))),
                   url="https://mail.google.com/", text=text)


def _block(link, alle_ids: set[str], muster: str):
    """Steigt vom Link nach oben, solange der Block nur diese eine Anzeige enthält."""
    eigene = _ziel_id(link.get("href", ""), muster)
    block = link
    while block.parent is not None and block.parent.name not in ("body", "[document]"):
        ids = {_ziel_id(a.get("href", ""), muster) for a in block.parent.find_all("a", href=True)}
        ids &= alle_ids
        if ids - {eigene} or len(block.parent.get_text(" ", strip=True)) > 800:
            break
        block = block.parent
    return block


def aus_mail(nachricht: EmailMessage) -> list[Angebot]:
    portal = _portal(nachricht.get("From", ""))
    if portal is None:
        return []
    name, kuerzel, muster, vorlage = portal
    teil = nachricht.get_body(preferencelist=("html", "plain"))
    inhalt = teil.get_content() if teil else ""
    suppe = BeautifulSoup(inhalt if "<" in inhalt else f"<pre>{inhalt}</pre>", "html.parser")

    links = [(a, _ziel_id(a.get("href", ""), muster)) for a in suppe.find_all("a", href=True)]
    alle_ids = {i for _, i in links if i}
    # Oft ist der erste Link nur ein Bild; als Titel zählt der längste Linktext derselben Anzeige.
    titel: dict[str, str] = {}
    for link, anzeige in links:
        if anzeige and len(t := sauber(link.get_text(" "))) > len(titel.get(anzeige, "")):
            titel[anzeige] = t
    angebote, gesehen = [], set()
    fremde_orte = False
    for link, anzeige in links:
        if not anzeige or anzeige in gesehen:
            continue
        gesehen.add(anzeige)
        text = sauber(_block(link, alle_ids, muster).get_text(" "))
        plz = _plz(text)
        if plz is None:
            fremde_orte = True
            continue
        kalt, warm = _preise(text, unbeschriftet_kalt=(kuerzel == "is24"))
        zimmer = _ZIMMER.search(text)
        flaeche = _FLAECHE.search(text)
        angebote.append(Angebot(
            quelle=name,
            id=f"{kuerzel}:{anzeige}",
            titel=titel.get(anzeige, ""),  # nicht der Betreff: der beschreibt die Suche, nicht die Wohnung
            url=_ziel(link["href"], muster, vorlage)[1],
            adresse="",
            plz=plz,
            zimmer=zahl(zimmer.group(1)) if zimmer else None,
            flaeche=zahl(flaeche.group(1)) if flaeche else None,
            kaltmiete=kalt,
            gesamtmiete=warm,
            text=text,
        ))

    if not angebote:
        if fremde_orte:
            return []  # Angebote erkannt, aber keins in Lübeck
        if _KONTO_MAIL.search(str(nachricht.get("Subject", ""))):
            return []  # Konto-Mails (Bestätigung, Willkommen, Passwort) sind keine Wohnungen
        if kuerzel == "ka" and not re.search(r"suchauftrag|treffer|anzeige|wohnung", str(nachricht.get("Subject", "")), re.I):
            return []  # Kleinanzeigen-Alltag (Chat, Kauf, Verkauf) kommt per Weiterleitung mit
        # Format unbekannt: die Mail selbst melden statt sie zu verschlucken.
        angebote.append(_mail_meldung(nachricht, name, sauber(suppe.get_text(" "))[:500]))
    return angebote


def alle_aus_mails(nachrichten) -> list[Angebot]:
    """Eine Mail, die sich nicht lesen lässt, wird als Ganzes gemeldet, statt die anderen zu blockieren."""
    angebote = []
    for nachricht in nachrichten:
        try:
            angebote += aus_mail(nachricht)
        except Exception:
            portal = _portal(str(nachricht.get("From", "")))
            if portal:
                angebote.append(_mail_meldung(nachricht, portal[0]))
    return angebote


def aktiv() -> bool:
    return bool(os.environ.get("GMAIL_ADRESSE") and os.environ.get("GMAIL_APP_PASSWORT"))


def abrufen(session) -> list[Angebot]:
    seit = (date.today() - timedelta(days=TAGE_ZURUECK)).strftime("%d-%b-%Y")
    nachrichten = []
    with imaplib.IMAP4_SSL("imap.gmail.com", timeout=30) as imap:
        imap.login(os.environ["GMAIL_ADRESSE"], os.environ["GMAIL_APP_PASSWORT"])
        imap.select("INBOX", readonly=True)
        _, daten = imap.search(None, "SINCE", seit)
        for nummer in daten[0].split():
            _, teile = imap.fetch(nummer, "(BODY.PEEK[])")
            roh = next((t[1] for t in teile if isinstance(t, tuple)), None)
            if roh:
                nachrichten.append(email.message_from_bytes(roh, policy=email.policy.default))
    return alle_aus_mails(nachrichten)


def details_abrufen(session, a: Angebot) -> Angebot:
    return a  # die Portalseiten selbst werden bewusst nicht abgerufen
