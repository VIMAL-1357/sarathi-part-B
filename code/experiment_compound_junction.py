"""Build a separate merged junction and repair a stored diagnostic route set."""
from pathlib import Path
import json
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
import yaml
import argparse


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--seed', type=int, default=104)
    ap.add_argument('--mixed', action='store_true')
    args = ap.parse_args()
    root = Path(__file__).resolve().parent
    source = root / 'scenarios/old_airport_road'
    dest = root / 'scenarios/old_airport_compound_experiment'
    dest.mkdir(exist_ok=True)
    for file in source.iterdir():
        if file.is_file() and file.suffix in ('.xml', '.yaml', '.sumocfg'):
            shutil.copy2(file, dest / file.name)
    nodes = ET.Element('nodes')
    source_xml = ET.parse(source / 'corridor.net.xml').getroot()
    joined_nodes = [source_xml.find(f"junction[@id='{node}']")
                    for node in ('13392488511', 'cluster_13392488509_347261831')]
    center_x = sum(float(n.get('x')) for n in joined_nodes) / 2
    center_y = sum(float(n.get('y')) for n in joined_nodes) / 2
    ET.SubElement(nodes, 'join', id='experimental_compound_7th_cross',
                  nodes='13392488511 cluster_13392488509_347261831',
                  x=str(center_x), y=str(center_y))
    ET.ElementTree(nodes).write(dest / 'join.nod.xml')
    def execute(name, arguments):
        binary = shutil.which(name, path=str(Path(sys.executable).parent))
        result = subprocess.run([binary, *arguments], capture_output=True, text=True)
        (dest / (name + '.log')).write_text(result.stdout + result.stderr)
        result.check_returncode()
    execute('netconvert', ['-s', str(source / 'corridor.net.xml'),
        '--node-files', str(dest / 'join.nod.xml'), '-o', str(dest / 'corridor.net.xml')])
    old = ET.parse(source / 'corridor.net.xml').getroot()
    new = ET.parse(dest / 'corridor.net.xml').getroot()
    merged = new.find("junction[@id='experimental_compound_7th_cross']")
    if merged is None or abs(float(merged.get('x')) - center_x) > 50 or abs(float(merged.get('y')) - center_y) > 50:
        raise ValueError('Merged junction has invalid or displaced coordinates; variant rejected')
    ext = lambda r: {e.get('id') for e in r.findall('edge') if e.get('function') != 'internal'}
    removed = ext(old) - ext(new)
    routes = root / f'experiments/results/old_airport_road/paired_evaluation/s{args.seed}_d1.0/shared.rou.xml'
    tree = ET.parse(routes)
    for route in tree.getroot().iter('route'):
        route.set('edges', ' '.join(e for e in route.get('edges').split() if e not in removed))
    tree.write(dest / 'remapped.rou.xml')
    execute('duarouter', ['-n', str(dest / 'corridor.net.xml'),
        '-a', str(source / ('vtypes.add.xml' if args.mixed else 'vtypes_lane_disciplined.add.xml')),
        '-r', str(dest / 'remapped.rou.xml'), '--repair',
        '-o', str(dest / 'repaired.rou.xml')])
    before = tree.getroot().findall('vehicle')
    repaired = ET.parse(dest / 'repaired.rou.xml')
    for element in list(repaired.getroot()):
        if element.tag in ('vType', 'vTypeDistribution'):
            repaired.getroot().remove(element)  # loaded by the scenario's additional file
    repaired.write(dest / 'repaired.rou.xml')
    after = repaired.getroot().findall('vehicle')
    if {v.get('id') for v in before} != {v.get('id') for v in after}:
        raise ValueError('Route repair changed vehicle identities')
    metadata = lambda vehicles: {v.get('id'): (v.get('depart'), v.get('type')) for v in vehicles}
    if metadata(before) != metadata(after):
        raise ValueError('Route repair changed departure times or vehicle types')
    data = yaml.safe_load((dest / 'corridor.yaml').read_text())
    data['name'] = 'old-airport-compound-experiment'
    (dest / 'corridor.yaml').write_text(yaml.safe_dump(data, sort_keys=False))
    summary = dict(removed_edges=sorted(removed), vehicles_preserved=len(after),
                   description='Experimental joined unsignalized nodes; not adopted')
    (dest / 'build_report.json').write_text(json.dumps(summary, indent=2))
    print(json.dumps(summary))


if __name__ == '__main__':
    main()
