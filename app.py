"""Florida Storm Copilot — entirely local fictional emergency simulation."""
import json
from pathlib import Path
import random

import pandas as pd
import streamlit as st

import geo
import maps
from maps import build_map, satellite_available
from planner import make_plan
from robot_sim import RobotSim

random.seed(42)
ROOT = Path(__file__).parent
st.set_page_config(page_title='Florida Storm Copilot', layout='wide')
st.title('Florida Storm Copilot + Rescue Robot')
st.warning('SAMPLE / SIMULATION ONLY — not official evacuation guidance, shelter availability, or real robot navigation.')
st.caption('Historical demo clock: September 27, 2022 at 12:00 UTC. Offline schematic maps; no street tiles.')


requested_satellite = st.sidebar.toggle('Satellite view (online)', value=False)
satellite = requested_satellite and satellite_available()
if requested_satellite and not satellite:
    st.sidebar.info('Satellite imagery unavailable. Using the offline map.')

tab_plan, tab_mission, tab_boat = st.tabs(['Household Plan', 'Robot Mission', 'Autonomous Boat'])
with tab_plan:
    addresses = geo.get_demo_addresses()['addresses']
    address = addresses[st.selectbox('Address', range(len(addresses)), format_func=lambda i: addresses[i]['label'])]
    language = st.selectbox('Language', ['English', 'Español', 'Kreyòl ayisyen'])
    c1, c2 = st.columns(2)
    with c1:
        people = st.number_input('People in household', 1, 12, 3)
        older = st.number_input('Older adults (65+)', 0, 12, 1)
        kids = st.number_input('Children', 0, 12, 1)
        pets = st.number_input('Pets', 0, 10, 1)
    with c2:
        medical = st.checkbox('Powered medical equipment (e.g. oxygen)')
        mobility = st.checkbox('Mobility needs')
        car = st.checkbox('Has a car')
    profile = dict(people=int(people), older_adults=int(older), kids=int(kids), pets=int(pets),
                   powered_medical=medical, mobility=mobility, has_car=car)
    track = geo.load_storm_track()
    step = st.slider('Storm track (time)', 0, len(track)-1, 8)
    st.caption(f"Selected storm timestamp: {track.iloc[step]['time']} | {track.iloc[step]['category']} | {track.iloc[step]['wind_kt']} kt (SAMPLE)")
    st.plotly_chart(build_map(address, track, step, satellite=satellite), use_container_width=True, key='household_map')
    st.caption(maps.ZONE_KEY)
    valid_profile = older + kids <= people
    if not valid_profile:
        st.error('Older adults plus children cannot exceed total people.')
    if st.button('Generate plan', disabled=not valid_profile):
        with st.spinner('Preparing plan (maximum eight seconds for optional LLM)…'):
            st.session_state.plan = make_plan(address, profile, language)
            st.session_state.plan_context = (address, profile, language)
    if st.session_state.get('plan_context') == (address, profile, language):
        plan = st.session_state.plan
        st.success(plan['summary'])
        st.write(f"Evacuate: {plan['evacuate']} | Leave by: {plan['leave_by']} | Zone: {geo.get_zone_for_point(address['lat'], address['lon'])}")
        st.write('Shelter: ' + plan['shelter']['name'])
        for label, key in [('Go bag', 'go_bag'), ('Home steps', 'home_steps'), ('Special considerations', 'special_considerations')]:
            st.subheader(label)
            st.markdown('\n'.join('- ' + text for text in plan[key]))
        st.download_button('Download plan JSON', json.dumps(plan, ensure_ascii=False, indent=2), 'household_plan.json', 'application/json')

with tab_mission:
    households = geo.get_all_households().to_dict('records')
    if 'sim' not in st.session_state:
        st.session_state.sim = RobotSim(households)
    sim = st.session_state.sim
    c1, c2, c3 = st.columns(3)
    if c1.button('Advance one waypoint', disabled=sim.done):
        sim.step()
    if c2.button('Finish simulation', disabled=sim.done):
        while not sim.done:
            sim.step()
    if c3.button('Reset mission'):
        st.session_state.sim = sim = RobotSim(households)
    left, right = st.columns([3, 2])
    with left:
        st.plotly_chart(build_map(address, track, step, sim, satellite=satellite), use_container_width=True, key='robot_map')
        st.caption(maps.ZONE_KEY)
    with right:
        st.subheader('Mission log')
        st.text('\n'.join(sim.log))
        st.progress(len(sim.visited)/len(households))
        st.write(f'Visited: {len(sim.visited)} / 12 | Reroutes: {sim.reroutes}')
        if sim.done:
            st.success('Mission complete.')
        st.dataframe(pd.DataFrame(sim.route, columns=['order', 'household_id', 'reason']), hide_index=True)
        st.download_button('Download report (Markdown)', sim.report(), 'mission_report.md', 'text/markdown')

with tab_boat:
    try:
        from boat_integration_ui import render_boat_tab
    except ImportError as exc:
        st.error(f'Boat integration unavailable: {exc}')
    else:
        render_boat_tab(address, track, step, satellite)

