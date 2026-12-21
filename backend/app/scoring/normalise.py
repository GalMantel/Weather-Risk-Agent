"""Fixed-anchor normalisation and bands."""
from app.scoring.config import BANDS, TOP_BAND


def linear(value: float, full_scale: float) -> float:
    """clamp(value / full_scale, 0, 1) * 100."""
    return max(0.0, min(1.0, value / full_scale)) * 100.0


def clamp100(value: float) -> float:
    return max(0.0, min(100.0, value))


def band(score: float) -> str:
    for limit, name in BANDS:
        if score < limit:
            return name
    return TOP_BAND
