import geo
import mission_planner
import planner
from robot_sim import RobotSim


def _addresses():
    return geo.get_demo_addresses()["addresses"]


def test_zone_and_shelter_for_demo_addresses():
    shelters_by_addr = {}
    for a in _addresses():
        zone = geo.get_zone_for_point(a["lat"], a["lon"])
        assert zone is not None, f"{a['label']} outside all sample zones"
        shelters = geo.nearest_shelters(a["lat"], a["lon"], n=3)
        assert shelters, f"no shelters for {a['label']}"
        shelters_by_addr[a["id"]] = (zone, shelters[0]["name"])
    assert shelters_by_addr == {
        "addr_01": ("A", "Miami-Dade County Fairgrounds"),
        "addr_02": ("A", "Southridge Senior High"),
        "addr_03": ("A", "Miami-Dade County Fairgrounds"),
    }


def test_nearest_shelter_is_monotonic_and_filters():
    a = _addresses()[0]
    shelters = geo.nearest_shelters(a["lat"], a["lon"], n=8, pet_friendly=True, special_needs=True)
    assert shelters
    dists = [s["distance_km"] for s in shelters]
    assert dists == sorted(dists)
    assert all(s["pet_friendly"] and s["special_needs"] for s in shelters)


def test_valid_plan_json():
    a = _addresses()[0]
    profile = {"people": 3, "older_adults": 1, "kids": 0, "pets": 2,
               "powered_medical": True, "mobility": False, "has_car": False}
    plan = planner.make_plan(a, profile, "English")
    assert planner.valid_plan(plan)
    # shelter must satisfy the pet + special needs filters
    assert plan["shelter"]["name"] in {s["name"] for s in
                                      geo.nearest_shelters(a["lat"], a["lon"], n=8, pet_friendly=True, special_needs=True)}


def test_valid_plan_languages():
    a = _addresses()[1]
    profile = {"people": 2, "older_adults": 0, "kids": 1, "pets": 0,
               "powered_medical": False, "mobility": True, "has_car": False}
    for language in ("English", "Español", "Kreyòl ayisyen"):
        assert planner.valid_plan(planner.make_plan(a, profile, language))


def test_valid_mission_json():
    households = geo.get_all_households().to_dict("records")
    mission = mission_planner.plan_mission(households)
    ids = [h["id"] for h in households]
    assert mission_planner.valid_mission(mission, ids)


def test_reroute_on_flooded_street():
    households = geo.get_all_households().to_dict("records")
    sim = RobotSim(households)
    first = sim.route[0]["household_id"]
    for _ in range(3):
        sim.step()
    assert sim.reroutes >= 1, "flooded street should trigger a reroute"
    assert sim.route[0]["household_id"] != first, "reroute should change visit order"


def test_full_mission_visits_every_household():
    households = geo.get_all_households().to_dict("records")
    sim = RobotSim(households)
    for _ in range(200):
        if sim.done:
            break
        sim.step()
    assert sim.done
    assert sorted(sim.visited) == sorted(h["id"] for h in households)
    assert "SIMULATION" in sim.report()
