"""Collect actual ROS messages; a topic name alone is not a sensor check."""
import json
import math
import sys
import time
from pathlib import Path


def main():
    import rclpy
    import yaml
    from rclpy.qos import qos_profile_sensor_data
    from sensor_msgs.msg import NavSatFix,Imu,LaserScan,Image,CameraInfo
    rclpy.init(); node=rclpy.create_node('storm_sensor_check')
    topics=yaml.safe_load(Path('config/sensors.yaml').read_text())
    messages={}; subscriptions=[]
    for key,typ in [('gps',NavSatFix),('imu',Imu),('lidar',LaserScan),('camera',Image),('camera_info',CameraInfo)]:
        subscriptions.append(node.create_subscription(typ,topics[key],lambda msg,k=key: messages.__setitem__(k,msg),qos_profile_sensor_data))
    end=time.monotonic()+40
    while time.monotonic()<end and len(messages)<5: rclpy.spin_once(node,timeout_sec=.2)
    checks={k:False for k in ('gps','imu','lidar','camera','camera_info')}
    if 'gps' in messages:
        m=messages['gps']; checks['gps']=math.isfinite(m.latitude) and math.isfinite(m.longitude) and m.status.status>=0
    if 'imu' in messages:
        q=messages['imu'].orientation; checks['imu']=abs(q.x*q.x+q.y*q.y+q.z*q.z+q.w*q.w-1)<.1
    if 'lidar' in messages:
        m=messages['lidar']; checks['lidar']=len(m.ranges)>16 and any(math.isfinite(r) and r>0 for r in m.ranges)
    if 'camera' in messages:
        m=messages['camera']; checks['camera']=m.width>0 and m.height>0 and len(m.data)>=m.step*m.height
        try:
            import cv2
            import numpy as np
            raw=np.frombuffer(m.data,dtype=np.uint8).reshape(m.height,m.step)
            channels=4 if 'a8' in m.encoding else 3
            image=raw[:,:m.width*channels].reshape(m.height,m.width,channels)
            if m.encoding=='rgb8': image=cv2.cvtColor(image,cv2.COLOR_RGB2BGR)
            Path('reports').mkdir(exist_ok=True); cv2.imwrite('reports/gazebo_camera.jpg',image)
        except Exception as exc: checks['image_save_error']=str(exc)
    if 'camera_info' in messages: checks['camera_info']=bool(messages['camera_info'].k[0]>0)
    checks={key:bool(value) if key!='image_save_error' else value for key,value in checks.items()}
    result=dict(source='actual ROS messages from running Gazebo',checks=checks,topics=topics)
    Path('reports').mkdir(exist_ok=True); Path('reports/sensors.json').write_text(json.dumps(result,indent=2))
    print(json.dumps(result,indent=2)); node.destroy_node(); rclpy.shutdown()
    return 0 if all(checks[k] is True for k in ('gps','imu','lidar','camera','camera_info')) else 1

if __name__=='__main__': sys.exit(main())
