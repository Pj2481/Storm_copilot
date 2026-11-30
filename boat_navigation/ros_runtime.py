"""ROS sensor adapter; no simulator truth subscriptions."""
import argparse
import math
import threading
import time
from collections import deque

from .interfaces import Observation, Thrust, local
from .server import Mission, serve


class RosBackend:
    label='ROS 2 / VRX Gazebo — camera YOLO'
    def __init__(self,node,topics,weights=None):
        import rclpy
        from rclpy.qos import qos_profile_sensor_data
        from sensor_msgs.msg import NavSatFix,Imu,LaserScan,Image,CameraInfo
        from std_msgs.msg import Float64
        self.node=node; self.lock=threading.RLock(); self.fix=None; self.yaw=None; self.scan=None
        self.received={}; self.image=None; self.intrinsics=None; self.history=deque(maxlen=50)
        self.previous=None; self.perception=None; self.weights=weights; self.sensor_error='Waiting for sensors'
        self.lat0=topics.get('latitude',21.30996); self.lon0=topics.get('longitude',-157.8901)
        self.publishers=[node.create_publisher(Float64,f'/wamv/thrusters/{side}/thrust',10) for side in ('left','right')]
        self.Float64=Float64
        self.subscriptions=[]
        def subscribe(typ,key,callback):
            def wrapped(msg):
                with self.lock:
                    callback(msg); self.received[key]=time.monotonic()
            self.subscriptions.append(node.create_subscription(typ,topics[key],wrapped,qos_profile_sensor_data))
        subscribe(NavSatFix,'gps',self.gps)
        subscribe(Imu,'imu',self.imu)
        subscribe(LaserScan,'lidar',self.lidar)
        subscribe(Image,'camera',self.camera_message)
        subscribe(CameraInfo,'camera_info',lambda msg:setattr(self,'intrinsics',(msg.k[0],msg.k[2])))

    def stamp(self,msg): return msg.header.stamp.sec+msg.header.stamp.nanosec*1e-9

    def gps(self,msg):
        if msg.status.status<0 or not all(math.isfinite(v) for v in (msg.latitude,msg.longitude)): return
        x,y=local(msg.latitude,msg.longitude,self.lat0,self.lon0)
        self.fix=(x,y,self.stamp(msg))

    def imu(self,msg):
        q=msg.orientation
        if not all(math.isfinite(v) for v in (q.x,q.y,q.z,q.w)) or abs(q.x*q.x+q.y*q.y+q.z*q.z+q.w*q.w-1)>.1: return
        self.yaw=(math.atan2(2*(q.w*q.z+q.x*q.y),1-2*(q.y*q.y+q.z*q.z)),self.stamp(msg))

    def lidar(self,msg):
        count=len(msg.ranges)
        width=round((msg.angle_max-msg.angle_min)/msg.angle_increment)+1 if msg.angle_increment>0 else 0
        if width<16 or count<width: return
        rows=max(1,count//width)
        ranges=tuple(min(msg.ranges[j*width+i] for j in range(rows)) for i in range(width))
        self.scan=(ranges,msg.angle_min,msg.angle_increment,self.stamp(msg))

    def camera_message(self,msg):
        import numpy as np
        import cv2
        if msg.encoding not in ('rgb8','bgr8','rgba8','bgra8'): return
        channels=4 if 'a8' in msg.encoding else 3
        raw=np.frombuffer(msg.data,dtype=np.uint8).reshape(msg.height,msg.step)
        image=raw[:,:msg.width*channels].reshape(msg.height,msg.width,channels).copy()
        if msg.encoding=='rgb8': image=cv2.cvtColor(image,cv2.COLOR_RGB2BGR)
        elif msg.encoding=='rgba8': image=cv2.cvtColor(image,cv2.COLOR_RGBA2BGR)
        elif msg.encoding=='bgra8': image=cv2.cvtColor(image,cv2.COLOR_BGRA2BGR)
        self.image=image
        if self.perception and self.intrinsics and self.history:
            stamp=self.stamp(msg); observation=min(self.history,key=lambda o:abs(o.t-stamp))
            if abs(observation.t-stamp)<.2:
                self.perception.process(image,*self.intrinsics,observation,stamp)

    def observe(self):
        with self.lock:
            now=time.monotonic()
            if any(now-self.received.get(k,-1e9)>.8 for k in ('gps','imu','lidar')) or not all((self.fix,self.yaw,self.scan)):
                self.sensor_error='Missing or stale navigation sensors'
                return Observation(0,float('nan'),0,0,0,())
            x,y,t=self.fix; yaw,imu_t=self.yaw; ranges,amin,inc,scan_t=self.scan
            if max(t,imu_t,scan_t)-min(t,imu_t,scan_t)>.5:
                self.sensor_error='Sensor timestamp mismatch'; return Observation(0,float('nan'),0,0,0,())
            speed=0
            if self.previous and t>self.previous[2]: speed=math.hypot(x-self.previous[0],y-self.previous[1])/(t-self.previous[2])
            self.previous=self.fix
            observation=Observation(scan_t,x,y,yaw,min(speed,10),ranges,amin,inc)
            if observation.valid(): self.history.append(observation); self.sensor_error=None
            return observation

    def advance(self,thrust):
        if self.sensor_error: thrust=Thrust()
        for publisher,value in zip(self.publishers,(thrust.left,thrust.right)):
            message=self.Float64(); message.data=float(value); publisher.publish(message)

    def camera(self):
        with self.lock: return self.image.copy() if self.image is not None else None


def main():
    import rclpy
    import yaml
    from .perception import YoloPerception
    p=argparse.ArgumentParser(); p.add_argument('--config',default='config/sensors.yaml'); p.add_argument('--weights'); p.add_argument('--port',type=int,default=8080)
    args,rosargs=p.parse_known_args(); rclpy.init(args=rosargs)
    node=rclpy.create_node('storm_copilot')
    with open(args.config) as file: topics=yaml.safe_load(file)
    backend=RosBackend(node,topics,args.weights); mission=Mission(backend)
    mission.reporter.lat0=topics['latitude']; mission.reporter.lon0=topics['longitude']
    if args.weights: backend.perception=YoloPerception(args.weights,mission.reporter)
    else: backend.label='ROS 2 / VRX Gazebo — YOLO DISABLED (no weights)'
    server=serve(mission,args.port); threading.Thread(target=server.serve_forever,daemon=True).start()
    def tick():
        try:
            mission.tick()
        except Exception as exc:
            mission.error=str(exc); mission.nav.command('estop'); backend.advance(Thrust())
    node.create_timer(.1,tick)
    try: rclpy.spin(node)
    finally: backend.advance(Thrust()); server.shutdown(); node.destroy_node(); rclpy.shutdown()

if __name__=='__main__': main()
