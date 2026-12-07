"""Render observed vehicle poses in a reduced junction-collision probe."""
import argparse
import json
import os
from pathlib import Path
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parent
os.environ['MPLCONFIGDIR'] = str(ROOT / 'experiments/results/.matplotlib')
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon

from collision_geometry import body_rectangle, overlap

def main():
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument('case', type=Path, help='Path to a gap-specific result.json')
    parser.add_argument('--node', nargs='+', default=['287912215'])
    parser.add_argument('--title', default='Reduced junction probe')
    args = parser.parse_args()
    data = json.loads(args.case.read_text())
    if not data['events']:
        parser.error('This case has no recorded collision to render')
    event = data['events'][0]
    frame = event['history'][-1]
    poses = [frame['vehicles'][v] for v in (event['collider'], event['victim'])]
    polygons = [body_rectangle(pose) for pose in poses]
    finding = dict(time_s=frame['time_s'], **overlap(*polygons), body_rectangles=polygons,
                   source='https://sumo.dlr.de/docs/Simulation/Output/FCDOutput.html',
                   limitation='Observed pose rectangles approximate vehicle bodies; not a proof of faulty road geometry or an exact reimplementation of SUMO collision shapes')
    net = ET.parse(ROOT / 'scenarios/domlur/corridor.net.xml').getroot()
    fig, ax = plt.subplots(figsize=(8, 7))
    for edge in net.findall('edge'):
        if any(edge.get('id', '').startswith(':' + node + '_') or edge.get('from') == node or edge.get('to') == node for node in args.node):
            for lane in edge.findall('lane'):
                points = [tuple(map(float, p.split(','))) for p in lane.get('shape').split()]
                ax.plot(*zip(*points), color='#999999', linewidth=1, alpha=0.7)
    for polygon, pose, label, color in zip(polygons, poses, [p.get('type', fallback) for p, fallback in zip(poses, ('Bike', 'Bus'))], ('#dd751f', '#2477b3')):
        ax.add_patch(Polygon(polygon, facecolor=color, edgecolor=color, alpha=.45, label=label))
        ax.plot(*pose['xy'], marker='o', color=color, markersize=4)
    vertices = [p for polygon in polygons for p in polygon]
    ax.set_xlim(min(p[0] for p in vertices) - 6, max(p[0] for p in vertices) + 6)
    ax.set_ylim(min(p[1] for p in vertices) - 6, max(p[1] for p in vertices) + 6)
    ax.set_aspect('equal')
    ax.set_xlabel('Network x (metres)')
    ax.set_ylabel('Network y (metres)')
    ax.ticklabel_format(useOffset=False)
    ax.set_title(f"{args.title} at t={frame['time_s']:g}s\nObserved body rectangles overlap: {finding['overlap']}")
    ax.legend()
    ax.grid(alpha=.15)
    fig.text(.5, .015, 'Original geometry; points mark front bumpers. Grey lines show lane centrelines.', ha='center', fontsize=9)
    fig.tight_layout(rect=(0, .035, 1, 1))
    out = args.case.parent / 'body_overlap.png'
    fig.savefig(out, dpi=150)
    plt.close(fig)
    (args.case.parent / 'body_overlap.json').write_text(json.dumps(finding, indent=2))
    print(out)
    print('Rectangle overlap:', finding['overlap'])


if __name__ == '__main__':
    main()
