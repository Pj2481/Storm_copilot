"""Offline Cartesian longitude/latitude maps; no tiles or external assets."""
import math
from urllib.request import urlopen

IMAGERY = 'https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}'


def satellite_available():
    try:
        with urlopen(IMAGERY.format(z=0, y=0, x=0), timeout=2) as response:
            return response.status == 200 and response.headers.get_content_type().startswith('image/')
    except Exception:
        return False

import plotly.graph_objects as go

import geo


ZONE_COLORS = {'A': '#e53935', 'B': '#fb8c00', 'C': '#fdd835', 'D': '#4fc3f7', 'E': '#8e24aa'}
ZONE_RISK = {'A': 'Highest risk: coastal/low-lying, evacuates first.',
             'B': 'High risk.',
             'C': 'Moderate risk.',
             'D': 'Lower risk.',
             'E': 'Lowest risk, evacuates last.'}
ZONE_KEY = 'Evacuation zones — ' + ' '.join(
    f"{z} — {desc}" for z, desc in ZONE_RISK.items()) + \
    ' Sample zones for demo, not official boundaries.'
COLORS = [ZONE_COLORS[z] for z in 'ABCDE']


def build_map(address, track, step, sim=None, satellite=False):
    fig = go.Figure()
    bounds = []
    for feature, color in zip(geo._ZONES_GEOJSON['features'], COLORS):
        ring = feature['geometry']['coordinates'][0]
        bounds.extend(ring)
        xs, ys = zip(*ring)
        zone = feature['properties']['zone']
        fig.add_trace(go.Scatter(x=xs, y=ys, mode='lines', fill='toself',
                                 fillcolor=ZONE_COLORS[zone] + '40',
                                 name='Zone ' + zone, hoverinfo='name',
                                 line=dict(color=ZONE_COLORS[zone], width=2)))
        fig.add_trace(go.Scatter(x=[sum(xs[:-1])/len(xs[:-1])],
                                 y=[sum(ys[:-1])/len(ys[:-1])], mode='text',
                                 text=[zone], textfont=dict(color='white', size=18),
                                 showlegend=False, hoverinfo='skip'))

    def markers(rows, name, color, symbol='circle', size=10):
        rows = list(rows)
        fig.add_trace(go.Scatter(x=[r['lon'] for r in rows], y=[r['lat'] for r in rows],
                                 text=[r.get('label', r.get('name', r.get('id', name))) for r in rows],
                                 mode='markers', name=name,
                                 marker=dict(color=color, size=size, symbol=symbol),
                                 hovertemplate='%{text}<extra>%{fullData.name}</extra>'))
        bounds.extend((r['lon'], r['lat']) for r in rows)

    markers(geo._SHELTERS_DF.to_dict('records'), 'Shelters', '#35d878', 'square')
    households = geo.get_all_households().to_dict('records')
    visited = set(sim.visited) if sim else set()
    markers((h for h in households if h['id'] not in visited), 'Households', '#ff9f43')
    if sim:
        markers((h for h in households if h['id'] in visited), 'Visited households', '#9299a6')
    markers([address], 'Your address', '#459dff', 'triangle-down', 17)
    history = track.iloc[:step+1]
    fig.add_trace(go.Scatter(x=history.lon.tolist(), y=history.lat.tolist(),
                             mode='lines+markers', name='Storm track',
                             line=dict(color='#f2d1ff', width=3)))
    current = history.iloc[-1]
    fig.add_trace(go.Scatter(x=[current.lon], y=[current.lat], mode='markers+text',
                             text=['🌀'], textposition='top center', name='Hurricane',
                             marker=dict(color='#e8c0ff', size=16, symbol='star')))
    if sim:
        route = [sim.position]
        if sim.detour:
            route.append(sim.detour)
        route.extend((sim.households[r['household_id']]['lat'],
                      sim.households[r['household_id']]['lon']) for r in sim.route)
        fig.add_trace(go.Scatter(x=[p[1] for p in route], y=[p[0] for p in route],
                                 mode='lines', name='Planned route',
                                 line=dict(color='#d1b3ff', dash='dash', width=2)))
        markers([dict(lat=sim.position[0], lon=sim.position[1])], 'Robot', '#ff4141', size=18)
        markers([dict(lat=h['position'][0], lon=h['position'][1], label=h['type'])
                 for h in sim.hazards], 'Flooded / blocked', '#ff4141', 'x', 17)

    xs, ys = zip(*bounds)
    fig.update_layout(template=None, font=dict(color='#e4eaf2'), height=550, paper_bgcolor='#101722',
                      plot_bgcolor='#101722', margin=dict(l=10, r=10, t=15, b=15),
                      legend=dict(orientation='h', y=-.02, font=dict(color='#e4eaf2')),
                      xaxis=dict(visible=False, range=[min(xs)-.03, max(xs)+.03]),
                      yaxis=dict(visible=False, range=[min(ys)-.03, max(ys)+.03],
                                 scaleanchor='x', scaleratio=1/math.cos(math.radians(25.8))))
    if satellite:
        mapbox_supported = hasattr(go, 'Scattermapbox')
        trace_class = go.Scattermapbox if mapbox_supported else go.Scattermap
        map_key = 'mapbox' if mapbox_supported else 'map'
        online = go.Figure(layout=fig.layout)
        for trace in fig.data:
            data = trace.to_plotly_json()
            data['type'] = 'scattermapbox'
            data['lon'] = data.pop('x')
            data['lat'] = data.pop('y')
            data.pop('hoverinfo', None) if data.get('hoverinfo') == 'name' else None
            data.get('line', {}).pop('dash', None)
            marker = data.get('marker', {})
            if marker:
                marker['symbol'] = 'circle'
            online.add_trace(trace_class(**{k: v for k, v in data.items() if k != 'type'}))
        online.update_layout(**{map_key: dict(
            style='white-bg', center=dict(lon=(min(xs)+max(xs))/2, lat=(min(ys)+max(ys))/2),
            zoom=8.5, layers=[dict(sourcetype='raster', source=[IMAGERY], below='traces',
                                  sourceattribution='Esri World Imagery')])})
        return online
    return fig
