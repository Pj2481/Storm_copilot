from pathlib import Path
from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parents[1]


def test_zone_key_caption_on_both_tabs():
    import maps
    app = AppTest.from_file(str(ROOT / 'app.py'), default_timeout=30).run()
    assert not app.exception
    keys = [c.value for c in app.caption if c.value.startswith('Evacuation zones')]
    assert keys == [maps.ZONE_KEY, maps.ZONE_KEY]


def test_ui_plan_mission_and_reset():
    app = AppTest.from_file(str(ROOT / 'app.py'), default_timeout=30).run()
    assert not app.exception
    assert [t.label for t in app.tabs] == ['Household Plan', 'Robot Mission', 'Autonomous Boat']
    app.button[0].click().run()
    assert not app.exception
    assert any('SIMULATION' in s.value for s in app.success)
    assert 'shelter' in app.session_state.plan
    app.button[1].click().run()
    assert len(app.session_state.sim.path) == 2
    app.button[2].click().run()
    sim = app.session_state.sim
    assert sim.done and len(sim.visited) == 12
    assert sim.reroutes == 2 and len(sim.help_needed) == 1
    assert 'Households visited: 12' in sim.report()
    assert len(app.get('download_button')) == 2
    app.button[3].click().run()
    assert not app.exception
    assert app.session_state.sim.visited == []


def test_plotly_map_layers_and_mission_updates():
    import geo
    from maps import build_map
    from robot_sim import RobotSim

    address = geo.get_demo_addresses()['addresses'][0]
    track = geo.load_storm_track()
    sim = RobotSim(geo.get_all_households().to_dict('records'))
    chart = build_map(address, track, 8, sim)
    layers = {t.name: t for t in chart.data}
    assert all('Zone ' + z in layers for z in 'ABCDE')
    assert len(layers['Storm track'].x) == 9
    assert len(layers['Shelters'].x) == 8
    assert len(layers['Households'].x) == 12
    assert chart.layout.height == 550
    assert chart.layout.xaxis.visible is False
    assert chart.layout.yaxis.visible is False
    assert layers['Planned route'].line.dash == 'dash'
    original_position = tuple(layers['Robot'].x)
    sim.step()
    updated = {t.name: t for t in build_map(address, track, 3, sim).data}
    assert tuple(updated['Robot'].x) != original_position
    assert len(updated['Storm track'].x) == 4
    while not sim.hazards:
        sim.step()
    rerouted = {t.name: t for t in build_map(address, track, 8, sim).data}
    assert len(rerouted['Visited households'].x) == 1
    assert len(rerouted['Flooded / blocked'].x) == 1
    assert rerouted['Flooded / blocked'].marker.symbol == 'x'
    assert tuple(rerouted['Planned route'].x) != tuple(layers['Planned route'].x)
    assert 'scattergeo' not in chart.to_json()
    assert 'mapbox' not in chart.to_json()
