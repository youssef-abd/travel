import { J, okKey } from "./_lib.js";
import { sendAll, vapidPublic } from "./_push.js";
// the phone's push subscription. GET -> public VAPID key | POST json subscription | POST ?test=1 sends a test notification | DELETE ?endpoint=
export async function onRequest({ request, env }) {
  if (!okKey(request, env)) return J({ error: "key" }, 401);
  const url = new URL(request.url);
  if (!env.VAPID_KEYS) return J({ error: "push keys not set up" }, 503);
  if (request.method === "GET") {
    const { n } = await env.DB.prepare("SELECT COUNT(*) AS n FROM subs").first();
    return J({ key: vapidPublic(env), subs: n });
  }
  if (request.method === "DELETE") { await env.DB.prepare("DELETE FROM subs WHERE endpoint = ?").bind(url.searchParams.get("endpoint") || "").run(); return J({ ok: true }); }
  if (request.method !== "POST") return J({ error: "method" }, 405);
  if (url.searchParams.get("test")) {
    const r = await sendAll(env, { title: "Travel. alerts are on", body: "You will get a message here when a cheap trip shows up.", url: "/#deals", tag: "test" });
    return J({ ok: r.sent > 0, ...r });
  }
  const s = await request.json();
  const k = s && s.keys;
  if (!s || !/^https:\/\//.test(s.endpoint || "") || !k || !k.p256dh || !k.auth) return J({ error: "bad subscription" }, 400);
  const { n } = await env.DB.prepare("SELECT COUNT(*) AS n FROM subs").first();
  if (n >= 5) await env.DB.prepare("DELETE FROM subs WHERE endpoint = (SELECT endpoint FROM subs ORDER BY t LIMIT 1)").run();
  await env.DB.prepare("INSERT INTO subs (endpoint, p256dh, auth, t) VALUES (?, ?, ?, ?) ON CONFLICT(endpoint) DO UPDATE SET p256dh = excluded.p256dh, auth = excluded.auth, t = excluded.t")
    .bind(String(s.endpoint).slice(0, 600), String(k.p256dh).slice(0, 200), String(k.auth).slice(0, 60), Math.floor(Date.now() / 1000)).run();
  return J({ ok: true });
}
