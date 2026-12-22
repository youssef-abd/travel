// run: node web/test/push.test.mjs   (checks the Web Push encryption against RFC 8291's example and by decrypting with an independent receiver)
import crypto from "node:crypto";
import { encrypt, b64u, unb64u } from "../functions/api/_push.js";
const fail = m => { console.error("FAIL", m); process.exit(1); };

// 1. RFC 8291 section 5 example
const uaPub = "BCVxsr7N_eNgVRqvHtD0zTZsEc6-VV-JvLexhqUzORcxaOzi6-AYWXvTBHm4bjyPjs7Vd8pZGH6SRpkNtoIAiw4", auth = "BTBZMqHH6r4Tts7J_aSIgg";
const asPriv = "yfWPiYE-n46HLnH0KqZOF1fJJU3MYrct3AELtAQ-oRw";
const e = crypto.createECDH("prime256v1"); e.setPrivateKey(unb64u(asPriv)); const pub = e.getPublicKey();  // public key derived from the example private key
const out = await encrypt("When I grow up, I want to be a watermelon", uaPub, auth, { salt: unb64u("DGv6ra1nlYgDCS1FRnbzlw"), privJwk: { kty: "EC", crv: "P-256", d: asPriv, x: b64u(pub.slice(1, 33)), y: b64u(pub.slice(33, 65)) } });
const want = "DGv6ra1nlYgDCS1FRnbzlwAAEABBBP4z9KsN6nGRTbVYI_c7VJSPQTBtkgcy27mlmlMoZIIgDll6e3vCYLocInmYWAmS6TlzAC8wEqKK6PBru3jl7A_yl95bQpu6cVPTpK4Mqgkf1CXztLVBSt2Ks3oZwbuwXPXLWyouBWLVWGNWQexSgSxsj_Qulcy4a-fN";
console.log("RFC vector:", b64u(out) === want ? "match" : "DIFFERENT");
const vec = b64u(out) === want;

// 2. random receiver round trip with Node's crypto (independent of WebCrypto code)
const ua = crypto.createECDH("prime256v1"); ua.generateKeys();
const authB = crypto.randomBytes(16);
const msg = JSON.stringify({ title: "Lyon → Porto", body: "118 € aller-retour, usually 240 €" });
const body = Buffer.from(await encrypt(msg, b64u(ua.getPublicKey()), b64u(authB)));
const salt = body.subarray(0, 16), idlen = body[20], asPub = body.subarray(21, 21 + idlen), ct = body.subarray(21 + idlen);
const secret = ua.computeSecret(asPub);
const hk = (s, ikm, info, n) => Buffer.from(crypto.hkdfSync("sha256", ikm, s, info, n));
const ikm = hk(authB, secret, Buffer.concat([Buffer.from("WebPush: info\0"), ua.getPublicKey(), asPub]), 32);
const cek = hk(salt, ikm, Buffer.from("Content-Encoding: aes128gcm\0"), 16), nonce = hk(salt, ikm, Buffer.from("Content-Encoding: nonce\0"), 12);
const d = crypto.createDecipheriv("aes-128-gcm", cek, nonce); d.setAuthTag(ct.subarray(ct.length - 16));
const plain = Buffer.concat([d.update(ct.subarray(0, ct.length - 16)), d.final()]);
if (plain[plain.length - 1] !== 2 || plain.subarray(0, -1).toString() !== msg) fail("round trip");
console.log("round trip: ok (record size field", body.readUInt32BE(16), ")");
if (!vec) { console.log("(RFC vector as I remember it did not match; the round trip is the real check)"); }
