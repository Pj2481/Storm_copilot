"""Headless end-to-end demo: terminal targets -> autonomous boat -> confirmations.

Runs the full integrated workflow without Streamlit so it works anywhere:
picks households from the teammate's data, dispatches the boat on each mission
type, and prints live status plus arrival confirmations. SIMULATION ONLY.
"""
import argparse
import csv
import json
from pathlib import Path

from boat_navigation.teammate_adapter import BoatMission, MISSION_TYPES


def main():
    p = argparse.ArgumentParser(description='Integrated Storm Copilot boat demo (simulation)')
    p.add_argument('--mission', default='resource_delivery', choices=sorted(MISSION_TYPES))
    p.add_argument('--seed', type=int, default=29)
    p.add_argument('--targets', type=int, default=3)
    args = p.parse_args()

    with open(Path(__file__).parent / 'data' / 'households.csv', newline='', encoding='utf-8') as f:
        households = list(csv.DictReader(f))
    targets = [dict(id=h['id'], lat=float(h['lat']), lon=float(h['lon']), needs=h['needs'])
               for h in households[:args.targets]]

    print(f"Dispatching {MISSION_TYPES[args.mission]['label']} to: "
          + ', '.join(t['id'] for t in targets))
    mission = BoatMission(targets, mission_type=args.mission, seed=args.seed)
    if not mission.accepted:
        raise SystemExit(f'Targets rejected: {mission.nav.reason}')

    last_print = -5.0
    printed = 0
    while mission.step():
        status = mission.status()
        if status['time_s'] - last_print >= 5.0:
            last_print = status['time_s']
            pos = status['position']
            print(f"  t={status['time_s']:6.1f}s  {status['status']:<10} "
                  f"({pos['latitude']:.5f}, {pos['longitude']:.5f}) "
                  f"hdg {pos['heading_deg']:>6}°")
        while printed < len(mission.confirmations):
            print('  >>> ' + mission.confirmations[printed]['message'])
            printed += 1

    status = mission.return_to_base()
    print(json.dumps(dict(final_status=status['status'], reason=status['reason'],
                          reached=status['reached'], collisions=status['collisions'],
                          duration_s=status['time_s']), indent=2))
    return 0 if status['collisions'] == 0 and status['reached'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
