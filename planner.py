"""Validated, multilingual household plans with local fallbacks."""
import json
from pathlib import Path
from geo import nearest_shelters, get_zone_for_point
from llm import request_json

KEYS = {'evacuate', 'leave_by', 'shelter', 'go_bag', 'home_steps', 'special_considerations', 'summary'}


def valid_plan(p):
    return (isinstance(p, dict) and set(p) == KEYS
            and type(p['evacuate']) is bool
            and isinstance(p['leave_by'], str) and bool(p['leave_by'])
            and isinstance(p['shelter'], dict)
            and all(k in p['shelter'] for k in ('name', 'lat', 'lon'))
            and all(isinstance(p[k], list) and p[k] and all(isinstance(s, str) and s for s in p[k])
                    for k in ('go_bag', 'home_steps', 'special_considerations'))
            and isinstance(p['summary'], str) and bool(p['summary']))


def make_plan(address, profile, language='English'):
    code = {'English': 'en', 'Español': 'es', 'Kreyòl ayisyen': 'ht'}[language]
    fallback = json.loads((Path(__file__).parent / 'cache' / f'plan_{code}.json').read_text(encoding='utf-8'))
    shelters = nearest_shelters(address['lat'], address['lon'], pet_friendly=bool(profile.get('pets')),
                                special_needs=bool(profile.get('powered_medical') or profile.get('mobility')))
    if not shelters:
        raise ValueError('No compatible sample shelter; contact emergency management in a real emergency.')
    fallback['shelter'] = {k: shelters[0][k] for k in ('name', 'lat', 'lon')}
    details = {
        'en': {
            'people': f"Pack water and food for {profile.get('people', 1)} people.",
            'older_adults': 'Allow extra time and check medications for older adults.',
            'kids': 'Bring child identification, comfort items and age-appropriate supplies.',
            'pets': 'Bring pet carriers, food, vaccination records and leashes.',
            'powered_medical': 'Arrange backup power and portable oxygen with your medical provider.',
            'mobility': 'Arrange accessible transportation and bring mobility aids.',
            'no_car': 'Arrange transportation assistance before departure; do not assume a ride is available.'},
        'es': {
            'people': f"Prepare agua y comida para {profile.get('people', 1)} personas.",
            'older_adults': 'Reserve tiempo adicional y revise los medicamentos de las personas mayores.',
            'kids': 'Lleve identificación infantil, objetos de consuelo y suministros para niños.',
            'pets': 'Lleve transportadoras, comida, vacunas y correas para mascotas.',
            'powered_medical': 'Coordine energía de respaldo y oxígeno portátil con su proveedor médico.',
            'mobility': 'Coordine transporte accesible y lleve ayudas de movilidad.',
            'no_car': 'Solicite ayuda de transporte antes de salir; no dé por sentado que habrá un vehículo.'},
        'ht': {
            'people': f"Prepare dlo ak manje pou {profile.get('people', 1)} moun.",
            'older_adults': 'Bay granmoun yo plis tan epi verifye medikaman yo.',
            'kids': 'Pote pyès idantite timoun yo, jwèt ak bagay yo bezwen.',
            'pets': 'Pote kaj, manje, dosye vaksen ak kòd pou bèt yo.',
            'powered_medical': 'Fè aranjman pou kouran sekou ak oksijèn pòtab avèk founisè swen an.',
            'mobility': 'Fè aranjman pou transpò aksesib epi pote aparèy pou ede deplase.',
            'no_car': 'Mande asistans transpò anvan ou pati; pa sipoze ap gen yon machin.'},
    }[code]
    fallback['go_bag'].append(details['people'])
    fallback['special_considerations'] = [details[key] for key in
        ('older_adults', 'kids', 'pets', 'powered_medical', 'mobility') if profile.get(key)]
    if not profile.get('has_car'):
        fallback['special_considerations'].append(details['no_car'])
    if not fallback['special_considerations']:
        fallback['special_considerations'] = [details['people']]
    context = {'address': address, 'zone': get_zone_for_point(address['lat'], address['lon']),
               'profile': profile, 'shelters': shelters, 'language': language,
               'demo_clock': '2022-09-27T12:00:00Z', 'storm_arrival': '2022-09-28T18:00:00Z'}
    def validate(p):
        return valid_plan(p) and p['shelter'] == fallback['shelter'] and p['leave_by'] == fallback['leave_by']
    return request_json('Create a household simulation plan in the requested language. Keep the exact keys, shelter and leave_by of this template. '
                        + json.dumps({'context': context, 'template': fallback}), fallback, validate)
