"""One-factor documented-default minor-gap diagnostic on original geometry."""
import hashlib
import json
from pathlib import Path
import shutil
import xml.etree.ElementTree as ET
import yaml

ROOT = Path(__file__).resolve().parent


def main():
    source = ROOT / 'scenarios/domlur'
    dest = ROOT / 'scenarios/domlur_gap1_experiment'
    if dest.exists():
        raise FileExistsError('Diagnostic exists; preserve it rather than overwrite')
    dest.mkdir()
    for name in ('corridor.net.xml', 'corridor.sumocfg', 'corridor.yaml', 'vtypes.add.xml'):
        shutil.copy2(source / name, dest / name)
    tree = ET.parse(dest / 'vtypes.add.xml')
    changes = []
    for vehicle in tree.getroot().findall('vType'):
        changes.append(dict(type=vehicle.get('id'), before=vehicle.get('jmTimegapMinor'), after='1.0'))
        vehicle.set('jmTimegapMinor', '1.0')
    tree.write(dest / 'vtypes.add.xml')
    data = yaml.safe_load((dest / 'corridor.yaml').read_text())
    active = data['behaviour']['active']
    data['behaviour']['profiles'][active].setdefault('all', {})['jm_timegap_minor_s'] = 1.0
    data['name'] = 'domlur-documented-gap-diagnostic'
    data['description'] = 'Original geometry; only active minor gap changes from 0.5 to 1 second. Diagnostic, not field calibration.'
    (dest / 'corridor.yaml').write_text(yaml.safe_dump(data, sort_keys=False))
    original_hash = hashlib.sha256((source / 'corridor.net.xml').read_bytes()).hexdigest()
    assert original_hash == hashlib.sha256((dest / 'corridor.net.xml').read_bytes()).hexdigest()
    (dest / 'diagnostic_provenance.json').write_text(json.dumps(dict(network_sha256=original_hash,
        changes=changes, source='https://sumo.dlr.de/docs/Simulation/Safety.html',
        scope='Separate one-factor behavioral diagnostic; does not revise original held-out results'), indent=2))
    print('Built:', dest)


if __name__ == '__main__':
    main()
