"""Scenario-isolated demand preparation for the bounded stress campaign."""
import json
import os
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parent


def main():
    plan_path, area = Path(sys.argv[1]), sys.argv[2]
    plan = json.loads(plan_path.read_text())
    os.environ['SAARATHI_SCENARIO'] = str(ROOT / 'scenarios' / area / 'corridor.yaml')
    os.environ['PATH'] = str(Path(sys.executable).parent) + os.pathsep + os.environ.get('PATH','')
    sys.path.insert(0, str(ROOT / 'src'))
    from saarathi import demand
    seen = set()
    for job in plan['jobs']:
        if job['area'] != area or job['routes'] in seen:
            continue
        seen.add(job['routes'])
        path = Path(job['routes'])
        path.parent.mkdir(parents=True, exist_ok=True)
        demand.generate(hours=(8,9), seed=job['seed'], scale=job['load'], cutoff_s=job['cutoff'], out=path)
        pattern = job.get('pattern', 'normal')
        tree = ET.parse(path)
        root = tree.getroot()
        if pattern == 'burst':
            for element in root:
                if element.tag in ('vehicle','trip'):
                    element.set('depart', str(120 + float(element.get('depart'))/10))
        if pattern in ('opposing','convoy','mixed','blocker'):
            definitions = {'stress_east':'W0_J1 J1_J2 J2_J3 J3_J4 J4_E5',
                           'stress_west':'E5_J4 J4_J3 J3_J2 J2_J1 J1_W0', 'stress_turn':'N4_J4 J4_E5'}
            for name, edges in definitions.items():
                root.insert(0, ET.Element('route', id=name, edges=edges))
            if pattern == 'blocker':
                vehicle = ET.SubElement(root, 'vehicle', id='stress_blocker', type='bus', route='stress_east', depart='80', departLane='0')
                ET.SubElement(vehicle, 'stop', lane='J1_J2_0', endPos='6', duration='180')
            else:
                root.insert(0, ET.Element('vType', id='stress_emergency', vClass='emergency', length='5', width='2',
                                         minGap='2', accel='2', decel='4.5', maxSpeed='20'))
                vehicles = ([('E','stress_east',120), ('W','stress_west',120)] if pattern=='opposing' else
                            [(f'E{i}','stress_east',120+10*i) for i in range(3)] if pattern=='convoy' else
                            [('E','stress_east',120), ('W','stress_west',120), ('T','stress_turn',120)])
                for name, route, depart in vehicles:
                    ET.SubElement(root, 'vehicle', id='emergency_'+name, type='stress_emergency', route=route,
                                  depart=str(depart), departLane='best')
        tree.write(path, encoding='utf-8', xml_declaration=True)
    print(area, 'prepared route sets:', len(seen), flush=True)


if __name__ == '__main__':
    main()
