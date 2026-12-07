"""Diagnostic oriented rectangles from SUMO front-bumper poses, not a driving model."""
import math


def body_rectangle(pose):
    x, y = pose['xy']
    angle = math.radians(pose['angle'])
    forward = math.sin(angle), math.cos(angle)
    right = math.cos(angle), -math.sin(angle)
    length, half_width = pose['length'], pose['width'] / 2
    if length <= 0 or half_width <= 0:
        raise ValueError('Body dimensions must be positive')
    return [(x + right[0] * half_width, y + right[1] * half_width),
            (x - right[0] * half_width, y - right[1] * half_width),
            (x - forward[0] * length - right[0] * half_width, y - forward[1] * length - right[1] * half_width),
            (x - forward[0] * length + right[0] * half_width, y - forward[1] * length + right[1] * half_width)]


def overlap(a, b):
    """Separating-axis test; touching edges are not a positive-area overlap."""
    minimum = float('inf')
    for polygon in (a, b):
        for i, start in enumerate(polygon):
            end = polygon[(i + 1) % len(polygon)]
            dx, dy = end[0] - start[0], end[1] - start[1]
            norm = math.hypot(dx, dy)
            if norm == 0:
                raise ValueError('Degenerate polygon edge')
            axis = -dy / norm, dx / norm
            p = [x * axis[0] + y * axis[1] for x, y in a]
            q = [x * axis[0] + y * axis[1] for x, y in b]
            depth = min(max(p), max(q)) - max(min(p), min(q))
            if depth <= 1e-9:
                return dict(overlap=False, minimum_axis_overlap_m=0.)
            minimum = min(minimum, depth)
    return dict(overlap=True, minimum_axis_overlap_m=minimum)
