"""Pixel-space geometry and time-based exponential smoothing."""
import math

def angle(a, b, c):
    """Return angle ABC in degrees, or None for degenerate/nonfinite inputs."""
    if not all(math.isfinite(v) for p in (a,b,c) for v in p):
        return None
    u = (a[0]-b[0], a[1]-b[1]); v = (c[0]-b[0], c[1]-b[1])
    norm = math.hypot(*u) * math.hypot(*v)
    if norm < 1e-8:
        return None
    return math.degrees(math.acos(max(-1, min(1, (u[0]*v[0]+u[1]*v[1])/norm))))

def pixel_point(lm, width, height):
    if not all(math.isfinite(v) and 0 <= v <= 1 for v in (lm.x,lm.y)):
        return None
    return lm.x * width, lm.y * height

def lean_angle(shoulder, hip):
    return angle(shoulder, hip, (hip[0], hip[1]-100))

class Smoother:
    def __init__(self, tau_ms=100):
        self.tau = tau_ms
        self.reset()

    def reset(self):
        self.value = self.timestamp = None

    def update(self, value, timestamp):
        if self.value is None or self.tau <= 0:
            self.value = value
        else:
            alpha = 1-math.exp(-(timestamp-self.timestamp)/self.tau)
            self.value += alpha*(value-self.value)
        self.timestamp = timestamp
        return self.value
