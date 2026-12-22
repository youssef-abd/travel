"""python cloud/test_bahn_fare.py : the DB price rule on the page shapes seen (synthetic text, the repo is public)."""
import sys; sys.path.insert(0, "cloud")
from bahn import fare
cancel = """Angebot wählen
78,99 €
Super Sparpreis Europa
Nicht stornierbar
Details
Super Sparpreis Europa, 2. Klasse, 78,99 €
Auswählen
87,99 €
Sparpreis Europa
Vor erstem Reisetag für 10,00 € stornierbar
Details
Sparpreis Europa, 2. Klasse, 87,99 €
Auswählen
164,00 €
Flexpreis Europa
Details
Flexpreis Europa, 2. Klasse, 164,00 €
"""
flex = "151,19 €\nNicht flexibel\nDetails\nNicht flexibel, 2. Klasse, 151,19 €\n160,19 €\nTeilweise flexibel\nDetails\nTeilweise flexibel, 2. Klasse, 160,19 €\n198,19 €\nNicht flexibel\nDetails\nNicht flexibel, 198,19 €\n"
alone = "98,99 €\nSparpreis\nVor erstem Reisetag für 10,00 € stornierbar\n"
assert fare(cancel) == 78.99, fare(cancel)
assert fare(flex) == 151.19, fare(flex)
assert fare(alone) == 98.99, fare(alone)
assert fare("Zurück\nWeiter\nkostenfrei stornierbar ab 10,00 €") is None
assert fare("0,00 €\nDetails\nSparpreis, 2. Klasse, 0,00 €") is None
print("all DB fare tests ok")
