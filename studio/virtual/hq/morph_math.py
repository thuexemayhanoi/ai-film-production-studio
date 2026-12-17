"""Math shared by face deformation and clothing, independent of Blender."""


def target(name, weight):
    # MPFB understands suffix pairs like decr|incr. Registry stores two FULL names.
    if "|" not in name:
        return name, weight
    group, pair = name.split("/")
    neg, pos = pair.split("|")
    return group + "/" + (neg if weight < 0 else pos), abs(weight)


def smoothstep(a, b, x):
    # Clamp the normalized coordinate, including for decreasing intervals.
    t = min(1.0, max(0.0, (x - a) / (b - a)))
    return t * t * (3 - 2 * t)
