"""One-parameter minor-gap ablation on top of the isolated width variant."""
from pathlib import Path
import shutil
import xml.etree.ElementTree as ET
import yaml


def main():
    root = Path(__file__).resolve().parent
    source = root / 'scenarios/domlur_width_experiment'
    dest = root / 'scenarios/domlur_gap_experiment'
    dest.mkdir(exist_ok=True)
    for file in source.iterdir():
        if file.is_file() and file.suffix in ('.xml','.yaml','.sumocfg'):
            shutil.copy2(file, dest / file.name)
    for name in ('vtypes.add.xml','vtypes_filtering.add.xml'):
        tree = ET.parse(dest / name)
        for vehicle in tree.getroot().findall('vType'):
            vehicle.set('jmTimegapMinor','2.0')
        tree.write(dest / name)
    data = yaml.safe_load((dest / 'corridor.yaml').read_text())
    data['name'] = 'domlur-minor-gap-ablation'
    data['description'] = 'Uncalibrated diagnostic: width ablation plus minor gap 0.5 -> 2.0 seconds.'
    data['behaviour']['profiles']['filtering']['all']['jm_timegap_minor_s'] = 2.0
    (dest / 'corridor.yaml').write_text(yaml.safe_dump(data, sort_keys=False))
    print('Built separate minor-gap ablation')


if __name__ == '__main__':
    main()
