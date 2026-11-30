"""Seeded test fixture only; never imported by the autonomous controller."""
import argparse
import json
import math
import random
from pathlib import Path
from xml.sax.saxutils import escape


def scenario(seed):
    rng = random.Random(seed)
    # Rows of islands leave continuous 12 m wide north/south and perimeter channels.
    buildings = [dict(x=x, y=y, radius=4.3, height=rng.uniform(3, 6))
                 for x in (-18, 0, 18) for y in (-15, 5, 25)]
    obstacles = []
    for _ in range(12):
        for attempt in range(1000):
            x, y = rng.uniform(-30, 30), rng.uniform(-27, 35)
            if all(math.hypot(x-o['x'], y-o['y']) > o['radius'] + 4.5
                   for o in buildings + obstacles):
                obstacles.append(dict(x=x, y=y, radius=.65, height=.8))
                break
    survivors = []
    for i in range(8):
        b = buildings[i]
        survivors.append(dict(x=b['x']+rng.uniform(-2, 2), y=b['y']+rng.uniform(-2, 2), z=b['height'], context='rooftop'))
    survivors += [dict(x=-27, y=rng.uniform(-20, 25), z=.05, context='water'),
                  dict(x=27, y=rng.uniform(-20, 25), z=.05, context='water')]
    return dict(seed=seed, bounds=[-36, -34, 36, 42], spawn=[rng.uniform(-27,27), -30, rng.uniform(-math.pi,math.pi)],
                buildings=buildings, obstacles=obstacles, survivors=survivors,
                wind=rng.uniform(0,3), wave_amplitude=rng.uniform(0,.15), current=0.0)


def box(name, x, y, z, sx, sy, sz, color, collide=True):
    geometry=f'<geometry><box><size>{sx} {sy} {sz}</size></box></geometry>'
    return f'<model name="{escape(name)}"><static>true</static><pose>{x} {y} {z} 0 0 0</pose><link name="body">'+(f'<collision name="collision">{geometry}</collision>' if collide else '')+f'<visual name="visual">{geometry}<material><ambient>{color}</ambient><diffuse>{color}</diffuse></material></visual></link></model>'


def human(name, p):
    # Primitive mannequin: torso, head and limbs, not a photorealistic YOLO target.
    parts=[('torso',0,0,.95,.45,.25,.65), ('head',0,0,1.48,.27,.27,.27),
           ('left_arm',0,.32,.95,.18,.18,.75), ('right_arm',0,-.32,.95,.18,.18,.75),
           ('left_leg',0,.14,.35,.19,.19,.7), ('right_leg',0,-.14,.35,.19,.19,.7)]
    out=f'<model name="{name}"><static>true</static><pose>{p["x"]} {p["y"]} {p["z"]} 0 0 0</pose><link name="body">'
    for n,x,y,z,a,b,c in parts:
        out+=f'<visual name="{n}"><pose>{x} {y} {z} 0 0 0</pose><geometry><box><size>{a} {b} {c}</size></box></geometry><material><diffuse>1 .4 .1 1</diffuse></material></visual>'
    return out+'</link></model>'


def sdf(s):
    systems=''.join(f'<plugin filename="gz-sim-{f}-system" name="gz::sim::systems::{n}"/>' for f,n in [('physics','Physics'),('user-commands','UserCommands'),('scene-broadcaster','SceneBroadcaster'),('imu','Imu'),('navsat','NavSat'),('contact','Contact')])
    systems+='<plugin filename="gz-sim-sensors-system" name="gz::sim::systems::Sensors"><render_engine>ogre2</render_engine></plugin>'
    water='''<include><uri>model://coast_waves</uri><name>water</name></include>'''
    out=f'''<?xml version="1.0"?><sdf version="1.9"><world name="storm_test">{systems}<physics name="physics" type="ignored"><max_step_size>0.004</max_step_size><real_time_factor>1</real_time_factor></physics><gravity>0 0 -9.8</gravity><spherical_coordinates><surface_model>EARTH_WGS84</surface_model><world_frame_orientation>ENU</world_frame_orientation><latitude_deg>21.30996</latitude_deg><longitude_deg>-157.8901</longitude_deg><elevation>0</elevation><heading_deg>0</heading_deg></spherical_coordinates><light name="sun" type="directional"><pose>0 0 20 0 0 0</pose><diffuse>1 1 1 1</diffuse><direction>-.3 .2 -1</direction></light>{water}'''
    out+=box('seabed',0,0,-5,200,200,1,'.1 .2 .2 1')
    for i,b in enumerate(s['buildings']):
        out+=box(f'building_{i}',b['x'],b['y'],b['height']/2,6,6,b['height'],'.4 .45 .5 1')
    for i,b in enumerate(s['obstacles']):
        out+=box(f'debris_{i}',b['x'],b['y'],.2,1,1,b['height'],'.45 .25 .1 1')
    out+=''.join(human(f'survivor_{i}',p) for i,p in enumerate(s['survivors']))
    # No custom current or wind plugin: declare unsupported forcing rather than fake it.
    return out+'</world></sdf>'


def generate(seed, output):
    path=Path(output); path.mkdir(parents=True, exist_ok=True)
    s=scenario(seed)
    (path/'world.sdf').write_text(sdf(s))
    (path/'evaluator_truth.json').write_text(json.dumps(s,indent=2))
    x,y,yaw=s['spawn']
    (path/'boat.yaml').write_text(f'- model_name: wamv\n  model_type: wam-v\n  position:\n    xyz: [{x}, {y}, 0]\n    rpy: [0, 0, {yaw}]\n')
    return s

if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('--seed',type=int,default=11); p.add_argument('--output',default='runtime/environment')
    a=p.parse_args(); generate(a.seed,a.output)
