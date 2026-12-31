"""All times are integer ticks at 500 Hz, inclusive of the deadline."""

FULL = range(4001)
CAPTURES = FULL[::20]


def first_delivery(ticks, values, *, grid=CAPTURES):
    if list(ticks) != list(grid) or len(values) != len(grid):
        raise ValueError("Missing, duplicated or off-grid sample")
    start = None
    for tick, value in zip(grid, values, strict=True):
        if value is None or not value:
            start = None
        elif start is None:
            start = tick
        elif tick - start >= 500:
            return tick
    return None


def compare(estimated, reference):
    pairs = list(zip(estimated, reference, strict=True))
    fp = sum(a is not None and b is None for a, b in pairs)
    fn = sum(a is None and b is not None for a, b in pairs)
    return dict(
        misses=reference.count(None),
        deliveries=len(pairs) - reference.count(None),
        fp=fp,
        fn=fn,
        agree=len(pairs) - fp - fn,
        delta_ms=[(a - b) * 2 for a, b in pairs if a is not None and b is not None],
    )


def pair_labels(times):
    names = {
        (False, False): "neither",
        (False, True): "fixed",
        (True, False): "lost",
        (True, True): "both",
    }
    return [
        names[a is not None, b is not None]
        for a, b in zip(times[::2], times[1::2], strict=True)
    ]


def frame_counts(predictions, flags):
    pairs = list(zip(predictions, flags, strict=True))
    return dict(
        inside=sum(flags),
        outside=len(flags) - sum(flags),
        fp=sum(a is True and not b for a, b in pairs),
        fn=sum(a is False and b for a, b in pairs),
        unknown_inside=sum(a is None and b for a, b in pairs),
        unknown_outside=sum(a is None and not b for a, b in pairs),
        agree=sum(a == b for a, b in pairs),
    )
