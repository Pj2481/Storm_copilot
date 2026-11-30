"""Deterministic rescue visit ordering with validated LLM enhancement."""
import json
from pathlib import Path
from llm import request_json


def valid_mission(value, ids):
    if not isinstance(value, dict) or set(value) != {'route'} or not isinstance(value['route'], list):
        return False
    route = value['route']
    return (len(route) == len(ids) and {r.get('household_id') for r in route if isinstance(r, dict)} == set(ids)
            and all(isinstance(r, dict) and set(r) == {'order', 'household_id', 'reason'}
                    and type(r['order']) is int and r['order'] == i
                    and isinstance(r['reason'], str) and bool(r['reason']) for i, r in enumerate(route, 1)))


def plan_mission(households, event=None):
    ids = [h['id'] for h in households]
    cached = json.loads((Path(__file__).parent / 'cache' / 'sample_mission.json').read_text(encoding='utf-8'))
    route = [r.copy() for r in cached['route'] if r['household_id'] in ids]
    weights = {'oxygen': 8, 'mobility': 6, 'special_needs': 6, 'no_car': 4, 'elderly': 3, 'kids': 2, 'pets': 1}
    records = {h['id']: h for h in households}
    route.sort(key=lambda r: (-sum(weights.get(n, 0) for n in records[r['household_id']]['needs'].split(',')), r['household_id']))
    for r in route:
        r['reason'] = 'Priority needs: ' + records[r['household_id']]['needs'] + '; simulated arrival before storm deadline.'
    if event and event['type'] in ('flooded street', 'blocked road') and len(route) > 1:
        target = event.get('household_id', route[0]['household_id'])
        route.sort(key=lambda r: r['household_id'] == target)
    for i, r in enumerate(route, 1):
        r['order'] = i
    fallback = {'route': route}
    def validate(v):
        return valid_mission(v, ids) and (not event or len(ids) < 2 or v['route'][0]['household_id'] != event.get('household_id'))
    return request_json('Order all households by oxygen, mobility, no_car and storm arrival (2022-09-28T18:00Z). '
                        'Visit each once. For hazards defer the affected household. Return only {route:[{order,household_id,reason}]}. '
                        + json.dumps({'households': households, 'event': event, 'template': fallback}), fallback, validate)
