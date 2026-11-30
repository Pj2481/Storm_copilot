import math

import pytest

from boat_navigation.interfaces import LAT0, LON0
from boat_navigation.teammate_adapter import (BoatMission, CoordinateFrame,
                                              MISSION_TYPES, enu_unscaled,
                                              BASE_LAT, BASE_LON)

TARGETS = [
    dict(id='HH01', lat=25.77, lon=-80.22, needs='oxygen,no_car,elderly'),
    dict(id='HH02', lat=25.79, lon=-80.20, needs='kids,pets'),
    dict(id='HH03', lat=25.75, lon=-80.25, needs='mobility,oxygen'),
]


def test_coordinate_roundtrip():
    frame = CoordinateFrame([(25.75, -80.25), (25.85, -80.18)])
    x, y = frame.to_boat(25.77, -80.22)
    lat, lon = frame.to_terminal(x, y)
    assert lat == pytest.approx(25.77, abs=1e-6)
    assert lon == pytest.approx(-80.22, abs=1e-6)


def test_targets_fit_navigator_bounds():
    frame = CoordinateFrame([(25.70, -80.30), (25.90, -80.15)])
    for lat, lon in [(25.70, -80.30), (25.90, -80.15), (BASE_LAT, BASE_LON)]:
        x, y = frame.to_boat(lat, lon)
        assert -36 + 5 < x < 36 - 5 and -34 + 5 < y < 42 - 5


def test_enu_unscaled_origin_is_base():
    x, y = enu_unscaled(BASE_LAT, BASE_LON)
    assert x == pytest.approx(0.0) and y == pytest.approx(0.0)


@pytest.mark.parametrize('mission_type', sorted(MISSION_TYPES))
def test_boat_reaches_terminal_targets(mission_type):
    mission = BoatMission(TARGETS, mission_type=mission_type, seed=29)
    assert mission.accepted
    status = mission.run()
    assert status['status'] == 'complete'
    assert status['collisions'] == 0
    assert len(status['reached']) == len(TARGETS)
    assert {c['target_id'] for c in mission.confirmations} == {'HH01', 'HH02', 'HH03'}
    assert all('CONFIRMED' in c['message'] for c in mission.confirmations)


def test_telemetry_streams_during_mission():
    mission = BoatMission(TARGETS[:1], seed=47)
    mission.step()
    mission.step()
    status = mission.status()
    assert status['status'] in ('navigating', 'searching', 'complete')
    assert math.isfinite(status['position']['latitude'])
    assert math.isfinite(status['position']['heading_deg'])
    mission.run()
    assert len(mission.telemetry) > 1
    positions = {(t['position']['latitude'], t['position']['longitude']) for t in mission.telemetry}
    assert len(positions) > 1  # the boat actually moved


def test_confirmations_report_terminal_coordinates():
    mission = BoatMission(TARGETS[:1], seed=47)
    mission.run()
    confirmation = mission.confirmations[0]
    target = TARGETS[0]
    # Confirmation position is in the teammate's lat/lon frame near the target.
    dlat = confirmation['latitude'] - target['lat']
    dlon = confirmation['longitude'] - target['lon']
    assert math.hypot(dlat * 111e3, dlon * 111e3 * math.cos(math.radians(target['lat']))) < 50


def test_obstacles_cleared_around_targets():
    mission = BoatMission(TARGETS, seed=83)
    for t in TARGETS:
        x, y = mission.frame.to_boat(t['lat'], t['lon'])
        for o in mission.sim.circles():
            assert math.hypot(x - o['x'], y - o['y']) > o['radius'] + 2


def test_return_to_base():
    mission = BoatMission(TARGETS[:1], seed=101)
    mission.run()
    status = mission.return_to_base()
    assert status['reason'] == 'Returned to base'
    base_lat, base_lon = mission.frame.to_terminal(0, 0)
    # Navigator's return tolerance is 2 grid units; convert through the frame scale.
    tol = 2.5 * mission.frame.scale / 111e3
    assert status['position']['latitude'] == pytest.approx(base_lat, abs=tol)
    assert status['position']['longitude'] == pytest.approx(base_lon, abs=tol)


def test_unknown_mission_type_rejected():
    with pytest.raises(ValueError):
        BoatMission(TARGETS, mission_type='moon_landing')
