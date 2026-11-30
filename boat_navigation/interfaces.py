from dataclasses import dataclass
import math

LAT0, LON0 = 21.30996, -157.8901


def geographic(x, y, lat0=LAT0, lon0=LON0):
    return lat0 + math.degrees(y / 6378137), lon0 + math.degrees(x / (6378137 * math.cos(math.radians(lat0))))


def local(lat, lon, lat0=LAT0, lon0=LON0):
    return math.radians(lon-lon0)*6378137*math.cos(math.radians(lat0)), math.radians(lat-lat0)*6378137


def wrap(a):
    return (a + math.pi) % (2*math.pi) - math.pi


@dataclass(frozen=True)
class Observation:
    t: float
    x: float
    y: float
    yaw: float
    speed: float
    ranges: tuple
    angle_min: float = -math.pi
    angle_increment: float = math.pi/90

    def valid(self):
        return (all(math.isfinite(v) for v in (self.t,self.x,self.y,self.yaw,self.speed,self.angle_min,self.angle_increment))
                and self.angle_increment > 0 and len(self.ranges) >= 16
                and all(not math.isnan(r) and r > 0 for r in self.ranges))


@dataclass(frozen=True)
class Detection:
    """Sensor-derived candidate; never expose simulator survivor identities."""
    x: float
    y: float
    confidence: float
    source: str = 'synthetic-fallback'
    distance_method: str = 'synthetic noisy simulator observation'

    def valid(self):
        return all(math.isfinite(v) for v in (self.x, self.y, self.confidence)) and 0 <= self.confidence <= 1


@dataclass(frozen=True)
class Thrust:
    left: float = 0
    right: float = 0

    def __post_init__(self):
        if not all(math.isfinite(x) and abs(x)<=1000 for x in (self.left,self.right)):
            raise ValueError('Unsafe thrust')
