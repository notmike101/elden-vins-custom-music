"""Insert noncombat outdoor music rotation using locally encoded, verified media.

Input/output is the local Wwise JSON representation. No source audio is acquired.
"""
from __future__ import annotations
import argparse
import copy
import hashlib
import json
import math
from pathlib import Path
import random
import re
import shutil
import subprocess

MASTER = 1001573296
GATE_TEMPLATE = 27753309
PLAYLIST_TEMPLATE = 525584902
SEGMENT_TEMPLATE = 728137174
TRACK_TEMPLATE = 725679064
OUTDOOR_BUS = 1092937338
SOURCE_START = 950003000
ID_START = 1310000000
# Explicit exterior region/state names. Do not broaden to interiors or event/music overrides.
OUTDOOR_NAMES = (
    'Bgm_000_Green','Bgm_010_Lake','Bgm_020_Mountain','Bgm_021_Volcano',
    'Bgm_030_Plain','Bgm_040_Snow','Bgm_050_Cemetery','Bgm_051_CemeteryLatter',
    'Bgm_052_Hill','Bgm_053_DarkTree','Bgm_054_AbyssForest',
    'Bgm_501_FortressPlain','Bgm_502_FortressPlainFes','Bgm_550_RoadFortress',
    'Bgm_560_MtDragon','Bgm_561_Frontier','Bgm_562_FingerRuin','Bgm_563_MediumVil',
)
def hash_name(name: str) -> int:
    v=2166136261
    for c in name.lower().encode(): v=((v*16777619)^c)&0xffffffff
    return v

def iter_leaves(node: dict, path: tuple = ()):
    if node['children']:
        for child in node['children']:
            yield from iter_leaves(child,path+(child['key'],))
    else: yield path,node

def tree_node(key: int = 0, target: int = 0, children: list | None = None) -> dict:
    return {'key':key,'node_id':target,'first_child_index':0,'child_count':0,
            'weight':50,'probability':100,'children':children or []}

def update_tree(switch: dict) -> None:
    flat=[switch['tree']]
    def add(n):
        n['children'].sort(key=lambda x:x['key'])
        n['child_count']=len(n['children'])
        n['first_child_index']=len(flat) if n['children'] else 0
        flat.extend(n['children'])
        for c in n['children']:add(c)
    add(switch['tree'])
    switch['tree_size']=len(flat)*12

def object_kind(obj: dict) -> tuple[str,dict]:
    return next(iter(obj['body'].items()))

def params(body: dict) -> dict:
    return body.get('music_node_params',body.get('music_trans_node_params',{}).get('music_node_params',body))

def set_children(body: dict, children: list[int]) -> None:
    params(body)['children']={'count':len(children),'items':children}

def parent(body: dict, node_id: int) -> None:
    params(body)['node_base_params']['direct_parent_id']=node_id

def static_volume(body: dict) -> float:
    return sum(p.get('Volume',0.) for p in params(body)['node_base_params']['node_initial_params']['prop_initial_values'])

def set_static_volume(body: dict, volume: float) -> None:
    v=params(body)['node_base_params']['node_initial_params']['prop_initial_values']
    v[:]=[x for x in v if 'Volume' not in x]
    v.append({'Volume':volume})

def digest(path: Path) -> str:
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def validate_media(media: list[dict]) -> None:
    if not isinstance(media,list) or len(media)<2:
        raise ValueError('Exploration rotation requires at least two distinct local tracks.')
    ids,set_hashes=set(),set()
    for m in media:
        if not all(k in m for k in ('id','wem','wem_bytes','wem_sha256','sample_count','sample_rate','channels')):
            raise ValueError('Media record is missing required encoding metadata.')
        sha=m['wem_sha256']
        if not isinstance(m['id'],str) or not m['id'] or not re.fullmatch('[0-9a-f]{64}',sha or ''):
            raise ValueError('Invalid media id/hash.')
        if m['id'] in ids or sha in set_hashes:
            raise ValueError('Duplicate media id or audio content.')
        ids.add(m['id']);set_hashes.add(sha)
        if Path(m['wem']).name!=m['wem'] or not m['wem'].endswith('.wem'):
            raise ValueError('Expected a local WEM filename.')
        if not isinstance(m['sample_count'],int) or m['sample_count']<=0 or m['sample_rate']!=48000 or m['channels']!=2 or not isinstance(m['wem_bytes'],int) or m['wem_bytes']<=0:
            raise ValueError('Invalid WEM sample or byte metadata.')

