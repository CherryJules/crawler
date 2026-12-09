// Aufruf: node --test worker/pfoertner.test.mjs
import { test } from "node:test";
import assert from "node:assert/strict";
import pfoertner from "./pfoertner.js";

const env = { TELEGRAM_TOKEN: "tok", TELEGRAM_CHAT_ID: "111", GITHUB_TOKEN: "gh", WEBHOOK_SECRET: "geheim" };

function mitFetch(antworten = {}) {
  const aufrufe = [];
  globalThis.fetch = async (url, opt = {}) => {
    aufrufe.push({ url: String(url), body: opt.body ? JSON.parse(opt.body) : null, headers: opt.headers });
    const status = Object.entries(antworten).find(([teil]) => String(url).includes(teil))?.[1] ?? 200;
    return new Response(status === 204 ? null : "{}", { status });
  };
  return aufrufe;
}

function telegram(text, { chat = 111, secret = "geheim" } = {}) {
  return new Request("https://p.example/telegram", {
    method: "POST",
    headers: { "X-Telegram-Bot-Api-Secret-Token": secret, "Content-Type": "application/json" },
    body: JSON.stringify({ update_id: 1, message: { chat: { id: chat }, text } }),
  });
}

const ctx = { waitUntil() {} };

test("aktualisieren startet GitHub und antwortet sofort", async () => {
  const a = mitFetch({ "api.github.com": 204 });
  const r = await pfoertner.fetch(telegram("/aktualisieren"), env, ctx);
  assert.equal(r.status, 200);
  const gh = a.find((x) => x.url.includes("api.github.com"));
  assert.match(gh.url, /repos\/CherryJules\/crawler\/actions\/workflows\/crawl\.yml\/dispatches$/);
  assert.deepEqual(gh.body, { ref: "main", inputs: { befehl: "/aktualisieren" } });
  assert.equal(gh.headers.Authorization, "Bearer gh");
  const tg = a.find((x) => x.url.includes("sendMessage"));
  assert.equal(tg.body.chat_id, "111");
  assert.match(tg.body.text, /Suche/);
});

test("status startet GitHub ohne eigene Antwort", async () => {
  const a = mitFetch({ "api.github.com": 204 });
  await pfoertner.fetch(telegram("/Status@MeinBot"), env, ctx);
  assert.deepEqual(a.find((x) => x.url.includes("github")).body.inputs, { befehl: "/status" });
  assert.equal(a.filter((x) => x.url.includes("sendMessage")).length, 0);
});

test("falsches Geheimnis wird abgewiesen", async () => {
  const a = mitFetch();
  const r = await pfoertner.fetch(telegram("/alle", { secret: "falsch" }), env, ctx);
  assert.equal(r.status, 403);
  assert.equal(a.length, 0);
});

test("fremder Chat wird ignoriert", async () => {
  const a = mitFetch();
  const r = await pfoertner.fetch(telegram("/alle", { chat: 999 }), env, ctx);
  assert.equal(r.status, 200);
  assert.equal(a.length, 0);
});

test("unbekannter Text bekommt Hilfe ohne GitHub", async () => {
  const a = mitFetch();
  await pfoertner.fetch(telegram("Hallo"), env, ctx);
  assert.equal(a.filter((x) => x.url.includes("github")).length, 0);
  assert.match(a.find((x) => x.url.includes("sendMessage")).body.text, /\/aktualisieren/);
});

test("GitHub-Fehler wird gemeldet", async () => {
  const a = mitFetch({ "api.github.com": 401 });
  await pfoertner.fetch(telegram("/alle"), env, ctx);
  assert.match(a.find((x) => x.url.includes("sendMessage")).body.text, /401/);
});

test("einrichten nur mit Schlüssel", async () => {
  let a = mitFetch();
  let r = await pfoertner.fetch(new Request("https://p.example/einrichten?schluessel=falsch"), env, ctx);
  assert.equal(r.status, 403);
  assert.equal(a.length, 0);
  a = mitFetch();
  r = await pfoertner.fetch(new Request("https://p.example/einrichten?schluessel=geheim"), env, ctx);
  assert.equal(r.status, 200);
  const hook = a.find((x) => x.url.includes("setWebhook"));
  assert.equal(hook.body.url, "https://p.example/telegram");
  assert.equal(hook.body.secret_token, "geheim");
  assert.ok(a.some((x) => x.url.includes("setMyCommands")));
});

