import heapq
import math
from .interfaces import Thrust, wrap


class PID:
    def __init__(self, kp, ki=0, kd=0, limit=500):
        self.kp,self.ki,self.kd,self.limit=kp,ki,kd,limit
        self.integral=0; self.previous=None

    def reset(self):
        self.integral=0; self.previous=None

    def update(self,error,dt):
        dt=max(.001,min(dt,.5))
        derivative=0 if self.previous is None else (error-self.previous)/dt
        proposed=max(-self.limit,min(self.limit,self.integral+error*dt))
        value=self.kp*error+self.ki*proposed+self.kd*derivative
        if abs(value)<self.limit: self.integral=proposed
        self.previous=error
        return max(-self.limit,min(self.limit,value))


class Navigator:
    """Sensor-only grid exploration; map starts unknown, never loads world models."""
    def __init__(self,bounds=(-36,-34,36,42),base=None):
        self.bounds=bounds; self.base=base; self.state='idle'
        self.occupied=set(); self.seen=set(); self.visited=set(); self.trajectory=[]
        self.route=[]; self.goal=None; self.last_t=None; self.start_t=None
        self.heading=PID(240,2,35,400); self.speed=PID(140,8,0,400)
        self.reason='Waiting for operator'; self.last_progress=0; self.last_position=None

    def cell(self,x,y): return round(x/2),round(y/2)
    def inside(self,c):
        x,y=c[0]*2,c[1]*2
        return self.bounds[0]+3<=x<=self.bounds[2]-3 and self.bounds[1]+3<=y<=self.bounds[3]-3

    def command(self,command):
        if self.state=='emergency_stop': return
        if command=='estop': self.state='emergency_stop'; self.reason='Operator emergency stop'
        elif command=='pause': self.state='paused'; self.reason='Paused'
        elif command=='start' and self.state in ('idle','paused'): self.state='searching'; self.reason='Sensor-based exploration'
        elif command=='return': self.state='returning'; self.route=[]; self.goal=None; self.reason='Operator return request'
        else: return
        self.heading.reset(); self.speed.reset()

    def update_map(self,o):
        start=self.cell(o.x,o.y)
        for i,r in enumerate(o.ranges):
            a=o.yaw+o.angle_min+i*o.angle_increment
            distance=min(r,22)
            for k in range(int(distance/1.5)):
                self.seen.add(self.cell(o.x+k*1.5*math.cos(a),o.y+k*1.5*math.sin(a)))
            if r<22:
                c=self.cell(o.x+r*math.cos(a),o.y+r*math.sin(a))
                for dx in (-1,0,1):
                    for dy in (-1,0,1): self.occupied.add((c[0]+dx,c[1]+dy))
        self.visited.add(start)

    def path(self,start,goal):
        queue=[(0,start)]; cost={start:0}; previous={}
        while queue:
            _,c=heapq.heappop(queue)
            if c==goal:
                out=[c]
                while c in previous: c=previous[c]; out.append(c)
                return list(reversed(out))
            for dx,dy in ((1,0),(-1,0),(0,1),(0,-1)):
                n=c[0]+dx,c[1]+dy
                if not self.inside(n) or n in self.occupied: continue
                new=cost[c]+1
                if new<cost.get(n,1e9):
                    cost[n]=new; previous[n]=c
                    heapq.heappush(queue,(new+abs(n[0]-goal[0])+abs(n[1]-goal[1]),n))
        return []

    def step(self,o):
        if not o.valid(): self.reason='Invalid sensor data'; return Thrust()
        if self.last_t is not None and o.t<=self.last_t: return Thrust()
        dt=.1 if self.last_t is None else o.t-self.last_t
        self.last_t=o.t
        if self.base is None: self.base=(o.x,o.y)
        if self.start_t is None: self.start_t=o.t
        self.update_map(o)
        if not self.trajectory or math.hypot(o.x-self.trajectory[-1][0],o.y-self.trajectory[-1][1])>.5:
            self.trajectory.append([o.x,o.y]); self.trajectory=self.trajectory[-5000:]
        if self.state not in ('searching','returning'): return Thrust()
        if o.t-self.start_t>600 and self.state=='searching':
            self.state='returning'; self.route=[]; self.reason='Mission time limit'
        if self.state=='returning' and math.hypot(o.x-self.base[0],o.y-self.base[1])<2:
            self.state='complete'; self.reason='Returned to base'; return Thrust()
        start=self.cell(o.x,o.y)
        if self.route and any(c in self.occupied for c in self.route[:5]): self.route=[]
        while self.route and math.hypot(self.route[0][0]*2-o.x,self.route[0][1]*2-o.y)<1.5: self.route.pop(0)
        if not self.route:
            if self.state=='returning': goals=[self.cell(*self.base)]
            else:
                goals=[(x,y) for x in range(-30,31,3) for y in range(-28,37,3)
                       if self.inside((x,y)) and (x,y) not in self.occupied and (x,y) not in self.visited]
                goals.sort(key=lambda c: math.hypot(c[0]-start[0],c[1]-start[1])+(3 if c in self.seen else 0))
            for goal in goals[:40]:
                route=self.path(start,goal)
                if route: self.route=route[1:]; self.goal=goal; break
            if not self.route:
                if self.state=='searching': self.state='returning'; self.reason='No reachable search goals'
                else: self.state='failed'; self.reason='No safe route to base'
                return Thrust()
        target=self.route[0]; desired=math.atan2(target[1]*2-o.y,target[0]*2-o.x)
        error=wrap(desired-o.yaw)
        front=[r for i,r in enumerate(o.ranges) if abs(wrap(o.angle_min+i*o.angle_increment))<.4]
        clearance=min(front,default=0)
        if clearance<3.5:
            left=sum(min(r,15) for i,r in enumerate(o.ranges) if 0<wrap(o.angle_min+i*o.angle_increment)<1.5)
            right=sum(min(r,15) for i,r in enumerate(o.ranges) if -1.5<wrap(o.angle_min+i*o.angle_increment)<0)
            error=1.2 if left>=right else -1.2
            forward=0
        else:
            forward=self.speed.update(max(0,1.4*math.cos(error))-o.speed,dt) if abs(error)<1.0 else 0
        turn=self.heading.update(error,dt)
        return Thrust(max(-600,min(600,forward-turn)),max(-600,min(600,forward+turn)))