def patch_bank(bank: dict, media: list[dict], reserved_sources: set[int] | None = None) -> tuple[dict,dict]:
    validate_media(media)
    bank=copy.deepcopy(bank)
    section=bank['sections'][1]['body']['HIRC']
    objects=section['objects']
    ix={x['id']['Hash']:x for x in objects if 'Hash'in x['id']}
    base_ids={x['id']['Hash'] if 'Hash'in x['id'] else hash_name(x['id']['String']) for x in objects}
    if len(base_ids)!=len(objects):
        raise ValueError('Duplicate HIRC object IDs.')
    for obj in objects:
        kind,a=object_kind(obj)
        if kind=='MusicRandomSequenceContainer':
            base_ids.update(x['playlist_item_id']for x in a['playlist_items'])
    def source_ids(value):
        if isinstance(value,dict):
            info=value.get('media_information')
            if isinstance(info,dict) and 'source_id'in info:yield info['source_id']
            for child in value.values():yield from source_ids(child)
        elif isinstance(value,list):
            for child in value:yield from source_ids(child)
    sources=set(source_ids(objects))
    sources.update(reserved_sources or set())
    # Check entire reserved range against all referenced and known archive source IDs.
    files=[]
    for i,m in enumerate(media):
        sid=SOURCE_START+i
        if sid in sources or sid in base_ids:
            raise ValueError(f'Exploration media ID collision: {sid}')
        files.append({**m,'source_id':sid})
        sources.add(sid)
    next_id=ID_START
    def uid():
        nonlocal next_id
        while next_id in base_ids or next_id in sources:next_id+=1
        n=next_id;next_id+=1;base_ids.add(n);return n
    new_objects=[]
    def clone(original:int,newid:int)->tuple[dict,dict]:
        obj=copy.deepcopy(ix[original]);obj['id']={'Hash':newid};ix[newid]=obj
        return obj,object_kind(obj)[1]
    master=ix[MASTER]['body']['MusicSwitchContainer']
    expected=['LoopCheck','BgmEnemyType','BgmPlaceType','BossBattleState','TimeZone']
    if [x['group_id'] for x in master['arguments'][:5]]!=[hash_name(s)for s in expected] or len(master['arguments'])!=7:
        raise ValueError('Unexpected master state groups; unsupported bank.')
    outdoor={hash_name(name):name for name in OUTDOOR_NAMES}
    selected={}
    excluded=[]
    for path,n in iter_leaves(master['tree']):
        if len(path)!=7 or path[0] or path[1] or path[3] or path[2] not in outdoor:
            continue
        old=n['node_id']
        if not old:
            excluded.append({'path':list(path),'reason':'native null/silence'})
            continue
        kind,a=object_kind(ix[old])
        if kind=='MusicSwitchContainer':
            ga=[x['group_id']for x in a['arguments']]
            if ga not in ([hash_name('FieldBattleState')],[hash_name('TimeZone'),hash_name('FieldBattleState')]):
                excluded.append({'path':list(path),'reason':'specialized state-switch shape'})
                continue
        elif kind=='MusicRandomSequenceContainer':
            children=params(a)['children']['items']
            # Intentional silence or short native event/transition segments must survive.
            if not any(object_kind(ix[c])[1]['duration']>10000 and params(object_kind(ix[c])[1])['children']['count'] for c in children):
                excluded.append({'path':list(path),'reason':'native silence/short transition'})
                continue
        else:
            excluded.append({'path':list(path),'reason':'standalone native scripted segment'})
            continue
        selected.setdefault(old,[]).append((path,n))
    if not selected: raise ValueError('No supported outdoor routes.')
    route_report=[];gate_report=[]
    # Preserve old native graph. Deep clone the *combat* subtree for any new gate so no
    # borrowed node gets multiple direct parents or alters an indoor/boss shared route.
    def clone_combat(oldroot:int,gate:int)->tuple[int,dict[int,int]]:
        nodes=[]
        def visit(old,parent_old):
            if old in nodes:raise ValueError('Native combat subtree contains shared descendants.')
            kind,a=object_kind(ix[old]);p=params(a)
            if p['node_base_params']['direct_parent_id']!=parent_old:
                raise ValueError(f'Unexpected native parent for {old}')
            nodes.append(old)
            for c in p.get('children',{}).get('items',[]):visit(c,old)
        visit(oldroot,MASTER)
        mapping={old:uid()for old in nodes}
        item_map={}
        for old in nodes:
            kind,a=object_kind(ix[old])
            if kind=='MusicRandomSequenceContainer':
                for item in a['playlist_items']:
                    pid=item['playlist_item_id']
                    if pid not in item_map:item_map[pid]=uid()
        refs={**mapping,**item_map}
        def remap(x):return refs.get(x,x)
        for old in reversed(nodes):
            obj,a=clone(old,mapping[old]);kind=object_kind(obj)[0];p=params(a)
            parent(a,gate if old==oldroot else mapping[p['node_base_params']['direct_parent_id']])
            if 'children'in p:set_children(a,[mapping[x]for x in p['children']['items']])
            if kind=='MusicSwitchContainer':
                for _,n in iter_leaves(a['tree']):n['node_id']=remap(n['node_id'])
            if kind=='MusicRandomSequenceContainer':
                for item in a['playlist_items']:
                    item['segment_id']=remap(item['segment_id']);item['playlist_item_id']=item_map[item['playlist_item_id']]
            for t in a.get('music_trans_node_params',{}).get('transition_rules',[]):
                t['source_ids']=[remap(x)for x in t['source_ids']]
                t['destination_ids']=[remap(x)for x in t['destination_ids']]
                d=t['destination_transition_rule']
                d['jump_to_id']=remap(d['jump_to_id'])
                t['transition_object']['segment_id']=remap(t['transition_object']['segment_id'])
            for stinger in p.get('stingers',[]):
                if 'segment_id'in stinger:stinger['segment_id']=remap(stinger['segment_id'])
            new_objects.append(obj)
        return mapping[oldroot],mapping
    def transition(template:dict,source_ids:list[int],destination_ids:list[int],sync:str,fade:int)->dict:
        t=copy.deepcopy(template)
        t.update(source_ids=source_ids,source_transition_rule_count=len(source_ids),
                 destination_ids=destination_ids,destination_transition_rule_count=len(destination_ids))
        t['source_transition_rule'].update(sync_type=sync,transition_time=fade,fade_offet=fade,fade_curve='Sine',play_post_exit=0,clue_filter_hash=0)
        t['destination_transition_rule'].update(transition_time=fade,fade_offet=0,fade_curve='Sine',play_pre_entry=0,clue_filter_hash=0,jump_to_id=0,jump_to_type=0,entry_type=0)
        t['alloc_trans_object_flag']=0
        return t
    clone_ids={}
    exploration_ids=[]
    for oldroot,paths in sorted(selected.items()):
        gid,pid=uid(),uid()
        native,mapping=clone_combat(oldroot,gid)
        for k,v in mapping.items():clone_ids.setdefault(k,[]).append(v)
        gate_obj,gate=clone(GATE_TEMPLATE,gid)
        parent(gate,MASTER);set_children(gate,[native,pid])
        gp=params(gate)['node_base_params']
        gp['node_initial_params']['prop_initial_values']=[]
        gp['override_bus_id']=0
        gate.update(continue_playback=1,tree_depth=1,arguments=[{'group_id':hash_name('FieldBattleState')}],group_types=['State'])
        gate['tree']=tree_node(children=[tree_node(0,pid),tree_node(hash_name('FieldNormal'),pid),tree_node(hash_name('FieldBattle'),native)])
        update_tree(gate)
        gr=transition(gate['music_trans_node_params']['transition_rules'][0],[-1],[-1],'Immediate',500)
        gate['music_trans_node_params'].update(transition_rule_count=1,transition_rules=[gr])
        po,playlist=clone(PLAYLIST_TEMPLATE,pid)
        parent(playlist,gid)
        params(playlist)['node_base_params']['override_bus_id']=OUTDOOR_BUS
        # Source loudness is normalized separately. Compensate master (+5 dB in native
        # reference) to keep decoded exploration audio modestly below combat.
        set_static_volume(playlist,-4.5-static_volume(master))
        pr=transition(playlist['music_trans_node_params']['transition_rules'][0],[-1],[-1],'ExitMarker',250)
        playlist['music_trans_node_params'].update(transition_rule_count=1,transition_rules=[pr])
        root_item,leaf=copy.deepcopy(playlist['playlist_items'][0]),copy.deepcopy(playlist['playlist_items'][-1])
        root_item.update(playlist_item_id=uid(),child_count=len(files),ers_type=0,loop_base=0,loop_min=0,loop_max=0,shuffle=0)
        order=list(files);random.Random(oldroot).shuffle(order)
        entries=[];segments=[]
        for rec in order:
            sid,tid=uid(),uid()
            dur=rec['sample_count']*1000/rec['sample_rate']
            so,seg=clone(SEGMENT_TEMPLATE,sid);parent(seg,pid);set_children(seg,[tid])
            seg.update(duration=dur,marker_count=2,markers=[
                {'id':43573010,'position':0.,'string_length':0,'string':''},
                {'id':1539036744,'position':dur,'string_length':0,'string':''},
            ])
            to,t=clone(TRACK_TEMPLATE,tid);parent(t,sid)
            if len(t['sources'])!=1 or len(t['playlist'])!=1:raise ValueError('Unsupported track template.')
            t['sources'][0].update(source_type='Streaming',media_information={'source_id':rec['source_id'],'in_memory_media_size':rec['wem_bytes'],'source_flags':0})
            t['playlist'][0].update(source_id=rec['source_id'],play_at=0.,begin_trim_offset=0.,end_trim_offset=0.,source_duration=dur)
            t.update(clip_items=[],clip_item_count=0)
            # One repetition of each song, continuous root loop indefinitely.
            entry=copy.deepcopy(leaf);entry.update(playlist_item_id=uid(),segment_id=sid,child_count=0,loop_base=1,loop_min=0,loop_max=0)
            entries.append(entry);segments.append(sid);new_objects.extend([to,so])
        playlist.update(playlist_items=[root_item,*entries],playlist_item_count=1+len(entries));set_children(playlist,segments)
        new_objects.extend([po,gate_obj])
        exploration_ids.extend([pid,*segments])
        for path,n in paths:
            route_report.append({'path':list(path),'place':outdoor[path[2]],'original':oldroot,'gate':gid})
            n['node_id']=gid
        gate_report.append({'original':oldroot,'gate':gid,'combat_clone':native,'playlist':pid,
                            'ordered_sources':[x['source_id']for x in order],'combat_nodes':mapping})
        mch=params(master)['children'];mch['items'].append(gid);mch['count']=len(mch['items'])
    # Native combat clones inherit original specific master transition classifications.
    # Exploration transitions use explicit immediate rules, never wait until the end of
    # a long exploration track before switching to a boss or field combat.
    rules=master['music_trans_node_params']['transition_rules']
    for t in rules:
        for key,count in [('source_ids','source_transition_rule_count'),('destination_ids','destination_transition_rule_count')]:
            vals=t[key]
            vals.extend(v for k in list(vals)for v in clone_ids.get(k,[]))
            t[count]=len(vals)
    for src,dst in ((exploration_ids,[-1]),([-1],exploration_ids)):
        rules.append(transition(rules[0],src,dst,'Immediate',500))
    master['music_trans_node_params']['transition_rule_count']=len(rules)
    master_pos=next(i for i,o in enumerate(objects)if o['id'].get('Hash')==MASTER)
    objects[master_pos:master_pos]=new_objects
    section['object_count']=len(objects)
    return bank,{'media':files,'gates':gate_report,'routes':route_report,'excluded_native_routes':excluded,
                 'new_objects':len(new_objects),'new_ids':[x['id']['Hash']for x in new_objects],'outdoor_states':sorted({x['place']for x in route_report}),
                 'notes':'Static bank verification; sustained native playback and transitions need in-game validation.'}

