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
    allowed_updates: ["message"],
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
  const msg = update.message ?? {};
  // Der Bot ist öffentlich auffindbar: nur dein Chat darf steuern.
  if (String(msg.chat?.id) !== String(env.TELEGRAM_CHAT_ID)) return new Response("ok");

  const befehl = (msg.text ?? "").trim().split(/\s+/)[0].split("@")[0].toLowerCase();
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
