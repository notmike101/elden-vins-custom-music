"""Equalize static Wwise node-hierarchy gains at custom MusicTrack leaves."""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from workspace import workspace


def objects_in(bank: dict) -> list[dict]:
    return [o for section in bank['sections']
            for o in section['body'].get('HIRC',{}).get('objects',[])]


def node_parameters(obj: dict) -> dict:
    body = next(iter(obj['body'].values()))
    return body.get('music_trans_node_params',{}).get('music_node_params',
                body.get('music_node_params',body))['node_base_params']


def static_volume(params: dict) -> float:
    values = params['node_initial_params']['prop_initial_values']
    volume = [item['Volume'] for item in values if 'Volume' in item]
    if len(volume) > 1 or (volume and not math.isfinite(volume[0])):
        raise ValueError('Ambiguous/nonfinite static Volume property')
    return volume[0] if volume else 0.0


def hierarchy(obj: dict, index: dict[int,dict]) -> list[dict]:
    chain = []
    seen = set()
    while obj:
        id_ = obj['id']['Hash']
        if id_ in seen:
            raise ValueError('Cycle in Wwise parent hierarchy')
        seen.add(id_)
        params = node_parameters(obj)
        dynamic = []
        if params.get('node_initial_params',{}).get('prop_ranged_modifiers',{}).get('entries'):
            dynamic.append('ranged_modifiers')
        if any(isinstance(v,list) and v for v in params.get('state_chunk',{}).values()):
            dynamic.append('states')
        if params.get('initial_rtpc',{}).get('rtpcs'):
            dynamic.append('RTPCs')
        chain.append({'node_id':id_, 'kind':next(iter(obj['body'])),
                      'volume_db':static_volume(params), 'override_bus_id':params.get('override_bus_id',0),
                      'dynamic_properties':dynamic})
        parent = params['direct_parent_id']
        if not parent:
            break
        if parent not in index:
            raise ValueError(f'Missing parent {parent} for node {id_}')
        obj = index[parent]
    return chain


def compensate_track_volumes(bank: dict, targets: dict[int,float]) -> dict:
    """Only change static Volume at custom track leaves; don't alter shared nodes.

    Wwise Volume properties add through a musical node's parent hierarchy.
    This does not set output-bus gain, game music-slider gain, native dynamic
    state/RTPC values, virtual voice rules, filters, or effect processors.
    """
    if not targets or not all(math.isfinite(value) for value in targets.values()):
        raise ValueError('Nonfinite or empty target volumes')
    objects = objects_in(bank)
    index = {obj['id']['Hash']:obj for obj in objects if 'Hash' in obj['id']}
    patches=[]; seen=set(); results=[]
    for obj in objects:
        track = obj['body'].get('MusicTrack')
        if not track:
            continue
        source_ids = {source['media_information']['source_id'] for source in track['sources']}
        subset = source_ids & targets.keys()
        if not subset:
            continue
        if source_ids != subset or len({targets[i] for i in subset}) != 1:
            raise ValueError('Track mixes normalized and other/differently targeted sources')
        target = targets[next(iter(subset))]
        chain = hierarchy(obj, index)
        before=sum(item['volume_db'] for item in chain)
        this_before=chain[0]['volume_db']
        new_volume=target - sum(item['volume_db'] for item in chain[1:])
        changed=not math.isclose(new_volume,this_before,abs_tol=1e-6)
        report={'track_id':obj['id']['Hash'],'source_ids':sorted(subset), 'bus_id':next((i['override_bus_id'] for i in chain if i['override_bus_id']),0),
                'effective_before_db':before,'effective_after_db':target,
                'track_before_db':this_before,'track_after_db':new_volume,'changed':changed,'hierarchy_before':chain}
        results.append(report)
        if changed:
            props=track['node_base_params']['node_initial_params']['prop_initial_values']
            patches.append((props,new_volume))
        seen |= subset
    if seen != targets.keys():
        raise ValueError(f'Missing target source IDs: {sorted(targets.keys()-seen)}')
    for props,new_volume in patches:
        for item in props:
            if 'Volume' in item:
                item['Volume']=new_volume
                break
        else:
            props.append({'Volume':new_volume})
    for result in results:
        actual=sum(item['volume_db'] for item in hierarchy(index[result['track_id']], index))
        if not math.isclose(actual,result['effective_after_db'],abs_tol=1e-6):
            raise ValueError('Post-patch static gain differs from target')
    return {'sources':len(seen), 'changed_references':len(patches),'references':results,
            'limitations':'Static node gain only; bus gain, native effects, dynamic RTPCs/states and game audio sliders are not modified.'}


def main() -> None:
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('soundbank_json', type=Path)
    parser.add_argument('package_overlay_json', type=Path)
    parser.add_argument('output_json', type=Path)
    parser.add_argument('report_json', type=Path)
    parser.add_argument('--target',type=float,default=-2.5)
    args=parser.parse_args()
    if args.output_json.exists() or args.report_json.exists():
        parser.error('Choose new output and report files')
    workspace(args.output_json.resolve().parent)
    workspace(args.report_json.resolve().parent)
    bank=json.loads(args.soundbank_json.read_text(encoding='utf-8'))
    overlay=json.loads(args.package_overlay_json.read_text(encoding='utf-8'))
    report=compensate_track_volumes(bank,{r['source_id']:args.target for r in overlay})
    with args.output_json.open('x',encoding='utf-8') as out:
        json.dump(bank,out,ensure_ascii=False)
    with args.report_json.open('x',encoding='utf-8') as out:
        json.dump(report,out,indent=2)
    print(json.dumps({k:v for k,v in report.items() if k!='references'}))

if __name__=='__main__':main()
