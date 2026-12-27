"""Plan step of the hotels workflow: resolve the city ONCE (OpenStreetMap, Wikidata, Hostelworld) and save the answers as plan_places.json, so the parallel source jobs do not all ask Nominatim in the same second.
python cloud_plan.py <city>. A failed lookup is not fatal here: the source that needs it reports its own error."""
import shutil, sys
import place
city = sys.argv[1]
for name, fn in (("place", place.resolve), ("tripadvisor", place.tripadvisor_geo), ("hostelworld", place.hostelworld_city_id)):
    try:
        print("PLAN", name, fn(city))
    except Exception as e:
        print("PLAN", name, "FAILED", type(e).__name__, str(e)[:100])
shutil.copy(place._CACHE, "plan_places.json") if __import__("os").path.exists(place._CACHE) else open("plan_places.json", "w").write("{}")
