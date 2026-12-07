"""Paired queue recovery at one-second sampling with explicit censoring.

A fully drained run has zero future queue while no new demand is scheduled.
No such extrapolation is made for a run terminated with vehicles outstanding.
"""
import math


def queue_recovery(reference, treatment, arrival_s, horizon_s, stable_s=30,
                   relative_tolerance=.1, absolute_tolerance_pcu=1.,
                   reference_drained=False, treatment_drained=False):
    if not all(math.isfinite(value) for value in (horizon_s, stable_s, relative_tolerance, absolute_tolerance_pcu)):
        raise ValueError('Recovery parameters must be finite')
    if arrival_s is not None and not math.isfinite(arrival_s):
        raise ValueError('Arrival time must be finite or censored')
    for series in (reference, treatment):
        for row in series:
            if not math.isfinite(row['time_s']) or (row['queue_pcu'] is not None and (
                    not math.isfinite(row['queue_pcu']) or row['queue_pcu'] < 0)):
                raise ValueError('Recovery samples require finite times and nonnegative finite queues')
    if arrival_s is None or arrival_s < 0:
        return None
    if stable_s <= 0 or relative_tolerance < 0 or absolute_tolerance_pcu < 0:
        raise ValueError('Recovery parameters must be nonnegative and stability positive')
    ref = {r['time_s']: r['queue_pcu'] for r in reference}
    on = {r['time_s']: r['queue_pcu'] for r in treatment}
    ref_end, on_end = max(ref, default=-1), max(on, default=-1)
    start = None
    for t in range(int(arrival_s) + (arrival_s % 1 > 0), int(horizon_s) + 1):
        a = ref.get(t, 0. if reference_drained and t > ref_end else None)
        b = on.get(t, 0. if treatment_drained and t > on_end else None)
        if a is None or b is None or b > a * (1 + relative_tolerance) + absolute_tolerance_pcu:
            start = None
            continue
        if start is None:
            start = t
        if t - start + 1 >= stable_s:
            return max(0., start - arrival_s)
    return None
