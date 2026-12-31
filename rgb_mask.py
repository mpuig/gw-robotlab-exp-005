"""Stateless RGB-only development baseline; no calibration or trajectory inputs."""

import numpy as np


def classify(rgb: np.ndarray) -> bool | None:
    if rgb.shape != (480, 640, 3) or rgb.dtype != np.uint8:
        raise ValueError("Expected a 640 x 480 RGB capture")
    r, g, b = rgb.astype(np.int16).transpose(2, 0, 1)
    by, bx = np.nonzero((b > 30) & (5 * b > 9 * r) & (6 * b > 7 * g))
    oy, ox = np.nonzero((r > 60) & (5 * g < 3 * r) & (4 * b < r))
    if bx.size < 500 or ox.size < 20:
        return None
    # Test the complete visible orange bounding box against the blue envelope.
    return bool(
        bx.min() <= ox.min()
        and ox.max() <= bx.max()
        and by.min() <= oy.min()
        and oy.max() <= by.max()
    )
