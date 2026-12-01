"""Autonomous Boat tab for the Florida Storm Copilot terminal.

Additive integration module: app.py imports only render_boat_tab(). The boat
runs on boat_navigation's planar fallback simulator (LiDAR obstacle avoidance,
PID thrust) inside the teammate's lat/lon environment via teammate_adapter.
SIMULATION ONLY — not a real vessel controller.
"""
import pandas as pd
import streamlit as st

import geo
from boat_navigation.teammate_adapter import BoatMission, MISSION_TYPES


def _boat_view(mission):
    """Minimal view object reusing the existing map's robot rendering."""
    status = mission.status()

    class View:
        position = (status['position']['latitude'], status['position']['longitude'])
        visited = [c['target_id'] for c in mission.confirmations]
        hazards = []
        detour = None
        route = [dict(household_id=t['id']) for t in mission.targets[len(mission.confirmations):]]
        log = [status['label'], f"Status: {status['status']} — {status['reason']}"]
        reroutes = 0
        done = status['status'] in ('complete', 'failed')

    return View()


def render_boat_tab(address, track, step, satellite):
    st.subheader('Autonomous rescue boat')
    st.caption('SIMULATION — boat targets selected here are dispatched to the autonomous '
               'navigator (LiDAR obstacle avoidance) inside the storm environment.')
    households = geo.get_all_households().to_dict('records')

    _MISSION_KEYS = list(MISSION_TYPES)
    mission_type = st.selectbox(
        'Mission type', _MISSION_KEYS,
        format_func=lambda k: MISSION_TYPES[_MISSION_KEYS[k] if isinstance(k, int) else k]['label'])
    selected = st.multiselect(
        'Target households (boat destinations)',
        [h['id'] for h in households], default=[h['id'] for h in households[:3]])
    targets = [h for h in households if h['id'] in selected]

    c1, c2 = st.columns(2)
    if c1.button('Dispatch boat', disabled=not targets):
        mission = BoatMission(targets, mission_type=mission_type)
        with st.spinner('Boat navigating (simulated LiDAR + thrust)…'):
            status = mission.run()
            mission.return_to_base()
        st.session_state.boat_mission = mission
        st.session_state.boat_status = status
    if c2.button('Clear boat mission'):
        st.session_state.pop('boat_mission', None)
        st.session_state.pop('boat_status', None)

    mission = st.session_state.get('boat_mission')
    if mission is None:
        st.info('Select targets and press Dispatch boat.')
        return

    status = mission.status()
    left, right = st.columns([3, 2])
    with left:
        import maps
        st.plotly_chart(maps.build_map(address, track, step, _boat_view(mission),
                                       satellite=satellite),
                        use_container_width=True, key='boat_map')
    with right:
        st.write(f"**{status['label']}**")
        st.write(f"Status: {status['status']} — {status['reason']}")
        st.write(f"Position: {status['position']['latitude']:.5f}, "
                 f"{status['position']['longitude']:.5f} "
                 f"(heading {status['position']['heading_deg']}°)")
        st.write(f"Time: {status['time_s']}s | Collisions: {status['collisions']}")
        st.progress(len(mission.confirmations) / max(len(mission.targets), 1))
        st.subheader('Arrival confirmations')
        for c in mission.confirmations:
            st.success(c['message'])
        if status['status'] == 'failed':
            st.error(status['reason'])
        st.caption(status['warning'])