test("einrichten prüft das Geheimwort und zeigt Telegrams Grund", async () => {
  let a = mitFetch();
  let r = await pfoertner.fetch(new Request("https://p.example/einrichten?schluessel=" + encodeURIComponent("Grüße!")),
    { ...env, WEBHOOK_SECRET: "Grüße!" }, ctx);
  assert.equal(r.status, 400);
  assert.match(await r.text(), /WEBHOOK_SECRET/);
  assert.equal(a.length, 0);

  globalThis.fetch = async () => new Response(JSON.stringify({ ok: false, description: "Bad Request: bad webhook" }), { status: 400 });
  r = await pfoertner.fetch(new Request("https://p.example/einrichten?schluessel=geheim"), env, ctx);
  assert.match(await r.text(), /bad webhook/);
});

const uhr = (iso) => ({ scheduledTime: Date.parse(iso), cron: "*/15 * * * *" });
const sofort = { waitUntil() {} };

test("Zeitplan startet eine normale Suche", async () => {
  const a = mitFetch({ "api.github.com": 204 });
  await pfoertner.scheduled(uhr("2026-12-09T13:15:00Z"), env, sofort);
  assert.deepEqual(a.find((x) => x.url.includes("github")).body, { ref: "main", inputs: { befehl: "" } });
  assert.equal(a.filter((x) => x.url.includes("sendMessage")).length, 0);
});

test("Zeitplan-Fehler meldet sich einmal am Morgen, sonst still", async () => {
  let a = mitFetch({ "api.github.com": 401 });
  await pfoertner.scheduled(uhr("2026-12-09T13:15:00Z"), env, sofort);
  assert.equal(a.filter((x) => x.url.includes("sendMessage")).length, 0);
  a = mitFetch({ "api.github.com": 401 });
  await pfoertner.scheduled(uhr("2026-12-09T07:00:00Z"), env, sofort);
  assert.match(a.find((x) => x.url.includes("sendMessage")).body.text, /401/);
});

const ANZEIGE = "🏠 TRAVE – 3 Zimmer, 75 m²\nHelle Wohnung <mit> Balkon\nMusterweg 1, 23560 Lübeck\nhttps://www.trave.de/x";

function klick(daten, { chat = 111, text = ANZEIGE, secret = "geheim", name = "Sophie" } = {}) {
  return new Request("https://p.example/telegram", {
    method: "POST",
    headers: { "X-Telegram-Bot-Api-Secret-Token": secret, "Content-Type": "application/json" },
    body: JSON.stringify({ update_id: 2, callback_query: { id: "cb1", data: daten, from: { first_name: name },
      message: { message_id: 55, chat: { id: chat }, text } } }),
  });
}

const knopfTexte = (aufruf) => aufruf.body.reply_markup.inline_keyboard.flat().map((k) => k.text);

test("Angefragt: speichert bei GitHub, Statuszeile oben, andere Knöpfe bleiben", async () => {
  const a = mitFetch({ "api.github.com": 204 });
  const r = await pfoertner.fetch(klick("a|trave:642"), env, ctx);
  assert.equal(r.status, 200);
  const gh = a.find((x) => x.url.includes("api.github.com"));
  assert.match(gh.url, /workflows\/markieren\.yml\/dispatches$/);
  assert.equal(gh.body.inputs.aktion, "angefragt");
  assert.equal(gh.body.inputs.id, "trave:642");
  assert.equal(gh.body.inputs.wer, "Sophie");
  assert.equal(gh.body.inputs.url, "https://www.trave.de/x");
  assert.match(gh.body.inputs.titel, /TRAVE.*Helle Wohnung/);
  assert.match(gh.body.inputs.zeit, /^\d{4}-\d\d-\d\dT/);
  const edit = a.find((x) => x.url.includes("editMessageText"));
  assert.equal(edit.body.message_id, 55);
  assert.equal(edit.body.text, "✅ Angefragt – Sophie\n" + ANZEIGE);
  assert.deepEqual(knopfTexte(edit), ["📅 Termin", "👎 Nein", "↩️ Zurück"]);
  assert.ok(a.some((x) => x.url.includes("answerCallbackQuery")));
});

