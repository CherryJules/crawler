"""Zeigt die Chat-ID an, nachdem du deinem Bot eine Nachricht geschrieben hast.

Aufruf:  python -m crawler.chat_id <BOT-TOKEN>
"""
import sys

import requests


def main() -> int:
    if len(sys.argv) != 2:
        print(__doc__)
        return 2
    daten = requests.get(f"https://api.telegram.org/bot{sys.argv[1]}/getUpdates", timeout=20).json()
    if not daten.get("ok"):
        print("Token ungültig?", daten.get("description"))
        return 1
    chats = {u["message"]["chat"]["id"]: u["message"]["chat"].get("first_name", "")
             for u in daten["result"] if "message" in u}
    if not chats:
        print("Keine Nachricht gefunden. Schreib deinem Bot zuerst „Hallo“ und starte das hier erneut.")
        return 1
    for chat_id, name in chats.items():
        print(f"Chat-ID: {chat_id}  ({name})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
