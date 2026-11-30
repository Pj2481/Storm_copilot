"""Evaluator owns truth; controller sees only sensor observations."""
import argparse
import json
import math
from pathlib import Path
import subprocess
import sys
import time

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from simulation.test_environment.generate import scenario
from storm_copilot.fallback import Fallback
from storm_copilot.navigation import Navigator
from storm_copilot.perception import Reporter


def evaluate(seed,duration=180):
    truth=scenario(seed); sim=Fallback(truth); nav=Navigator(); reporter=Reporter(); nav.command('start')
    started=time.monotonic()
    for _ in range(round(duration/.2)):
        observation=sim.observe(); command=nav.step(observation); sim.advance(command,.2)
        if nav.state=='searching':
            for x,y,c in sim.synthetic_detections(): reporter.add(x,y,c,'synthetic-fallback')
        if nav.state in ('complete','failed'): break
    # One-to-one matching prevents duplicates from inflating recall.
    unmatched=set(range(len(truth['survivors']))); errors=[]; false=0
    for report in reporter.reports:
        candidates=[(math.hypot(report['x']-truth['survivors'][i]['x'],report['y']-truth['survivors'][i]['y']),i) for i in unmatched]
        if candidates and min(candidates)[0]<=4:
            distance,i=min(candidates); unmatched.remove(i); errors.append(distance)
        else: false+=1
    cells={(x,y) for x in range(-17,18) for y in range(-16,21)
           if all(math.hypot(x*2-o['x'],y*2-o['y'])>o['radius']+1.6 for o in sim.circles())}
    observed=len(cells & nav.seen)
    return dict(seed=seed,backend=sim.label,simulated_seconds=round(sim.t,2),wall_seconds=round(time.monotonic()-started,3),
                status=nav.state,completion_time_seconds=round(sim.t,2) if nav.state=='complete' else None,
                survivor_detection_rate=len(errors)/len(truth['survivors']),false_detections=false,
                search_coverage_percent=round(100*observed/len(cells),2),coverage_definition='LiDAR observed navigable 2m cell centres / evaluator free cell centres',
                collision_count=sim.collisions,survivor_localization_mean_error_m=sum(errors)/len(errors) if errors else None,
                reports=len(reporter.reports),survivors=len(truth['survivors']),evaluation_timeout=nav.state not in ('complete','failed'))


def main():
    parser=argparse.ArgumentParser(); parser.add_argument('--seeds',default='11,29,47,83,101'); parser.add_argument('--duration',type=float,default=180)
    args=parser.parse_args()
    tests=subprocess.run([sys.executable,'-m','unittest','discover','-s','tests','-v'],cwd=ROOT)
    if tests.returncode: return tests.returncode
    results=[evaluate(int(seed),args.duration) for seed in args.seeds.split(',')]
    report=dict(disclaimer='SYNTHETIC fallback observations, not YOLO or Gazebo performance. Timeouts are not mission completions.',
                scenarios=results,unavailable=['Gazebo multi-seed autonomous mission metrics','YOLO accuracy on real survivor images','Generative AI response quality without provider'])
    path=ROOT/'reports'/'fallback_evaluation.json'; path.parent.mkdir(exist_ok=True); path.write_text(json.dumps(report,indent=2,allow_nan=False))
    print(json.dumps(report,indent=2)); return 0

if __name__=='__main__': sys.exit(main())
