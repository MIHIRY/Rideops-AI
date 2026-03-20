"""Download NYC taxi zone boundaries GeoJSON from NYC OpenData.

Downloads the official TLC taxi zone shapefile, converts to GeoJSON
via geopandas, and caches locally in data/taxi_zones.geojson.
"""

from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
GEOJSON_PATH = DATA_DIR / "taxi_zones.geojson"

# NYC taxi zone boundaries GeoJSON (NYC OpenData endpoint is deprecated)
TAXI_ZONES_URL = "https://raw.githubusercontent.com/SIZMW/nyc-taxi-vis/master/taxi_zones.json"


def download_geojson():
    """Download and save taxi zone GeoJSON."""
    import json
    import urllib.request

    if GEOJSON_PATH.exists():
        print(f"GeoJSON already exists at {GEOJSON_PATH}")
        return

    print("Downloading taxi zone boundaries...")
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    response = urllib.request.urlopen(TAXI_ZONES_URL)
    geojson = json.loads(response.read().decode("utf-8"))

    # Add location_id to properties for Plotly matching
    for feature in geojson["features"]:
        props = feature["properties"]
        # NYC OpenData uses 'location_id' or 'objectid' or 'LocationID'
        # Normalize to location_id as integer
        loc_id = props.get("location_id") or props.get("objectid") or props.get("LocationID")
        if loc_id is not None:
            props["location_id"] = int(loc_id)

    with open(GEOJSON_PATH, "w", encoding="utf-8") as f:
        json.dump(geojson, f)

    n_features = len(geojson["features"])
    print(f"Saved {n_features} zone boundaries to {GEOJSON_PATH}")


if __name__ == "__main__":
    download_geojson()
