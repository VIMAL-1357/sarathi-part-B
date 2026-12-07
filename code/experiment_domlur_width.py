"""Isolated width-transition ablation; requires field widths before adoption."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
import yaml


def main():
    root = Path(__file__).resolve().parent
    source, dest = root / 'scenarios/domlur', root / 'scenarios/domlur_width_experiment'
    dest.mkdir(exist_ok=True)
    for file in source.iterdir():
        if file.is_file() and file.suffix in ('.xml', '.yaml', '.sumocfg'):
            shutil.copy2(file, dest / file.name)
    edges = ET.Element('edges')
    for edge_id in ('638531682','1199674749#0'):
        edge = ET.SubElement(edges, 'edge', id=edge_id)
        for index in (0,1):
            ET.SubElement(edge, 'lane', index=str(index), width='3.2')
    patch = dest / 'width.edg.xml'
    ET.ElementTree(edges).write(patch)
    binary = shutil.which('netconvert', path=str(Path(sys.executable).parent))
    result = subprocess.run([binary, '-s', str(source / 'corridor.net.xml'),
        '--edge-files', str(patch), '-o', str(dest / 'corridor.net.xml')], capture_output=True, text=True)
    (dest / 'netconvert.log').write_text(result.stdout + result.stderr)
    result.check_returncode()
    a, b = (ET.parse(p / 'corridor.net.xml').getroot() for p in (source,dest))
    external = lambda x: {e.get('id') for e in x.findall('edge') if e.get('function') != 'internal'}
    assert external(a) == external(b), 'Route edge IDs changed'
    programs = lambda x: {t.get('id'):[p.attrib for p in t.findall('phase')] for t in x.findall('tlLogic')}
    assert programs(a) == programs(b), 'Signal plans changed'
    config = yaml.safe_load((dest / 'corridor.yaml').read_text())
    config['name'] = 'domlur-width-transition-ablation'
    config['description'] = 'Experimental 3.2 m lane widths on two approach edges; not field calibrated.'
    (dest / 'corridor.yaml').write_text(yaml.safe_dump(config, sort_keys=False))
    print('BUILT',dest)


if __name__ == '__main__':
    main()
