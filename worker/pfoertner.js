// Cloudflare-Pförtner: nimmt Telegram-Befehle sofort an und startet den Crawler auf GitHub.
// Einrichtung: siehe worker/ANLEITUNG.md. Enthält keine Geheimnisse; die stehen in den Worker-Secrets:
//   TELEGRAM_TOKEN, TELEGRAM_CHAT_ID, GITHUB_TOKEN, WEBHOOK_SECRET

const REPO = "CherryJules/crawler";
const WORKFLOW = "crawl.yml";

const BEFEHLE = {
  "/aktualisieren": { beschreibung: "jetzt sofort suchen", antwort: "🔄 Suche gestartet – das Ergebnis kommt in etwa einer Minute." },
  "/alle": { beschreibung: "alle passenden Wohnungen nochmal schicken", antwort: "📋 Gestartet – die passenden Wohnungen kommen in etwa einer Minute." },
  "/pause": { beschreibung: "keine Wohnungen mehr schicken" },
  "/weiter": { beschreibung: "wieder Wohnungen schicken" },
  "/status": { beschreibung: "zeigt, ob ich laufe" },
};

const HILFE = "Ich verstehe diese Befehle:\n" +
  Object.entries(BEFEHLE).map(([b, { beschreibung }]) => `${b} – ${beschreibung}`).join("\n");

// Zeitkonstanter Vergleich, damit das Geheimnis nicht über Antwortzeiten erratbar ist.
function gleich(a, b) {
  const x = new TextEncoder().encode(String(a ?? ""));
  const y = new TextEncoder().encode(String(b ?? ""));
  let diff = x.length ^ y.length;
  for (let i = 0; i < Math.max(x.length, y.length); i++) diff |= (x[i] ?? 0) ^ (y[i] ?? 0);
  return diff === 0 && x.length > 0;
}

async function telegram(env, methode, daten) {
  return fetch(`https://api.telegram.org/bot${env.TELEGRAM_TOKEN}/${methode}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(daten),
  });
}

const sende = (env, text) => telegram(env, "sendMessage", { chat_id: env.TELEGRAM_CHAT_ID, text });

async function crawlerStarten(env, befehl) {
  return fetch(`https://api.github.com/repos/${REPO}/actions/workflows/${WORKFLOW}/dispatches`, {
    method: "POST",
    headers: {
      Authorization: `Bearer ${env.GITHUB_TOKEN}`,
      Accept: "application/vnd.github+json",
      "X-GitHub-Api-Version": "2022-11-28",
      "User-Agent": "wohnungs-crawler-pfoertner",
      "Content-Type": "application/json",
    },
    body: JSON.stringify({ ref: "main", inputs: { befehl } }),
  });
}

// --- Knöpfe unter den Wohnungen (die Python-Seite baut dieselben: crawler/telegram.py knoepfe) ---

const MARKIEREN = "markieren.yml";
const AKTIONEN = {
  a: { name: "angefragt", knopf: "✅ Angefragt", farbe: "success", status: "✅ Angefragt" },
  b: { name: "besichtigung", knopf: "📅 Termin", farbe: "primary", status: "📅 Besichtigung" },
  n: { name: "passt_nicht", knopf: "👎 Nein", farbe: "danger", status: "👎 Passt nicht" },
  z: { name: "zurueck", knopf: "↩️ Zurück" },
};
const STATUSZEILE = /^(✅ Angefragt|📅 Besichtigung|👎 Passt nicht) – .*\n/;

const html = (s) => s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");

function tastatur(code, id) {
  // Farben (Bot API 9.4): ältere Telegram-Apps zeigen die Knöpfe einfach grau.
  const knopf = (c) => ({ text: AKTIONEN[c].knopf, callback_data: `${c}|${id}`,
    ...(AKTIONEN[c].farbe && { style: AKTIONEN[c].farbe }) });
  if (code === "z") return { inline_keyboard: [["a", "b", "n"].map(knopf)] };
  if (code === "n") return { inline_keyboard: [[knopf("z")]] };
  return { inline_keyboard: [["a", "b", "n"].filter((c) => c !== code).map(knopf).concat(knopf("z"))] };
}

async function markieren(env, eingaben) {
  return fetch(`https://api.github.com/repos/${REPO}/actions/workflows/${MARKIEREN}/dispatches`, {
    method: "POST",
    headers: {
      Authorization: `Bearer ${env.GITHUB_TOKEN}`,
      Accept: "application/vnd.github+json",
      "X-GitHub-Api-Version": "2022-11-28",
      "User-Agent": "wohnungs-crawler-pfoertner",
      "Content-Type": "application/json",
    },
    body: JSON.stringify({ ref: "main", inputs: eingaben }),
  });
}

