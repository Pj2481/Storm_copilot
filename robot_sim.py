"""Pure, deterministic waypoint simulation; never controls real hardware."""
from mission_planner import plan_mission


class RobotSim:
    def __init__(self, households):
        self.households = {h['id']: h for h in households}
        self.route = plan_mission(households)['route']
        self.position = (25.81, -80.23)
        self.visited = []
        self.help_needed = []
        self.hazards = []
        self.log = ['Mission initialized; fixed historical simulation clock.']
        self.events = set()
        self.phase = 0
        self.detour = None
        self.path = [self.position]
        self.reroutes = 0

    @property
    def done(self):
        return not self.route

    def trigger_event(self, kind):
        if not self.route:
            return
        event = {'type': kind, 'household_id': self.route[0]['household_id'], 'position': self.position}
        self.log.append(f"Event: {kind} at {event['household_id']}")
        if kind == 'household needs evacuation help':
            self.help_needed.append(event['household_id'])
        else:
            self.hazards.append(event)
            remaining = [self.households[r['household_id']] for r in self.route]
            self.route = plan_mission(remaining, event)['route']
            self.detour = (self.position[0] + .008, self.position[1] - .008)
            self.reroutes += 1
            self.log.append('Rerouted remaining visits; safe demo detour inserted (not street navigation).')
        self.phase = 0

    def step(self):
        if self.done:
            return
        scripted = {1: 'flooded street', 3: 'blocked road', 5: 'household needs evacuation help'}
        count = len(self.visited)
        if count in scripted and count not in self.events:
            self.events.add(count)
            self.trigger_event(scripted[count])
        if self.detour:
            self.position = self.detour
            self.detour = None
        else:
            h = self.households[self.route[0]['household_id']]
            target = (h['lat'], h['lon'])
            self.phase += 1
            if self.phase == 3:
                self.position = target
                self.visited.append(h['id'])
                self.route.pop(0)
                self.log.append(f"Visited {h['id']}: {h['needs']}")
                self.phase = 0
            else:
                self.position = tuple(a + (b-a)/(4-self.phase) for a, b in zip(self.position, target))
        self.path.append(self.position)
        count = len(self.visited)
        if count in scripted and count not in self.events and not self.done:
            self.events.add(count)
            self.trigger_event(scripted[count])

    def report(self):
        return ('# Rescue Robot — SIMULATION report\n\n'
                + f'Households visited: {len(self.visited)}\n\n' + ', '.join(self.visited)
                + f'\n\nNeeding evacuation help: {len(self.help_needed)} — ' + ', '.join(self.help_needed)
                + f'\n\nHazards found: {len(self.hazards)}\n\n'
                + '\n'.join('- ' + item for item in self.log)
                + '\n\nSynthetic data. Not emergency guidance or a real robot controller.\n')