def write_json(path:Path,data:object)->None:
    path.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')

def main()->None:
    from workspace import workspace
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--input-bank',required=True,type=Path,help='Local decoded bank folder containing soundbank.json and embedded WEM files.')
    p.add_argument('--manifest',required=True,type=Path,help='Normalized exploration WEM manifest JSON.')
    p.add_argument('--media-dir',required=True,type=Path)
    p.add_argument('--output',required=True,type=Path,help='New isolated output directory; must not exist.')
    p.add_argument('--packer',required=True,type=Path)
    p.add_argument('--archive-keys',type=Path,nargs='*',default=[],help='Optional user-local archive path lists for source collision checks.')
    args=p.parse_args()
    if args.output.exists():raise FileExistsError(args.output)
    args.output=workspace(args.output)
    for source in (args.input_bank, args.media_dir):
        source=source.resolve(strict=True)
        if args.output.is_relative_to(source) or source.is_relative_to(args.output):
            raise ValueError("Output must be separate from input directories")
    manifest=json.loads(args.manifest.read_text(encoding='utf-8-sig'))
    media=manifest['media']
    if manifest.get('errors'):raise ValueError('Manifest has failed media conversions.')
    validate_media(media)
    root=args.media_dir.resolve(strict=True)
    for m in media:
        f=(root/m['wem']).resolve(strict=True)
        if not f.is_relative_to(root) or f.stat().st_size!=m['wem_bytes'] or digest(f)!=m['wem_sha256']:
            raise ValueError('WEM not found or checksum/byte count mismatch.')
    reserved=set()
    for keys in args.archive_keys:
        reserved.update(int(n)for n in re.findall(r'[/\\](\d+)\.wem',keys.read_text(encoding='utf-8-sig'),re.I))
    bank=json.loads((args.input_bank/'soundbank.json').read_text(encoding='utf-8-sig'))
    patched,report=patch_bank(bank,media,reserved)
    args.output.mkdir(parents=True,exist_ok=True)
    work=args.output/'bank-work'
    shutil.copytree(args.input_bank,work)
    write_json(work/'soundbank.json',patched)
    subprocess.run([str(args.packer),str(work)],check=True,capture_output=True)
    package=args.output/'package/sd';package.mkdir(parents=True)
    bnk=package/'cs_smain.bnk';shutil.copyfile(args.output/'bank-work.created.bnk',bnk)
    subprocess.run([str(args.packer),str(bnk)],check=True,capture_output=True)
    read=json.loads((package/'cs_smain/soundbank.json').read_text(encoding='utf-8-sig'))
    verify_readback(patched,read,report)
    def embedded_hashes(directory):
        return {x.name:digest(x)for x in directory.glob('*.wem')}
    if embedded_hashes(args.input_bank)!=embedded_hashes(package/'cs_smain'):
        raise ValueError('Native embedded WEM files changed during pack/readback.')
    shutil.move(str(package/'cs_smain'),str(args.output/'bank-readback'))
    for m in report['media']:
        sid=str(m['source_id']);f=package/'wem'/sid[:2]/(sid+'.wem');f.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(root/m['wem'],f)
        if digest(f)!=m['wem_sha256']:raise ValueError('Packaged WEM changed.')
    write_json(args.output/'exploration-report.json',report)
    print(f"Verified {len(media)} distinct tracks, {len(report['routes'])} outdoor routes, {len(report['gates'])} combat-safe gates.")

