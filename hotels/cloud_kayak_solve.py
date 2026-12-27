"""Experiment: click Kayak's reCAPTCHA Enterprise v2 checkbox from the cloud and see what Google answers (passes / image grid / audio / 'automated queries' block). Saves res_solve_*.png + log lines SOLVE ..."""
import json, os, re, time, random
from scrapling.fetchers import StealthyFetcher
URL = "https://www.kayak.fr/hotels/lyon-c32643/2027-02-10/2027-02-12/2adults"
log = []
def say(*a):
    s = " ".join(str(x) for x in a); log.append(s); print("SOLVE", s, flush=True)
def frame(page, part):
    for f in page.frames:
        if part in f.url: return f
def state(page, tag):
    try: page.screenshot(path=f"res_solve_{tag}.png", timeout=10000)
    except Exception as e: say("shot fail", tag, str(e)[:60])
    b = frame(page, "recaptcha/enterprise/bframe"); a = frame(page, "recaptcha/enterprise/anchor")
    info = {"url": page.url[:90]}
    try: info["checked"] = a.locator("#recaptcha-anchor").get_attribute("aria-checked", timeout=2000) if a else None
    except Exception as e: info["checked"] = "ERR " + str(e)[:40]
    if b:
        try:
            txt = b.locator("body").inner_text(timeout=3000)
            info["challenge_text"] = re.sub(r"\s+", " ", txt)[:300]
            info["image_grid"] = b.locator(".rc-imageselect-challenge").count()
            info["audio_btn"] = b.locator("#recaptcha-audio-button").count()
            info["blocked"] = b.locator(".rc-doscaptcha-header").count()
        except Exception as e: info["challenge_err"] = str(e)[:60]
    say(tag, json.dumps(info, ensure_ascii=False))
def audio_answer(page, b):
    """Open the audio challenge, fetch the clip from inside Google's frame, transcribe it locally, type the answer. Returns the text typed (or None)."""
    b.locator("#recaptcha-audio-button").click(timeout=5000); time.sleep(5)
    if b.locator(".rc-doscaptcha-header").count():
        say("AUDIO BLOCKED by Google (automated queries)"); return None
    import base64
    data = b""
    for attempt in range(1, 4):
        src = b.locator("#audio-source").get_attribute("src", timeout=5000)
        try:
            r = b.evaluate("async (u) => { const r = await fetch(u, {credentials: 'include'}); const buf = new Uint8Array(await r.arrayBuffer()); let s = ''; for (const x of buf) s += String.fromCharCode(x); return r.status + ':' + btoa(s); }", src)
            st, _, payload = r.partition(":"); data = base64.b64decode(payload); say("audio fetch", attempt, st, len(data), "bytes")
        except Exception as e:
            say("frame fetch failed", str(e)[:80]); data = page.request.get(src, timeout=30000).body()
        if len(data) > 5000: break
        b.locator("#recaptcha-reload-button").click(timeout=4000); time.sleep(4)
    if len(data) <= 5000: say("no usable audio"); return None
    open("res_solve_audio.mp3", "wb").write(data)
    import subprocess, numpy as np
    from faster_whisper import WhisperModel
    pcm = subprocess.run(["ffmpeg", "-v", "error", "-i", "res_solve_audio.mp3", "-ar", "16000", "-ac", "1", "-f", "f32le", "-"], capture_output=True, check=True).stdout
    segs, info = WhisperModel("small", device="cpu", compute_type="int8").transcribe(np.frombuffer(pcm, dtype=np.float32), beam_size=5, language="en")
    text = " ".join(x.text for x in segs); answer = re.sub(r"[^\w ]", "", text).strip().lower(); say("heard", info.language, repr(text), "->", repr(answer))
    b.locator("#audio-response").fill(answer); time.sleep(1); b.locator("#recaptcha-verify-button").click(timeout=5000); time.sleep(6)
    return answer
def act(page):
    try:
        time.sleep(12)
        try: page.get_by_role("button", name="Tout refuser").first.click(timeout=5000); say("cookies: Tout refuser"); time.sleep(2)
        except Exception as e: say("no cookie dialog", str(e)[:50])
        for rnd in range(1, 4):
            say("ROUND", rnd, page.url[:60])
            box = page.locator('iframe[src*="recaptcha/enterprise/anchor"]').first.bounding_box()
            x, y = box["x"] + 28, box["y"] + 38
            page.mouse.move(x - 120, y - 80); time.sleep(0.4); page.mouse.move(x - 10, y - 5, steps=12); time.sleep(0.3)
            page.mouse.click(x, y, delay=random.randint(60, 140)); time.sleep(6); state(page, f"r{rnd}_clicked")
            b = frame(page, "recaptcha/enterprise/bframe")
            if b and b.locator(".rc-imageselect-challenge").count():
                audio_answer(page, b); state(page, f"r{rnd}_verified")
            a = frame(page, "recaptcha/enterprise/anchor")
            say("anchor checked:", a.locator("#recaptcha-anchor").get_attribute("aria-checked") if a else None, "| token length:", page.evaluate("() => (document.querySelector('textarea[name=g-recaptcha-response]')||{value:''}).value.length"))
            try: page.get_by_role("button", name="Continuer").first.click(timeout=8000)
            except Exception as e: say("Continuer click failed", str(e)[:60])
            time.sleep(10); state(page, f"r{rnd}_continue")
            txt = page.inner_text("body")[:400]
            if "security/check" not in page.url:
                say("PASSED in round", rnd, page.url[:100]); break
            say("round", rnd, "rejected:", re.sub(r"\s+", " ", txt)[:160])
        html = page.content(); say("final", page.url[:100], "| hotel cards?", "security/check" not in page.url and "hotel" in html.lower())
    except Exception as e: say("ERR", type(e).__name__, str(e)[:150])
r = StealthyFetcher.fetch(URL, headless=not os.environ.get("HOTELS_HEADFUL"), network_idle=False, timeout=150000, page_action=act)
open("res_solve_log.txt", "w", encoding="utf-8").write("\n".join(log))
