"""Preserve all outcomes of the optional rotation and yielding corrections."""
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parent
BASE=ROOT/'experiments/results/path_geometry'
def read(p):return json.loads(Path(p).read_text())
def summarize(name):
    folder=BASE/name;rows=[]
    for job in read(folder/'plan.json')['jobs']:
        result=read(Path(job['spec_file']).parent/'result.json')
        ref=read(Path(job['reference_spec']).parent/'result.json')
        a,b=result['cycles'][0],ref['cycles'][0]
        rows.append(dict(id=job['id'],seed=job['seed'],load=job['load'],treatment=job.get('yield_treatment',job.get('rotation_treatment')),software_passed=result['software_passed'],metrics={k:dict(candidate=a[k],reference=b[k]) for k in ['collisions','completed','fully_drained','teleports','completed_delay_s','peak_queue_pcu']}))
    return dict(directory=str(folder),integrity=read(folder/'execution.json'),rows=rows)
def main():
    data=dict(default_changed=False,rotation=summarize('e964f6d6e2fa'),yielding=summarize('db8c15ef5cb1'),conclusion='No corridor-wide correction qualified for default activation. Optional demand-aware rotation is shell-owned and remains disabled. Yielding changes remain experimental: reducing collisions also reduced heavy-load throughput. Filtering and collision detection remain enabled.')
    (ROOT/'experiments/results/collision_fix_round.json').write_text(json.dumps(data,indent=2))
    lines=['# Collision correction round','',data['conclusion'],'','## Implemented correction','','At maximum green, optional `safety.demand_aware_rotation` skips empty protected movements while retaining cyclic service among demanded movements. If only the current movement has demand, it still goes through full yellow/all-red and rear-clearance checks before restarting. Moving vehicles count by their actual next route edge; downstream pressure cannot erase demand. This is implemented in the shared SafetyShell for both Gym and standalone controllers. Default is false, and two-green programs retain legacy rotation.','','## Controlled experiments','','All 20 rotation cases and 9 yielding cases completed with software checks passing and unchanged frozen source/scenario inputs. Physical failures remain visible. Rotation references use the corresponding Wind-only or three-protected-turn plan; yielding references use the three-protected-turn plan, not the production Wind-only plan.','']
    for title,key in [('Rotation','rotation'),('Yielding','yielding')]:
        lines += ['### '+title,'','| Treatment | Seed | Load | Collisions reference → candidate | Completed reference → candidate | Drained candidate |','|---|---:|---:|---:|---:|---|']
        for r in data[key]['rows']:
            m=r['metrics'];c=m['collisions'];f=m['completed'];lines.append(f"| {r['treatment']} | {r['seed']} | {r['load']} | {c['reference']} → {c['candidate']} | {f['reference']} → {f['candidate']} | {m['fully_drained']['candidate']} |")
        lines += ['']
    lines += ['## Decision','','Do not promote either candidate. The heavy-load cautious-filtering case completed 326 trips against 426 in its reference; an apparent collision reduction at lower throughput is insufficient evidence of improvement. Finite-horizon delay means are censored when demand remains undrained. All original failures are retained.','','SUMO documents the experimental `jmAdvance`, `jmExtraGap`, and impatience controls in its [vehicle-type reference](https://sumo.dlr.de/docs/Definition_of_Vehicles,_Vehicle_Types,_and_Routes.html). These changes are provisional driver assumptions, not field calibration. No collision reporting or sublane filtering was disabled.','','Next engineering gate: reproduce a remaining collision with a matching control, establish whether the cause is lane geometry, conflict definitions or driver behavior, and validate the correction on fresh traffic and heavy loads before default activation.']
    (ROOT/'COLLISION_FIX_ROUND_REPORT.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
if __name__=='__main__':main()
