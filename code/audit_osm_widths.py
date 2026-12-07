"""Compare preserved OSM tags with SUMO widths; never infer a road correction.

Fetch is explicit and cached. Current API data cannot establish historical tags.
"""
import argparse
import hashlib
import json
from pathlib import Path
import urllib.request
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parent


def audit(net_path, source_dir, way_ids):
    net = ET.parse(net_path).getroot()
    rows = []
    for way_id in way_ids:
        source = source_dir / f'way_{way_id}.osm'
        row = dict(way_id=way_id, source_available=source.exists(), edges=[])
        if source.exists():
            way = ET.parse(source).find(f"way[@id='{way_id}']")
            if way is None:
                raise ValueError(f'{source}: requested way missing')
            row.update(tags={t.attrib['k']: t.attrib['v'] for t in way.findall('tag')},
                       osm_timestamp=way.get('timestamp'), osm_version=way.get('version'),
                       source_sha256=hashlib.sha256(source.read_bytes()).hexdigest())
        for edge in net.findall('edge'):
            edge_id = edge.get('id', '')
            if edge_id.lstrip('-').split('#')[0] != way_id:
                continue
            widths = [float(l.get('width', '3.2')) for l in edge.findall('lane')]
            row['edges'].append(dict(id=edge_id, lane_count=len(widths),
                                    lane_widths_m=widths, total_lane_width_m=sum(widths)))
        row['conclusion'] = ('Review tag units, direction and import semantics before any correction; '
                             'current tags do not prove the historical import or physical dimensions.'
                             if source.exists() else 'Missing source tags; no width correction justified.')
        rows.append(row)
    return dict(network=str(net_path), network_sha256=hashlib.sha256(net_path.read_bytes()).hexdigest(),
                source_scope='Current OSM API snapshot, not original area.osm or field measurement', ways=rows)


def main():
    ap = argparse.ArgumentParser(__doc__)
    ap.add_argument('--scenario', default='domlur')
    ap.add_argument('--ways', nargs='+', default=['638531682', '1199674749', '1202767853'])
    ap.add_argument('--fetch', action='store_true')
    args = ap.parse_args()
    if any(not w.isdigit() for w in args.ways):
        ap.error('way IDs must be numeric')
    scenario = ROOT / 'scenarios' / args.scenario
    sources = ROOT / 'experiments/results/osm_source_audit' / args.scenario
    sources.mkdir(parents=True, exist_ok=True)
    if args.fetch:
        for way_id in args.ways:
            path = sources / f'way_{way_id}.osm'
            if not path.exists():
                request = urllib.request.Request(f'https://api.openstreetmap.org/api/0.6/way/{way_id}',
                                                 headers={'User-Agent': 'Saarathi-source-audit/1.0'})
                with urllib.request.urlopen(request, timeout=45) as response:
                    data = response.read()
                ET.fromstring(data)
                path.write_bytes(data)
    result = audit(scenario / 'corridor.net.xml', sources, args.ways)
    (sources / 'audit.json').write_text(json.dumps(result, indent=2))
    for row in result['ways']:
        print(json.dumps(row, ensure_ascii=True))


if __name__ == '__main__':
    main()
