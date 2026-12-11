"""Validated configuration, with no dependence on GUI or MediaPipe."""
from dataclasses import asdict, dataclass
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

@dataclass(frozen=True)
class Config:
    quality: float = .5
    stand_angle: float = 160
    enter_angle: float = 145
    bottom_angle: float = 110
    rise_angle: float = 120
    stand_ms: int = 300
    enter_ms: int = 150
    bottom_ms: int = 200
    rise_ms: int = 150
    loss_ms: int = 250
    min_rep_ms: int = 800
    max_rep_ms: int = 12000
    lean_angle: float = 55
    lean_ms: int = 400
    smooth_tau_ms: float = 100

    def __post_init__(self):
        import math
        for k, v in asdict(self).items():
            if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
                raise ValueError(f'配置 {k} 必须为有限数字')
        if not 0 <= self.quality <= 1:
            raise ValueError('quality须在0到1之间')
        if not 0 < self.bottom_angle < self.rise_angle < self.enter_angle < self.stand_angle <= 180:
            raise ValueError('角度须满足 bottom < rise < enter < stand <= 180')
        if any(getattr(self, k) < 0 for k in ('stand_ms','enter_ms','bottom_ms','rise_ms','loss_ms','lean_ms','smooth_tau_ms')):
            raise ValueError('时间参数不可为负')
        if self.min_rep_ms < 0 or self.max_rep_ms < self.min_rep_ms:
            raise ValueError('动作时长范围无效')
        if not 0 <= self.lean_angle <= 180:
            raise ValueError('躯干角阈值无效')

    def to_dict(self):
        return asdict(self)

def load_config(path=None):
    p = Path(path) if path else ROOT/'config'/'default.json'
    return Config(**json.loads(p.read_text(encoding='utf-8-sig'))) if p.exists() else Config()
