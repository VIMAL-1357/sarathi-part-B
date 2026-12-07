"""Preserve timeout findings and retry serially with a separately recorded budget."""
import json
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

ROOT=Path(__file__).resolve().parent


def main():
    parser=argparse.ArgumentParser(__doc__)
    parser.add_argument('campaign',type=Path)
    parser.add_argument('--label',default='retests')
    parser.add_argument('--only')
    args=parser.parse_args()
    if not args.label.replace('_','').isalnum():
        parser.error('Label must be a simple directory name')
    campaign=args.campaign.resolve()
    rows=json.loads((campaign/'progress.json').read_text())
    env=dict(os.environ,OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',
             PYTHONPATH=str(ROOT/'.venv/Lib/site-packages'),PATH=str(ROOT/'.venv/Scripts')+os.pathsep+os.environ.get('PATH',''))
    records=[]
    for row in rows:
        if row['return_code']!=-1:
            continue
        if args.only and row['id']!=args.only:
            continue
        folder=campaign/args.label/row['id']
        if folder.exists():
            raise FileExistsError('Preserve existing retry evidence')
        folder.mkdir(parents=True)
        shutil.copy2(row['spec_file'],folder/'spec.json')
        start=time.perf_counter()
        try:
            result=subprocess.run([sys._base_executable,str(ROOT/'brutal_retest_worker.py'),str(folder/'spec.json')],
                                  cwd=ROOT,env=env,capture_output=True,encoding='utf-8',errors='replace',timeout=1200)
            code,log=result.returncode,result.stdout+result.stderr
        except subprocess.TimeoutExpired as error:
            decode=lambda s:s.decode('utf-8',errors='replace') if isinstance(s,bytes) else s or ''
            code,log=-1,decode(error.stdout)+decode(error.stderr)+'\nRetry exceeded 1200 seconds'
        (folder/'run.log').write_text(log,encoding='utf-8')
        data=json.loads((folder/'result.json').read_text()) if (folder/'result.json').exists() else None
        records.append(dict(id=row['id'],original_budget_s=600,retry_budget_s=1200,serial_retry=True,
                            return_code=code,wall_seconds=time.perf_counter()-start,
                            software_passed=bool(data and data['software_passed']),source=str(folder/'result.json'),
                            process_budget_passed=code==0,attempt_passed=bool(code==0 and data and data['software_passed']),
                            note='An extended serial retry does not erase the original concurrent-budget timeout'))
        filename='timeout_retests.json' if args.label=='retests' else f'timeout_{args.label}.json'
        (campaign/filename).write_text(json.dumps(records,indent=2))
        print(records[-1],flush=True)
    if any(not r['attempt_passed'] for r in records):
        raise SystemExit(1)


if __name__=='__main__':
    main()
