"""python engine.py <source> <from> <to> <YYYY-MM-DD> <out.json> : one seller, writes {rows|error, ms}; raw page text goes to res_<source>.txt."""
import importlib, json, sys, time, traceback

SOURCES = {"opodo": ("opodo", {"domain": "www.opodo.fr", "label": "Opodo"}), "govoyages": ("opodo", {"domain": "www.govoyages.com", "label": "Go Voyages"}),
           "raileurope": ("raileurope", {}), "omio": ("omio", {}), "bahn": ("bahn", {}), "sncf": ("sncf", {}), "ouigo": ("ouigo", {}),
           "checkmybus": ("checkmybus", {}), "blablacar": ("blablacar", {}), "edreams": ("edreams", {}), "skyscanner": ("skyscanner", {}), "googleflights": ("googleflights", {}), "kiwi": ("kiwi", {}), "tripcom": ("tripcom", {}), "bookingflights": ("bookingflights", {}), "ryanair": ("ryanair", {}), "trainpal": ("trainpal", {}), "tictactrip": ("tictactrip", {}), "trenitalia": ("trenitalia", {})}

if __name__ == "__main__":
    src, o, d, date, out = sys.argv[1:6]
    t = time.time(); res = {"source": src}
    try:
        mod, kw = SOURCES[src]
        rows, text = importlib.import_module(mod).search(o, d, date, **kw)
        res["rows"] = rows
        open(f"res_{src}.txt", "w", encoding="utf-8").write(text)
    except Exception as e:
        res["error"] = f"{type(e).__name__}: {str(e)[:250]}"
        print(traceback.format_exc()[-800:], flush=True)
    res["ms"] = int((time.time() - t) * 1000)
    json.dump(res, open(out, "w", encoding="utf-8"), ensure_ascii=False)
    print(src, "rows" if "rows" in res else "ERROR", len(res.get("rows", [])), res.get("error", ""), flush=True)
