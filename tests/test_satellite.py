import geo
import maps
import pytest
from robot_sim import RobotSim
from streamlit.testing.v1 import AppTest


def test_app_imports_satellite_available():
    import subprocess
    import sys
    completed = subprocess.run(
        [sys.executable, '-c', 'from maps import build_map, satellite_available'],
        capture_output=True, cwd='.')
    assert completed.returncode == 0, completed.stderr.decode()


def test_satellite_layers_preserve_overlays():
    address = geo.get_demo_addresses()['addresses'][0]
    track = geo.load_storm_track()
    sim = RobotSim(geo.get_all_households().to_dict('records'))
    offline = maps.build_map(address, track, 8, sim)
    online = maps.build_map(address, track, 8, sim, satellite=True)
    map_layout = online.layout['mapbox' if hasattr(maps.go, 'Scattermapbox') else 'map']
    assert map_layout.style == 'white-bg'
    assert map_layout.layers[0].source == (maps.IMAGERY,)
    assert [t.name for t in online.data] == [t.name for t in offline.data]
    assert all(t.type in ('scattermapbox', 'scattermap') for t in online.data)
    assert list(online.data[0].lon) == list(offline.data[0].x)


def test_zone_risk_colors_and_semitransparent_fills():
    address = geo.get_demo_addresses()['addresses'][0]
    track = geo.load_storm_track()
    for chart in (maps.build_map(address, track, 8),
                  maps.build_map(address, track, 8, satellite=True)):
        zones = {t.name: t for t in chart.data if (t.name or '').startswith('Zone ')}
        assert set(zones) == {'Zone ' + z for z in 'ABCDE'}
        for zone, trace in zones.items():
            color = maps.ZONE_COLORS[zone[-1]]
            assert trace.line.color == color
            assert trace.line.width == 2
            assert trace.fillcolor == color + '40'


def test_zone_key_text():
    assert 'A — Highest risk: coastal/low-lying, evacuates first.' in maps.ZONE_KEY
    assert 'B — High risk.' in maps.ZONE_KEY
    assert 'C — Moderate risk.' in maps.ZONE_KEY
    assert 'D — Lower risk.' in maps.ZONE_KEY
    assert 'E — Lowest risk, evacuates last.' in maps.ZONE_KEY
    assert 'Sample zones for demo, not official boundaries.' in maps.ZONE_KEY


def test_connectivity_failure(monkeypatch):
    def unavailable(*args, **kwargs):
        raise TimeoutError()
    monkeypatch.setattr(maps, 'urlopen', unavailable)
    assert maps.satellite_available() is False


def test_toggle_offline_fallback_and_online(monkeypatch):
    monkeypatch.setattr(maps, 'satellite_available', lambda: False)
    app = AppTest.from_file('../app.py', default_timeout=30).run()
    assert not app.exception
    app.sidebar.toggle[0].set_value(True).run()
    assert not app.exception
    assert 'offline map' in app.sidebar.info[0].value
    monkeypatch.setattr(maps, 'satellite_available', lambda: True)
    app.run()
    assert not app.exception
    assert not app.sidebar.info