async function knopfdruck(env, cb) {
  const antworte = (text) => telegram(env, "answerCallbackQuery", { callback_query_id: cb.id, text });
  const msg = cb.message ?? {};
  // Der Bot ist öffentlich auffindbar: nur dein Chat darf markieren.
  if (String(msg.chat?.id) !== String(env.TELEGRAM_CHAT_ID)) return antworte("");
  const [code, id] = String(cb.data ?? "").split("|");
  if (!(code in AKTIONEN) || !id) return antworte("");

  const wer = cb.from?.first_name ?? "";
  const original = String(msg.text ?? "").replace(STATUSZEILE, "");
  const zeilen = original.split("\n");
  const start = await markieren(env, {
    aktion: AKTIONEN[code].name,
    id,
    titel: zeilen.slice(0, 2).join(" · ").slice(0, 200),
    url: zeilen.findLast((z) => /^https:\/\//.test(z)) ?? "",
    wer,
    zeit: new Date().toISOString(),
  });
  if (!start.ok) return antworte(`⚠️ Nicht gespeichert (GitHub antwortet HTTP ${start.status}).`);

  const status = AKTIONEN[code].status ? `${AKTIONEN[code].status} – ${wer}` : "";
  const neu = { chat_id: msg.chat.id, message_id: msg.message_id, reply_markup: tastatur(code, id),
    link_preview_options: { is_disabled: true } };
  if (code === "n") {  // einklappen: Anzeige bleibt zum Aufklappen da
    Object.assign(neu, { parse_mode: "HTML",
      text: `${html(status)}\n<blockquote expandable>${html(original)}</blockquote>` });
  } else {
    neu.text = status ? `${status}\n${original}` : original;
  }
  await telegram(env, "editMessageText", neu);
  return antworte(code === "z" ? "Zurückgesetzt" : "Gemerkt");
}

async function einrichten(request, env) {
  const url = new URL(request.url);
  if (!gleich(url.searchParams.get("schluessel"), env.WEBHOOK_SECRET)) {
    return new Response("Falscher Schlüssel.", { status: 403 });
  }
  const text = { "Content-Type": "text/plain; charset=utf-8" };
  if (!/^[A-Za-z0-9_-]{1,256}$/.test(env.WEBHOOK_SECRET)) {
    return new Response("❌ WEBHOOK_SECRET enthält Zeichen, die Telegram nicht erlaubt. " +
      "Erlaubt sind nur A–Z, a–z, 0–9, - und _ (keine Umlaute, Leerzeichen oder Sonderzeichen). " +
      "Bitte bei Cloudflare ändern, Deploy drücken und diese Seite mit dem neuen Geheimwort öffnen.",
      { status: 400, headers: text });
  }
  const hook = await telegram(env, "setWebhook", {
    url: `${url.origin}/telegram`,
    secret_token: env.WEBHOOK_SECRET,
    allowed_updates: ["message", "callback_query"],
  });
  if (!hook.ok) {
    const grund = (await hook.json().catch(() => ({}))).description ?? "";
    const tipp = hook.status === 401 || hook.status === 404 ? " TELEGRAM_TOKEN stimmt nicht." : "";
    return new Response(`❌ Telegram hat abgelehnt (HTTP ${hook.status}): ${grund}.${tipp}`, { status: 502, headers: text });
  }
  await telegram(env, "setMyCommands", {
    commands: Object.entries(BEFEHLE).map(([b, { beschreibung }]) => ({ command: b.slice(1), description: beschreibung })),
  });
  return new Response("✅ Fertig: Telegram schickt Befehle jetzt an den Pförtner.", { headers: text });
}

async function nachricht(request, env) {
  if (!gleich(request.headers.get("X-Telegram-Bot-Api-Secret-Token"), env.WEBHOOK_SECRET)) {
    return new Response("nein", { status: 403 });
  }
  const update = await request.json().catch(() => ({}));
  if (update.callback_query) {
    await knopfdruck(env, update.callback_query);
    return new Response("ok");
  }
  const msg = update.message ?? {};
  const befehl = (msg.text ?? "").trim().split(/\s+/)[0].split("@")[0].toLowerCase();
  // /id verrät nur dem Chat seine eigene Nummer; nötig, um eine Gruppe einzurichten.
  if (befehl === "/id" && msg.chat?.id !== undefined) {
    await telegram(env, "sendMessage", { chat_id: msg.chat.id,
      text: `Die Chat-ID hier ist: ${msg.chat.id}\nTrage sie als TELEGRAM_CHAT_ID bei GitHub und Cloudflare ein.` });
    return new Response("ok");
  }
  // Der Bot ist öffentlich auffindbar: nur dein Chat darf steuern.
  if (String(msg.chat?.id) !== String(env.TELEGRAM_CHAT_ID)) return new Response("ok");

  if (!(befehl in BEFEHLE)) {
    await sende(env, HILFE);
    return new Response("ok");
  }
  const start = await crawlerStarten(env, befehl);
  if (!start.ok) {
    await sende(env, `⚠️ Konnte die Suche nicht starten (GitHub antwortet HTTP ${start.status}). ` +
      "Ist der GitHub-Schlüssel abgelaufen?");
  } else if (BEFEHLE[befehl].antwort) {
    await sende(env, BEFEHLE[befehl].antwort);
  }
  // Immer 200, sonst schickt Telegram dieselbe Nachricht immer wieder.
  return new Response("ok");
}

export default {
  async fetch(request, env) {
    const pfad = new URL(request.url).pathname;
    if (pfad === "/einrichten") return einrichten(request, env);
    if (pfad === "/telegram" && request.method === "POST") return nachricht(request, env);
    return new Response("Wohnungs-Crawler-Pförtner läuft.", { headers: { "Content-Type": "text/plain; charset=utf-8" } });
  },

  // Cron Trigger (alle 15 Minuten): GitHubs eigener Zeitplan lässt viele Läufe ausfallen.
  async scheduled(event, env) {
    const start = await crawlerStarten(env, "");
    if (start.ok) return;
    console.error(`GitHub antwortet HTTP ${start.status}`);
    // Nur einmal am Tag warnen (07:00–07:14 UTC), sonst käme alle 15 Minuten dieselbe Nachricht.
    const zeit = new Date(event.scheduledTime);
    if (zeit.getUTCHours() === 7 && zeit.getUTCMinutes() < 15) {
      await sende(env, `⚠️ Die automatische Suche startet nicht (GitHub antwortet HTTP ${start.status}). ` +
        "Ist der GitHub-Schlüssel abgelaufen?");
    }
  },
};
