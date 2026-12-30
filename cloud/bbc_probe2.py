"""THROWAWAY (2026-12-30): how often does the runner mint fail on the covered search field, and what covers it? Prints the outcome only."""
import bbc_mint

for o, d in (("Lyon", "Barcelone"), ("Lyon", "Paris")):
    try:
        s = bbc_mint.mint(o, d, print)
        print("PROBE ok", o, d, len(s["cookies"]), flush=True)
    except Exception as e:
        print("PROBE FAIL", type(e).__name__, str(e)[:600], flush=True)
