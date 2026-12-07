"""Isolated wait-for-foes candidate atop the documented-default gap diagnostic."""
import hashlib
import json
from pathlib import Path
import shutil
import xml.etree.ElementTree as ET
import yaml

ROOT = Path(__file__).resolve().parent


def main():
    source = ROOT / 'scenarios/domlur_gap1_experiment'
    dest = ROOT / 'scenarios/domlur_wait_experiment'
    if dest.exists():
        raise FileExistsError('Preserve the existing experiment')
    dest.mkdir()
    for name in ('corridor.net.xml', 'corridor.sumocfg', 'corridor.yaml', 'vtypes.add.xml'):
        shutil.copy2(source / name, dest / name)
    types = ET.parse(dest / 'vtypes.add.xml')
    for vehicle in types.getroot().findall('vType'):
        vehicle.set('jmAdvance', '0')
    types.write(dest / 'vtypes.add.xml')
    data = yaml.safe_load((dest / 'corridor.yaml').read_text())
    data['name'] = 'domlur-wait-for-foes-diagnostic'
    data['description'] = 'Original geometry, gap 1 second, jmAdvance=0. Experimental driving-model candidate.'
    data['behaviour']['profiles'][data['behaviour']['active']]['all']['jm_advance'] = 0
    (dest / 'corridor.yaml').write_text(yaml.safe_dump(data, sort_keys=False))
    (dest / 'diagnostic_provenance.json').write_text(json.dumps(dict(
        source_scenario=str(source), network_sha256=hashlib.sha256((dest / 'corridor.net.xml').read_bytes()).hexdigest(),
        sole_change='jmAdvance: default 1 -> explicit 0 for all active vehicle types',
        scope='Reduced pair supports this experiment; full traffic and independent seeds still required'), indent=2))
    print('Built:', dest)


if __name__ == '__main__':
    main()
