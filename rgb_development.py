"""Fixed-view RGB verifiers. Neither sees time, identity, motion or geometry."""

import numpy as np

# Bottom of visible orange must also be near the camera-facing blue edge.
MAX_GAP = {"overview": 34, "overhead": 17}


def observe(rgb, view):
    if rgb.shape != (480, 640, 3) or rgb.dtype != np.uint8:
        raise ValueError("Expected a 640 x 480 RGB capture")
    # Common crop contains the pickup, transfer and bin in both fixed views.
    r, g, b = rgb[:432, 208:448].astype(np.int16).transpose(2, 0, 1)
    orange = (r - g > 32) & (g - b > 8)
    blue = (b - r > 35) & (b - g > 10)
    if orange.sum() < 20 or blue.sum() < 500:
        return None, None
    oy, ox = np.nonzero(orange)
    by, bx = np.nonzero(blue)
    mask = bool(
        bx.min() <= ox.min()
        and ox.max() <= bx.max()
        and by.min() <= oy.min()
        and 0 <= by.max() - oy.max() <= MAX_GAP[view]
    )
    # Independent of the envelope decision. 8x8 pixel cells around both bins.
    features = orange[160:288, 48:208].reshape(16, 8, 20, 8).mean(axis=(1, 3))
    return mask, features.ravel()


def fit(samples):
    x, y = zip(*samples, strict=True)
    x = np.asarray(x)
    y = np.asarray(y, dtype=float)
    if set(y) != {0, 1}:
        raise ValueError("Need both readable training classes")
    w = np.zeros(x.shape[1])
    bias = 0.0
    for _ in range(500):
        error = 1 / (1 + np.exp(-(x @ w + bias))) - y
        w -= (x.T @ error) / len(y) + 0.001 * w
        bias -= error.mean()
    return dict(
        weights=w.tolist(),
        bias=float(bias),
        inside=int(y.sum()),
        outside=int(len(y) - y.sum()),
    )


def predict(rgb, view, model):
    mask, x = observe(rgb, view)
    learned = None if x is None else bool(x @ model["weights"] + model["bias"] >= 0)
    return mask, learned
