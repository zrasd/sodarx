"""Wind diagnostics computed from SODAR profiles."""

from __future__ import annotations

import math
from statistics import mean, pstdev


def is_positive(value) -> bool:
    try:
        return float(value) > 0
    except (TypeError, ValueError):
        return False


def shear_exponent(v1, v2, z1, z2):
    """Power-law wind shear exponent alpha.

    alpha = ln(v2/v1) / ln(z2/z1).
    Returns None if the layer is invalid.
    """
    try:
        v1 = float(v1)
        v2 = float(v2)
        z1 = float(z1)
        z2 = float(z2)
    except (TypeError, ValueError):
        return None
    if v1 <= 0 or z1 <= 0 or z2 <= z1:
        return None
    return math.log(v2 / v1) / math.log(z2 / z1)


def velocity_difference(v1, v2):
    try:
        return float(v2) - float(v1)
    except (TypeError, ValueError):
        return None


def turbulence_proxy(sigma, speed):
    """Simple turbulence proxy TI = sigma / speed."""
    try:
        sigma = float(sigma)
        speed = float(speed)
    except (TypeError, ValueError):
        return None
    if speed <= 0:
        return None
    return sigma / speed


def wind_components(speed, direction):
    """Convert meteorological wind direction to u/v components.

    Direction is the direction the wind comes from, measured clockwise from
    north. u is eastward and v is northward.
    """
    try:
        speed = float(speed)
        direction = float(direction)
    except (TypeError, ValueError):
        return None, None
    if speed < 0:
        return None, None
    radians = math.radians(direction)
    u = -speed * math.sin(radians)
    v = -speed * math.cos(radians)
    return u, v


def wind_power_density(speed, rho: float = 1.225) -> float | None:
    try:
        speed = float(speed)
        rho = float(rho)
    except (TypeError, ValueError):
        return None
    if speed < 0 or rho <= 0:
        return None
    return 0.5 * rho * speed ** 3


def mean_std(values):
    """Return mean and population standard deviation for a list of numbers."""
    clean = [float(v) for v in values if v is not None]
    if not clean:
        return None, None
    return mean(clean), pstdev(clean)

