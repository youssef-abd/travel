"""What is Hotels.com's 'Robot ou pas robot ?' page from a cloud IP? Fetches it with plain HTTP and dumps text, scripts, iframes, challenge vendor hints; saves res_hcom_page.html."""
import re, json
from curl_cffi import requests as C
r = C.get("https://fr.hotels.com/Hotel-Search?destination=Lyon&startDate=2027-02-10&endDate=2027-02-12&adults=2&rooms=1", impersonate="chrome", timeout=40, headers={"accept-language": "fr-FR,fr;q=0.9"})
h = r.text; open("res_hcom_page.html", "w", encoding="utf-8").write(h)
txt = re.sub(r"\s+", " ", re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", h, flags=re.S)); txt = re.sub(r"<[^>]+>", " ", txt)
print("HCOM2", r.status_code, len(h), "| text:", re.sub(r"\s+", " ", txt)[:500])
print("HCOM2 scripts:", re.findall(r'<script[^>]+src="([^"]{0,140})"', h)[:12])
print("HCOM2 iframes:", re.findall(r'<iframe[^>]+src="([^"]{0,140})"', h)[:6])
for k in ("hcaptcha", "recaptcha", "turnstile", "arkose", "funcaptcha", "geetest", "perimeterx", "px-captcha", "datadome", "px.js", "human", "press", "challenge", "sitekey", "data-sitekey", "bot or not", "botornot", "captcha"):
    print("HCOM2 hint", k, len(re.findall(k, h, flags=re.I)))
print("HCOM2 forms/buttons:", re.findall(r"<(?:button|input)[^>]*>", h)[:6])
m = re.findall(r'"(?:siteKey|sitekey|site_key|appId|app_id|captchaKey)"\s*:\s*"([^"]{6,80})"', h); print("HCOM2 keys:", m[:4])