test("Passt nicht klappt die Nachricht ein, Rückgängig stellt sie wieder her", async () => {
  let a = mitFetch({ "api.github.com": 204 });
  await pfoertner.fetch(klick("n|trave:642", { text: "✅ Angefragt – Julia\n" + ANZEIGE }), env, ctx);
  let edit = a.find((x) => x.url.includes("editMessageText"));
  assert.equal(edit.body.parse_mode, "HTML");
  assert.equal(edit.body.text, "👎 Passt nicht – Sophie\n<blockquote expandable>" +
    ANZEIGE.replace("<mit>", "&lt;mit&gt;") + "</blockquote>");
  assert.deepEqual(knopfTexte(edit), ["↩️ Zurück"]);

  a = mitFetch({ "api.github.com": 204 });
  await pfoertner.fetch(klick("z|trave:642", { text: "👎 Passt nicht – Sophie\n" + ANZEIGE }), env, ctx);
  assert.equal(a.find((x) => x.url.includes("github")).body.inputs.aktion, "zurueck");
  edit = a.find((x) => x.url.includes("editMessageText"));
  assert.equal(edit.body.text, ANZEIGE);
  assert.equal(edit.body.parse_mode, undefined);
  assert.deepEqual(knopfTexte(edit), ["✅ Angefragt", "📅 Termin", "👎 Nein"]);
});

test("Klick aus fremdem Chat wird ignoriert", async () => {
  const a = mitFetch();
  await pfoertner.fetch(klick("a|trave:642", { chat: 999 }), env, ctx);
  assert.equal(a.filter((x) => !x.url.includes("answerCallbackQuery")).length, 0);
});

test("Klick ohne gültiges Geheimnis wird abgewiesen", async () => {
  const a = mitFetch();
  const r = await pfoertner.fetch(klick("a|trave:642", { secret: "x" }), env, ctx);
  assert.equal(r.status, 403);
  assert.equal(a.length, 0);
});

test("GitHub-Fehler beim Klick: Hinweis, Nachricht bleibt", async () => {
  const a = mitFetch({ "api.github.com": 401 });
  await pfoertner.fetch(klick("b|trave:642"), env, ctx);
  assert.equal(a.filter((x) => x.url.includes("editMessageText")).length, 0);
  assert.match(a.find((x) => x.url.includes("answerCallbackQuery")).body.text, /401/);
});

test("/id nennt die Chat-Nummer, auch in fremden Chats", async () => {
  const a = mitFetch();
  await pfoertner.fetch(telegram("/id@MeinBot", { chat: -100123 }), env, ctx);
  const tg = a.find((x) => x.url.includes("sendMessage"));
  assert.equal(tg.body.chat_id, -100123);
  assert.match(tg.body.text, /-100123/);
  assert.equal(a.filter((x) => x.url.includes("github")).length, 0);
});

test("einrichten fordert auch Knopf-Klicks an", async () => {
  const a = mitFetch();
  await pfoertner.fetch(new Request("https://p.example/einrichten?schluessel=geheim"), env, ctx);
  assert.deepEqual(a.find((x) => x.url.includes("setWebhook")).body.allowed_updates, ["message", "callback_query"]);
});

test("Knöpfe sind eingefärbt, Zurück bleibt grau", async () => {
  const a = mitFetch({ "api.github.com": 204 });
  await pfoertner.fetch(klick("a|trave:642"), env, ctx);
  const knoepfe = a.find((x) => x.url.includes("editMessageText")).body.reply_markup.inline_keyboard.flat();
  assert.deepEqual(knoepfe.map((k) => k.style), ["primary", "danger", undefined]);
});