def verify_readback(expected:dict,actual:dict,report:dict)->None:
    def index(b):return {x['id']['Hash']:x for x in b['sections'][1]['body']['HIRC']['objects'] if 'Hash'in x['id']}
    a,b=index(expected),index(actual)
    if a.keys()!=b.keys():raise ValueError('HIRC object IDs differ after native pack/readback.')
    old_order=[o['id']for o in expected['sections'][1]['body']['HIRC']['objects']]
    new_order=[o['id']for o in actual['sections'][1]['body']['HIRC']['objects']]
    if old_order!=new_order:raise ValueError('Native packer changed object ordering.')
    planned_new=set(report['new_ids'])
    # Native JSON float representation may round tiny differences; all fields except
    # equivalent numeric representations must be preserved.
    def eq(x,y):
        if isinstance(x,(float,int)) and isinstance(y,(float,int)):
            return math.isclose(x,y,rel_tol=1e-10,abs_tol=1e-8) if isinstance(x,float) or isinstance(y,float) else x==y
        if type(x)!=type(y):return False
        if isinstance(x,dict):return x.keys()==y.keys() and all(eq(x[k],y[k])for k in x)
        if isinstance(x,list):return len(x)==len(y) and all(eq(i,j)for i,j in zip(x,y))
        return x==y
    for left,right in zip(expected['sections'][1]['body']['HIRC']['objects'],actual['sections'][1]['body']['HIRC']['objects']):
        k=left['id'].get('Hash')
        if k==MASTER or k in planned_new:
            # HIRC serialized size is derived from payload by the native packer.
            left={x:y for x,y in left.items() if x!='size'}
            right={x:y for x,y in right.items() if x!='size'}
        if not eq(left,right):raise ValueError(f'HIRC readback mismatch: {k}')
    for gate in report['gates']:
        c=b[gate['playlist']]['body']['MusicRandomSequenceContainer']
        if [b[b[item['segment_id']]['body']['MusicSegment']['music_node_params']['children']['items'][0]]['body']['MusicTrack']['playlist'][0]['source_id']for item in c['playlist_items'][1:]]!=gate['ordered_sources']:
            raise ValueError('Rotation source order changed.')

if __name__=='__main__':main()
