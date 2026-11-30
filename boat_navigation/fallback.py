"""Lightweight, explicitly synthetic backend. Truth stays inside simulation/evaluation."""
import math
import random
from .interfaces import Detection, Observation, wrap


class Fallback:
    label='synthetic-fallback (not Gazebo, not YOLO)'
    def __init__(self,scenario):
        self._truth=scenario; self.x,self.y,self.yaw=scenario['spawn']
        self.speed=0; self.rate=0; self.t=0; self.collisions=0; self.contact=False
        self.rng=random.Random(scenario['seed']+999)

    def circles(self): return self._truth['buildings']+self._truth['obstacles']

    def ray(self,angle,maximum=30):
        best=maximum
        dx,dy=math.cos(angle),math.sin(angle)
        for o in self.circles():
            ox,oy=o['x']-self.x,o['y']-self.y
            along=ox*dx+oy*dy; perpendicular=ox*ox+oy*oy-along*along
            if along>0 and perpendicular<o['radius']**2:
                best=min(best,max(.1,along-math.sqrt(o['radius']**2-perpendicular)))
        return best

    def observe(self):
        ranges=tuple(self.ray(self.yaw-math.pi+i*math.pi/90) for i in range(180))
        return Observation(self.t,self.x+self.rng.gauss(0,.08),self.y+self.rng.gauss(0,.08),
                           wrap(self.yaw+self.rng.gauss(0,.003)),self.speed,ranges)

    def advance(self,thrust,dt=.1):
        self.speed+=(.0025*(thrust.left+thrust.right)-.6*self.speed)*dt
        self.rate+=(.002*(thrust.right-thrust.left)-1.6*self.rate)*dt
        self.yaw=wrap(self.yaw+self.rate*dt)
        nx=self.x+self.speed*math.cos(self.yaw)*dt; ny=self.y+self.speed*math.sin(self.yaw)*dt
        hit=any(math.hypot(nx-o['x'],ny-o['y'])<o['radius']+1.6 for o in self.circles())
        if hit:
            if not self.contact: self.collisions+=1
            self.speed=0
        else: self.x,self.y=nx,ny
        self.contact=hit; self.t+=dt

    def detections(self):
        detections=[]
        for p in self._truth['survivors']:
            dx,dy=p['x']-self.x,p['y']-self.y
            distance=math.hypot(dx,dy); bearing=wrap(math.atan2(dy,dx)-self.yaw)
            if distance<22 and abs(bearing)<.65:
                # Roof targets can be visible above a building; this is NOT image inference.
                if p['context']=='water' and self.ray(self.yaw+bearing)<distance-1: continue
                detections.append(Detection(p['x']+self.rng.gauss(0,.8),p['y']+self.rng.gauss(0,.8),.7))
        return detections

    def camera(self):
        import cv2
        import numpy as np
        image=np.zeros((360,640,3),dtype=np.uint8); image[:160]=[110,80,40]; image[160:]=[80,55,25]
        cv2.putText(image,'SYNTHETIC FALLBACK - NOT CAMERA / YOLO',(16,35),cv2.FONT_HERSHEY_SIMPLEX,.55,(0,220,255),1)
        cv2.putText(image,f't={self.t:.1f}s  heading={math.degrees(self.yaw):.0f}',(16,65),cv2.FONT_HERSHEY_SIMPLEX,.6,(240,240,240),1)
        return image
