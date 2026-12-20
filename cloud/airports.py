"""City name (any common spelling) -> IATA city/airport code for the flight sellers. Unknown city -> LookupError, never a guess."""
import re, unicodedata

CODES = {
 "paris": "PAR", "lyon": "LYS", "marseille": "MRS", "nice": "NCE", "toulouse": "TLS", "bordeaux": "BOD", "nantes": "NTE", "lille": "LIL", "strasbourg": "SXB",
 "montpellier": "MPL", "grenoble": "GNB", "rennes": "RNS", "clermont-ferrand": "CFE", "biarritz": "BIQ", "ajaccio": "AJA", "bastia": "BIA", "brest": "BES",
 "perpignan": "PGF", "toulon": "TLN", "nimes": "FNI", "chambery": "CMF", "geneve": "GVA", "geneva": "GVA", "genf": "GVA", "zurich": "ZRH", "bale": "BSL", "basel": "BSL",
 "berne": "BRN", "bern": "BRN", "barcelone": "BCN", "barcelona": "BCN", "madrid": "MAD", "valence": "VLC", "valencia": "VLC", "seville": "SVQ", "sevilla": "SVQ",
 "malaga": "AGP", "bilbao": "BIO", "palma": "PMI", "ibiza": "IBZ", "lisbonne": "LIS", "lisbon": "LIS", "lisboa": "LIS", "porto": "OPO", "londres": "LON", "london": "LON",
 "dublin": "DUB", "edimbourg": "EDI", "edinburgh": "EDI", "manchester": "MAN", "amsterdam": "AMS", "bruxelles": "BRU", "brussels": "BRU", "brussel": "BRU",
 "luxembourg": "LUX", "berlin": "BER", "munich": "MUC", "munchen": "MUC", "francfort": "FRA", "frankfurt": "FRA", "cologne": "CGN", "koln": "CGN", "hambourg": "HAM",
 "hamburg": "HAM", "dusseldorf": "DUS", "stuttgart": "STR", "vienne": "VIE", "vienna": "VIE", "wien": "VIE", "prague": "PRG", "praha": "PRG", "budapest": "BUD",
 "varsovie": "WAW", "warsaw": "WAW", "cracovie": "KRK", "krakow": "KRK", "rome": "ROM", "roma": "ROM", "milan": "MIL", "milano": "MIL", "naples": "NAP", "napoli": "NAP",
 "florence": "FLR", "firenze": "FLR", "venise": "VCE", "venice": "VCE", "venezia": "VCE", "turin": "TRN", "torino": "TRN", "bologne": "BLQ", "bologna": "BLQ",
 "athenes": "ATH", "athens": "ATH", "istanbul": "IST", "copenhague": "CPH", "copenhagen": "CPH", "stockholm": "STO", "oslo": "OSL", "helsinki": "HEL",
 "reykjavik": "REK", "zagreb": "ZAG", "split": "SPU", "dubrovnik": "DBV", "belgrade": "BEG", "bucarest": "BUH", "bucharest": "BUH", "sofia": "SOF", "marrakech": "RAK",
 "casablanca": "CMN", "tunis": "TUN", "alger": "ALG", "algiers": "ALG", "le caire": "CAI", "cairo": "CAI", "tel aviv": "TLV", "new york": "NYC", "montreal": "YMQ",
}


def key(name):
    s = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower().split(",")[0]
    return re.sub(r"\s+", " ", re.sub(r"\(.*?\)", "", s)).strip()


def code(name):
    c = CODES.get(key(name))
    if not c:
        raise LookupError(f"Flights: no airport code for '{name}' yet (I know {len(CODES)} city spellings)")
    return c
