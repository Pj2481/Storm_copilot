import json
from pathlib import Path

import geo


def test_sample_datasets():
    root = Path(__file__).resolve().parents[1]
    zones = json.loads((root / 'data/evac_zones.geojson').read_text())
    assert len(zones['features']) == 5
    households = geo.get_all_households()
    assert len(households) == 12
    assert list(households.columns) == ['id', 'lat', 'lon', 'needs']
    assert all(geo.get_zone_for_point(h.lat, h.lon) == 'A' for h in households.itertuples())
    assert len(geo.load_storm_track()) in range(10, 16)
    assert geo.get_zone_for_point(25.65, -80.20) == 'A'
    assert geo.get_zone_for_point(0, 0) is None
