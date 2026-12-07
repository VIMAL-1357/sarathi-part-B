"""Validate measurement completeness; never infer calibration from simulation success."""
import datetime as dt
import math


def positive(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value) and value > 0


def validate(record, expected_edges, expected_movements, vehicle_classes):
    errors = []
    for name in ('geometry', 'control', 'traffic'):
        section = record.get(name) or {}
        if not isinstance(section.get('source_reference'), str) or not section['source_reference'].strip():
            errors.append(f'{name}: source reference required')
        try:
            dt.datetime.fromisoformat(section.get('observed_at') or '')
        except (TypeError, ValueError):
            errors.append(f'{name}: valid observation date/time required')
    approaches = (record.get('geometry') or {}).get('approaches') or []
    if not (record.get('geometry') or {}).get('turning_path_reference'):
        errors.append('geometry: turning-path sketch or measurement reference required')
    ids = [row.get('edge_id') for row in approaches]
    if set(ids) != set(expected_edges) or len(ids) != len(set(ids)):
        errors.append('geometry: each incoming edge must appear exactly once')
    for row in approaches:
        widths = row.get('lane_widths_m') or []
        if not widths or not all(positive(w) for w in widths):
            errors.append(f"geometry: positive measured lane widths required for {row.get('edge_id')}")
    control = record.get('control') or {}
    if control.get('type') not in ('priority', 'traffic_signals', 'stop', 'allway_stop'):
        errors.append('control: verified control type required')
    if control.get('type') == 'traffic_signals' and not control.get('signal_plan_reference'):
        errors.append('control: signal plan reference required')
    if control.get('type') in ('priority', 'stop', 'allway_stop') and not control.get('right_of_way_description'):
        errors.append('control: observed right-of-way assignment required')
    traffic = record.get('traffic') or {}
    if not positive(traffic.get('interval_s')):
        errors.append('traffic: positive observation interval required')
    rows = traffic.get('turning_counts') or []
    movements = [(r.get('from_edge'), r.get('to_edge')) for r in rows]
    if set(movements) != set(expected_movements) or len(movements) != len(set(movements)):
        errors.append('traffic: every network movement needs an explicit count, including zero counts')
    for row in rows:
        counts = row.get('counts_by_class') or {}
        if set(counts) != set(vehicle_classes) or any(not isinstance(n, int) or isinstance(n, bool) or n < 0 for n in counts.values()):
            errors.append('traffic: nonnegative integer counts required for each vehicle class')
    return errors
