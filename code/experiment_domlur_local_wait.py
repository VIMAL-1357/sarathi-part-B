"""Build matched local-wait and sham type-swap scenarios on original geometry."""
import copy
import json
from pathlib import Path
import shutil
import xml.etree.ElementTree as ET
import yaml

ROOT = Path(__file__).resolve().parent


def main():
    source = ROOT / 'scenarios/domlur_gap1_experiment'
    for mode, advance in (('sham', '1'), ('local_wait', '0')):
        dest = ROOT / 'scenarios' / f'domlur_{mode}_experiment'
        if dest.exists():
            raise FileExistsError(f'Preserve existing scenario: {dest}')
        dest.mkdir()
        for name in ('corridor.net.xml', 'corridor.sumocfg', 'corridor.yaml', 'vtypes.add.xml'):
            shutil.copy2(source / name, dest / name)
        types = ET.parse(dest / 'vtypes.add.xml')
        for vehicle in list(types.getroot().findall('vType')):
            clone = copy.deepcopy(vehicle)
            clone.set('id', vehicle.get('id') + '@local_wait')
            clone.set('jmAdvance', advance)
            types.getroot().append(clone)
        types.write(dest / 'vtypes.add.xml')
        data = yaml.safe_load((dest / 'corridor.yaml').read_text())
        data['name'] = f'domlur-local-driver-{mode}-diagnostic'
        data['description'] = 'Experimental driver-type swapping at one junction; not calibrated behavior or a deployable signal controller.'
        (dest / 'corridor.yaml').write_text(yaml.safe_dump(data, sort_keys=False))
        (dest / 'diagnostic_provenance.json').write_text(json.dumps(dict(
            source=str(source), mode=mode, clone_advance=advance,
            target_junction='287912215', speed_factor_preserved=True,
            limitation='Sham controls type-swap effects; driver manipulation is diagnostic only'), indent=2))
        print('Built:', dest)


if __name__ == '__main__':
    main()
