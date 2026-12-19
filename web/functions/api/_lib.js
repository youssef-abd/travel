export const J = (o, s = 200) => new Response(JSON.stringify(o), { status: s, headers: { "content-type": "application/json", "cache-control": "no-store" } });
const eq = (a, b) => { a = String(a || ""); b = String(b || ""); if (a.length !== b.length || !b) return false; let d = 0; for (let i = 0; i < a.length; i++) d |= a.charCodeAt(i) ^ b.charCodeAt(i); return d === 0; };
export const okKey = (req, env) => eq(req.headers.get("x-key"), env.ACCESS_KEY);
export const okRunner = (req, env) => eq(req.headers.get("x-runner"), env.RUNNER_SECRET);
export const rid = () => [...crypto.getRandomValues(new Uint8Array(9))].map(b => b.toString(16).padStart(2, "0")).join("");
