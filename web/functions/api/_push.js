// Web Push from a Worker: VAPID (RFC 8292, ES256 JWT) + aes128gcm payload encryption (RFC 8188 / 8291), WebCrypto only.
const enc = new TextEncoder();
export const b64u = u8 => btoa(String.fromCharCode(...u8)).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
export const unb64u = s => { s = s.replace(/-/g, "+").replace(/_/g, "/"); while (s.length % 4) s += "="; return Uint8Array.from(atob(s), c => c.charCodeAt(0)); };
const cat = (...a) => { const o = new Uint8Array(a.reduce((n, x) => n + x.length, 0)); let i = 0; for (const x of a) { o.set(x, i); i += x.length; } return o; };

async function hkdf(salt, ikm, info, len) {
  const k = await crypto.subtle.importKey("raw", ikm, "HKDF", false, ["deriveBits"]);
  return new Uint8Array(await crypto.subtle.deriveBits({ name: "HKDF", hash: "SHA-256", salt, info }, k, len * 8));
}

// test hooks: fixed = { salt, privJwk } reproduce the RFC 8291 example
export async function encrypt(payload, p256dh, auth, fixed = {}) {
  const ua = unb64u(p256dh), authSecret = unb64u(auth);
  let eph;
  if (fixed.privJwk) {
    const priv = await crypto.subtle.importKey("jwk", fixed.privJwk, { name: "ECDH", namedCurve: "P-256" }, true, ["deriveBits"]);
    const pubJwk = { kty: "EC", crv: "P-256", x: fixed.privJwk.x, y: fixed.privJwk.y };
    eph = { privateKey: priv, publicKey: await crypto.subtle.importKey("jwk", pubJwk, { name: "ECDH", namedCurve: "P-256" }, true, []) };
  } else eph = await crypto.subtle.generateKey({ name: "ECDH", namedCurve: "P-256" }, true, ["deriveBits"]);
  const asPub = new Uint8Array(await crypto.subtle.exportKey("raw", eph.publicKey));
  const uaKey = await crypto.subtle.importKey("raw", ua, { name: "ECDH", namedCurve: "P-256" }, false, []);
  const secret = new Uint8Array(await crypto.subtle.deriveBits({ name: "ECDH", public: uaKey }, eph.privateKey, 256));
  const ikm = await hkdf(authSecret, secret, cat(enc.encode("WebPush: info\0"), ua, asPub), 32);
  const salt = fixed.salt || crypto.getRandomValues(new Uint8Array(16));
  const cek = await hkdf(salt, ikm, enc.encode("Content-Encoding: aes128gcm\0"), 16);
  const nonce = await hkdf(salt, ikm, enc.encode("Content-Encoding: nonce\0"), 12);
  const key = await crypto.subtle.importKey("raw", cek, "AES-GCM", false, ["encrypt"]);
  const data = typeof payload === "string" ? enc.encode(payload) : payload;
  const ct = new Uint8Array(await crypto.subtle.encrypt({ name: "AES-GCM", iv: nonce }, key, cat(data, new Uint8Array([2]))));
  return cat(salt, new Uint8Array([0, 0, 0x10, 0]), new Uint8Array([asPub.length]), asPub, ct);
}

async function vapidHeader(endpoint, env) {
  const { jwk, pub } = JSON.parse(env.VAPID_KEYS);
  const key = await crypto.subtle.importKey("jwk", jwk, { name: "ECDSA", namedCurve: "P-256" }, false, ["sign"]);
  const head = b64u(enc.encode(JSON.stringify({ typ: "JWT", alg: "ES256" })));
  const body = b64u(enc.encode(JSON.stringify({ aud: new URL(endpoint).origin, exp: Math.floor(Date.now() / 1000) + 12 * 3600, sub: env.VAPID_SUBJECT || "https://travelsearch-7ro.pages.dev" })));
  const sig = new Uint8Array(await crypto.subtle.sign({ name: "ECDSA", hash: "SHA-256" }, key, enc.encode(head + "." + body)));
  return `vapid t=${head}.${body}.${b64u(sig)}, k=${pub}`;
}

export const vapidPublic = env => JSON.parse(env.VAPID_KEYS).pub;

// send one message to every stored subscription; subscriptions the push service says are gone are deleted. Returns {sent, gone, failed}
export async function sendAll(env, message) {
  const { results } = await env.DB.prepare("SELECT endpoint, p256dh, auth FROM subs").all();
  const out = { sent: 0, gone: 0, failed: 0 };
  for (const s of results) {
    try {
      const body = await encrypt(JSON.stringify(message), s.p256dh, s.auth);
      const r = await fetch(s.endpoint, { method: "POST", headers: { authorization: await vapidHeader(s.endpoint, env), "content-encoding": "aes128gcm", "content-type": "application/octet-stream", ttl: "86400", urgency: "normal" }, body });
      if (r.ok) out.sent++;
      else if (r.status === 404 || r.status === 410) { out.gone++; await env.DB.prepare("DELETE FROM subs WHERE endpoint = ?").bind(s.endpoint).run(); }
      else out.failed++;
    } catch (e) { out.failed++; }
  }
  return out;
}
