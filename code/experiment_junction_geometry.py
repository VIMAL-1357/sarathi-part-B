"""Separate small-radius network experiment; preserves the source scenario."""
from pathlib import Path
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
import yaml


def main():
    root = Path(__file__).resolve().parent
    source = root / 'scenarios/old_airport_road'
    dest = root / 'scenarios/old_airport_geometry_experiment'
    dest.mkdir(exist_ok=True)
    for file in source.iterdir():
        if file.is_file() and file.suffix in ('.xml', '.yaml', '.sumocfg'):
            shutil.copy2(file, dest / file.name)
    patch = ET.Element('nodes')
    for node in ('13392488511', 'cluster_13392488509_347261831'):
        ET.SubElement(patch, 'node', id=node, radius='1.5', customShape='false')
    ET.ElementTree(patch).write(dest / 'radius.nod.xml')
    binary = shutil.which('netconvert', path=str(Path(sys.executable).parent))
    subprocess.run([binary, '-s', str(source / 'corridor.net.xml'),
                    '--node-files', str(dest / 'radius.nod.xml'),
                    '-o', str(dest / 'corridor.net.xml')], check=True,
                    stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    data = yaml.safe_load((dest / 'corridor.yaml').read_text())
    data['name'] = 'old-airport-radius-experiment'
    data['description'] = 'Experimental local radius change; unvalidated and not the default scenario.'
    (dest / 'corridor.yaml').write_text(yaml.safe_dump(data, sort_keys=False))
    for folder in (source, dest):
        net = ET.parse(folder / 'corridor.net.xml').getroot()
        print(folder.name, [(lane.get('id'), lane.get('length'))
                           for edge in net.findall('edge') if edge.get('id') in ('1474400869', '464465168')
                           for lane in edge.findall('lane')])


if __name__ == '__main__':
    main()
