"""Descriptive PPO load dashboard from the instrumented stress campaign."""
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
os.environ['MPLCONFIGDIR'] = str(ROOT/'experiments/results/.matplotlib')
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt


def main():
    folder = Path(sys.argv[1])
    data = json.loads((folder/'summary.json').read_text())
    rows = [r for r in data['load_table'] if r['category']=='load' and r['controller']=='ppo']
    areas = ('old_airport_road','trinity','domlur','silk_board')
    loads = [0,.25,1,2,4,8]
    fig,axes = plt.subplots(2,2,figsize=(12,8))
    panels = [('mean_completion_fraction','Completed / scheduled (mean)',False),
              ('peak_queue_pcu','Peak queue (PCU)',True),
              ('worst_decision_p95_ms','Worst instrumented decision p95 (ms)',True),
              ('peak_worker_rss_mb','Peak worker RSS (MiB)',False)]
    for ax,(metric,label,log) in zip(axes.flat,panels):
        for area in areas:
            mapping = {r['demand_multiplier']:r for r in rows if r['area']==area}
            ys = [mapping[l][metric] if l in mapping else float('nan') for l in loads]
            ax.plot(range(len(loads)),ys,marker='o',label=area.replace('_',' ').title())
        ax.set_xticks(range(len(loads)),['0','0.25','1','2','4','8'])
        ax.set_xlabel('Demand multiplier')
        ax.set_ylabel(label)
        if log:
            ax.set_yscale('symlog',linthresh=1)
            ax.set_ylim(bottom=0)
        if metric=='mean_completion_fraction':
            ax.set_ylim(-.03,1.03)
        ax.grid(alpha=.2)
    handles,labels=axes[0,0].get_legend_handles_labels()
    fig.legend(handles,labels,loc='upper center',ncol=4,bbox_to_anchor=(.5,.955))
    fig.suptitle('Part B load tests: frozen PPO policies, two traffic seeds',fontsize=15,y=.99)
    fig.text(.5,.015,'Provisional demand; checkpoint varies by seed. Instrumented latency, not an inference SLA. Censored trips remain counted.',ha='center',fontsize=9)
    fig.tight_layout(rect=(0,.04,1,.91))
    out=folder/'load_dashboard.png'
    fig.savefig(out,dpi=150)
    plt.close(fig)
    print(out)


if __name__=='__main__':
    main()
