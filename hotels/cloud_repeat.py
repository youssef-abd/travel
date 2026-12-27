"""Measures how flaky ONE source is from a cloud IP: python cloud_repeat.py <src> <city> <attempts> [gap_s]. Each attempt = a fresh browser; prints one ATTEMPT line each and a SUMMARY line."""
import os, sys, time
import search
src, city, n = sys.argv[1], sys.argv[2], int(sys.argv[3]); gap = int(sys.argv[4]) if len(sys.argv) > 4 else 20
ok = 0; out = []
for i in range(1, n + 1):
    t = time.time(); r = search.run(src, city, "2027-02-10", "2027-02-12"); rows = len(r.get("rows", []))
    ok += rows > 0; out.append(rows)
    print(f"ATTEMPT {src} headful={bool(os.environ.get('HOTELS_HEADFUL'))} #{i} rows={rows} tries={r.get('tries')} secs={int(time.time()-t)} error={r.get('error')}", flush=True)
    if i < n: time.sleep(gap)
print(f"SUMMARY {src} headful={bool(os.environ.get('HOTELS_HEADFUL'))} ok={ok}/{n} rows={out}")
