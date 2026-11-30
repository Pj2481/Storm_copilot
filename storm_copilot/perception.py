"""Real YOLO inference is optional; synthetic detections use a separate explicit source."""
import math
from datetime import datetime, timezone
from pathlib import Path
from .interfaces import geographic


class Reporter:
    def __init__(self,evidence='runtime/evidence',lat0=21.30996,lon0=-157.8901):
        self.reports=[]; self.evidence=Path(evidence); self.lat0=lat0; self.lon0=lon0

    def add(self,x,y,confidence,source,image=None,distance_method='lidar-camera'):
        if not all(math.isfinite(v) for v in (x,y,confidence)) or not 0<=confidence<=1: return None
        if any(math.hypot(x-r['x'],y-r['y'])<4 for r in self.reports): return None
        lat,lon=geographic(x,y,self.lat0,self.lon0)
        report=dict(id=len(self.reports)+1,x=x,y=y,latitude=lat,longitude=lon,confidence=confidence,
                    timestamp=datetime.now(timezone.utc).isoformat(),source=source,distance_method=distance_method,
                    evidence=None,review='unconfirmed — operator review required')
        if image is not None:
            import cv2
            self.evidence.mkdir(parents=True,exist_ok=True)
            path=self.evidence/f'survivor_{report["id"]}.jpg'
            if cv2.imwrite(str(path),image): report['evidence']=str(path)
        self.reports.append(report)
        return report


class YoloPerception:
    def __init__(self,weights,reporter):
        from ultralytics import YOLO
        self.model=YOLO(weights); self.reporter=reporter
        self.frames=0; self.boxes=0

    def process(self,image,fx,cx,observation,scan_time,camera_yaw=0,camera_x=.75,camera_y=.1):
        if not observation.valid() or abs(observation.t-scan_time)>.25: return []
        if not fx>0: return []
        self.frames+=1
        results=self.model.predict(image,classes=[0],conf=.35,verbose=False)
        added=[]
        for result in results:
            for box in result.boxes:
                self.boxes+=1
                x1,y1,x2,y2=box.xyxy[0].tolist()
                bearing=-math.atan(((x1+x2)/2-cx)/fx)+camera_yaw
                samples=[r for i,r in enumerate(observation.ranges)
                         if abs((observation.angle_min+i*observation.angle_increment-bearing+math.pi)%(2*math.pi)-math.pi)<.04 and math.isfinite(r) and 1<r<40]
                if not samples: continue
                distance=sorted(samples)[len(samples)//2]
                a=observation.yaw+bearing
                px=observation.x+camera_x*math.cos(observation.yaw)-camera_y*math.sin(observation.yaw)
                py=observation.y+camera_x*math.sin(observation.yaw)+camera_y*math.cos(observation.yaw)
                report=self.reporter.add(px+distance*math.cos(a),py+distance*math.sin(a),float(box.conf[0]),'yolo-camera',image)
                if report: added.append(report)
        return added
