# Florida Storm Copilot + Rescue Robot

**SAMPLE / SIMULATION ONLY.** Not official evacuation guidance, verified shelter availability, a forecast, or a real robot controller.

## Three-sentence pitch

Florida Storm Copilot turns a sample hurricane scenario into a multilingual household preparedness plan. A simulated rescue robot prioritizes vulnerable neighbors and reroutes around scripted hazards while keeping a transparent mission log. The demo runs locally with offline maps and cached English, Spanish, and Haitian Creole plans, with optional LLM enhancement.

## Setup and one-command run

Use **64-bit Python 3.11 or newer**; 32-bit Python 3.7 cannot support this dependency stack. Install once with internet access:

```cmd
py -3.11 -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements.txt
```

Then start from this directory:

```cmd
streamlit run app.py
```

If the Windows launcher on this computer cannot resolve `-3.11`, use `"%LOCALAPPDATA%\Programs\Python\Python311\python.exe" -m venv .venv` instead. Activation puts the matching `streamlit` command on PATH. Alternatively use the same interpreter with `python -m streamlit run app.py`.

## Optional LLM

No key is needed. To enable OpenAI, set environment variables in the same shell before starting Streamlit:

```cmd
set OPENAI_API_KEY=your-key
set OPENAI_MODEL=gpt-4o-mini
```

`.env.example` documents the variables; `.env` files are **not automatically loaded**. Do not commit credentials. Enabling the LLM sends the selected sample address, household profile, and mission context to OpenAI; use synthetic inputs only. Without a key, all planning uses local JSON. API errors, malformed or rejected JSON, and calls exceeding the eight-second caller deadline use cached responses; SDK retries are disabled. A timed-out daemon worker may finish later but cannot change the returned plan.

## Demo walkthrough

1. In **Household Plan**, choose one of three fixed sample locations, a language and household profile. Scrub the storm time slider to move the storm position along the sample track. Generate a plan to see evacuation status, fixed historical departure time, compatible nearest shelter, go bag, home steps and special considerations; download the JSON if desired.
2. In **Robot Mission**, click **Advance one waypoint** to move the robot. After visits 1, 3 and 5, the scripted events are a flooded street, a blocked road, and a household needing evacuation help. Hazards defer the affected stop and insert a visible detour, preserving every unvisited household.
3. Click **Finish simulation** to complete all 12 visits, inspect the remaining-route table and mission log, download the Markdown report, then **Reset mission** for the same cached demo again.

The seed is 42 and the demo clock is September 27, 2022, 12:00 UTC. Cached runs are deterministic; optional live LLM responses can vary. Map controls provide manual step-by-step animation rather than real-time playback.

## Offline operation

After installation, both tabs run with networking disabled. Plotly draws Cartesian longitude/latitude overlays with a plain dark background and hidden axes, using its locally bundled renderer. There are no map tiles, geographic basemap downloads, CDN scripts, geocoding or routing APIs. Both maps are 550 pixels high and start fitted to the Miami-Dade/Broward sample zones and sites; the historical storm track extends outside that local viewport, so zoom out to inspect its full path. Other than optional OpenAI calls, the application has no required runtime network services.

## Autonomous boat (integrated branch)

The **Autonomous Boat** tab dispatches the autonomous rescue boat (`boat_navigation/`) to households marked in the terminal. Targets are converted from the terminal's lat/lon frame into the boat's local ENU grid (`boat_navigation/teammate_adapter.py`), where the boat navigates with simulated raycast LiDAR obstacle avoidance and PID thrust control. The terminal shows live position, heading and status, and records an arrival confirmation for each destination. Mission types: emergency resource delivery, survivor search, and evacuation assistance; after all targets the boat returns to base.

Headless end-to-end demo (no Streamlit needed):

```cmd
python demo_boat.py --mission resource_delivery
```

**SIMULATION ONLY:** the boat runs on the planar fallback dynamics, not Gazebo, ROS 2 or a real vessel. Terminal coordinates are scaled isotropically to fit the boat's operating grid, so map distances are schematic. Both original branches (`main`, `autonomous-rescue-boat`) are unchanged.

## Tests

```cmd
python -m pytest -q
```

Tests cover exact zones and nearest shelters for all three addresses, pet/special-needs filtering, valid datasets, boundary points, multilingual JSON, malformed/API/timeout fallbacks, flood rerouting, complete mission coverage, offline map HTML, and Streamlit plan/step/finish/reset/download controls. API behavior is mocked; tests do not spend API credits.

## Data and limitations

All five datasets in `data/` are **SAMPLE**, including fictional rectangular A–E zones, eight fictional shelter records (names do not establish actual sites), twelve vulnerable households and three fixed demo address locations. The 13-point Ian-like track is a fictional reconstruction, **not verified NHC best-track observations**. All 12 households lie in sample Zone A. Locations are pinned demo coordinates, not geocoded street addresses.

Shelter capacity is illustrative and does not track occupancy or guarantee admission. The historical deadline is not tied to current weather. Robot paths and detours are straight-line schematic waypoints, not safe road routes. Cached evacuation advice is designed only for these Zone A examples, not arbitrary addresses. Translations are demo copy and require professional review before real-world use. For real emergencies, follow local emergency management and National Hurricane Center instructions.

## Files

`geo.py` loads data and finds zones/shelters; `planner.py` produces household plans; `mission_planner.py` orders and reroutes visits; `llm.py` bounds optional API calls; `robot_sim.py` maintains the simulation and report; `maps.py` embeds offline map assets; `app.py` hosts both tabs. `cache/` holds checked-in fallback templates and `tests/` holds regression and UI interaction tests.
