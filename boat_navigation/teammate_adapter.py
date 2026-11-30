"""Bridge between the Florida Storm Copilot terminal and the autonomous boat.

The teammate's environment uses WGS84 lat/lon (Florida demo area); the boat's
Navigator works in local ENU metres on a bounded grid. This adapter converts
between the two frames, builds the boat's obstacle world inside the teammate
frame, dispatches terminal-selected targets, and streams telemetry back.

The boat runs on the existing planar Fallback simulator (raycast LiDAR, bounded
thrust). No Gazebo, no ROS, no external downloads. SIMULATION ONLY.
"""
import math

from boat_navigation.fallback import Fallback
from boat_navigation.interfaces import local, geographic, LAT0, LON0
from boat_navigation.navigation import Navigator

# Teammate robot start position (robot_sim.py) — the boat base.
BASE_LAT, BASE_LON = 25.81, -80.23

# Navigator operating bounds (metres, ENU) and margin kept clear of the edge.
NAV_BOUNDS = (-36, -34, 36, 42)
_MARGIN = 6.0

MISSION_TYPES = {
    # arrival radius in metres; label appears in status and confirmations
    'resource_delivery': dict(arrival_radius=3.0, label='Emergency resource delivery'),
    'survivor_search': dict(arrival_radius=4.0, label='Survivor search'),
    'evacuation_assistance': dict(arrival_radius=3.0, label='Evacuation assistance'),
}

DT = 0.1
MAX_SECONDS = 900.0


def enu_unscaled(lat, lon):
    """Teammate lat/lon -> ENU metres relative to the boat base."""
    return local(lat, lon, lat0=BASE_LAT, lon0=BASE_LON)


class CoordinateFrame:
    """Fits teammate lat/lon targets into the Navigator's metre grid.

    The Florida demo spans kilometres while the boat grid spans tens of metres,
    so offsets are scaled isotropically to fit the grid with margin. `scale`
    records the metres-per-grid-unit ratio; both directions are exact inverses.
    """

    def __init__(self, points):
        raw = [enu_unscaled(lat, lon) for lat, lon in points] or [(0.0, 0.0)]
        extent = max(max(abs(x), abs(y)) for x, y in raw) or 1.0
        # Fit inside the tightest edge of the Navigator grid with margin
        # (south edge at -34 is tighter than the north edge at +42).
        limit = min(NAV_BOUNDS[2], -NAV_BOUNDS[1], NAV_BOUNDS[3]) - 7.5
        self.scale = max(extent / limit, 1.0)

    def to_boat(self, lat, lon):
        x, y = enu_unscaled(lat, lon)
        return x / self.scale, y / self.scale

    def to_terminal(self, x, y):
        return geographic(x * self.scale, y * self.scale, lat0=BASE_LAT, lon0=BASE_LON)


class BoatMission:
    """One dispatched mission: targets from the terminal, boat telemetry out."""

    def __init__(self, targets, mission_type='resource_delivery', seed=11):
        if mission_type not in MISSION_TYPES:
            raise ValueError(f'Unknown mission type {mission_type!r}')
        self.mission_type = mission_type
        self.mission_label = MISSION_TYPES[mission_type]['label']
        self.frame = CoordinateFrame([(t['lat'], t['lon']) for t in targets])
        self.targets = list(targets)
        scenario = self._build_scenario(seed)
        self.sim = Fallback(scenario)
        self.nav = Navigator(bounds=NAV_BOUNDS)
        boat_targets = [self.frame.to_boat(t['lat'], t['lon']) for t in targets]
        self.accepted = self.nav.set_targets(boat_targets,
                                             MISSION_TYPES[mission_type]['arrival_radius'])
        self.confirmations = []
        self.telemetry = []  # sampled each simulated second
        self._next_sample = 0.0

    def _build_scenario(self, seed):
        """Obstacle world in the teammate frame, kept clear of every target."""
        from simulation.test_environment.generate import scenario as base_scenario
        s = base_scenario(seed)
        boat_targets = [self.frame.to_boat(t['lat'], t['lon']) for t in self.targets]

        def clear(x, y, pad):
            if math.hypot(x, y) < pad + 1.0:  # keep the spawn/base point free
                return False
            return all(math.hypot(x - tx, y - ty) > pad for tx, ty in boat_targets)

        s['buildings'] = [b for b in s['buildings'] if clear(b['x'], b['y'], b['radius'] + 2.5)]
        s['obstacles'] = [o for o in s['obstacles'] if clear(o['x'], o['y'], o['radius'] + 2.5)]
        s['survivors'] = []
        s['spawn'] = [0.0, 0.0, 0.0]  # boat starts at the terminal's base point
        s['bounds'] = list(NAV_BOUNDS)
        return s

    def step(self):
        """Advance one simulated timestep; returns False when the mission ended."""
        if self.sim.t >= MAX_SECONDS or self.nav.state in ('complete', 'failed'):
            return False
        self.sim.advance(self.nav.step(self.sim.observe()), DT)
        while self.sim.t >= self._next_sample:
            self.telemetry.append(self.status())
            self._next_sample += 1.0
        reached = len(self.nav.reached_targets)
        while len(self.confirmations) < reached:
            i = len(self.confirmations)
            target = self.targets[i]
            lat, lon = self.frame.to_terminal(self.nav.reached_targets[i]['x'],
                                              self.nav.reached_targets[i]['y'])
            self.confirmations.append(dict(
                target_id=target.get('id', f'target_{i+1}'),
                mission=self.mission_type,
                time_s=self.nav.reached_targets[i]['time'],
                latitude=lat, longitude=lon,
                message=f"CONFIRMED: boat reached {target.get('id', f'target_{i+1}')} "
                        f"({self.mission_label})",
            ))
        return True

    def run(self):
        while self.step():
            pass
        return self.status()

    def return_to_base(self):
        if self.nav.state == 'complete':
            self.nav.command('return')
            while self.step():
                pass
        return self.status()

    def status(self):
        o = self.sim.observe()
        lat, lon = self.frame.to_terminal(o.x, o.y)
        return dict(
            mission=self.mission_type, label=self.mission_label,
            status=self.nav.state, reason=self.nav.reason,
            time_s=round(self.sim.t, 1),
            position=dict(latitude=lat, longitude=lon, heading_deg=round(math.degrees(o.yaw), 1)),
            reached=[c['target_id'] for c in self.confirmations],
            remaining=len(self.nav.targets),
            collisions=self.sim.collisions,
            trail=[dict(latitude=la, longitude=lo)
                   for la, lo in (self.frame.to_terminal(px, py)
                                  for px, py in self.nav.trajectory[::10])],
            warning='SIMULATION — planar fallback boat, not a real vessel controller',
        )
