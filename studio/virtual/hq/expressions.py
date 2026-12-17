"""Same facial channels for production, Cycles sheets and motion previews."""
FEAR = {"browInnerUp": 1, "browOuterUpLeft": .26, "browOuterUpRight": .35,
        "eyeWideLeft": .66, "eyeWideRight": .62, "jawOpen": .21,
        "mouthStretchLeft": .28, "mouthStretchRight": .25,
        "mouthFrownLeft": .25, "mouthFrownRight": .24}


def channels(keys):
    # Morph targets like chin-width-incr are identity, not ARKit channels.
    return [(k, k.value) for k in keys if k.name[:1].islower() and "-" not in k.name and not k.mute]


def apply(base, values):
    for key, rest in base:
        v = values.get(key.name, 0)
        if key.name.startswith("eyeWide"):
            v *= 1 - values.get(key.name.replace("Wide", "Blink"), 0)
        key.value = rest + (1-rest) * min(1, max(0, v))
