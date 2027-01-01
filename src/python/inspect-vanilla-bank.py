from workspace import workspace
import json,pathlib,csv,collections
root=workspace()
bank=root/'deck-baseline/vanilla-bank/sd-cs_smain/soundbank.json'
objs=json.loads(bank.read_text(encoding='utf-8'))['sections'][1]['body']['HIRC']['objects']
def h(x):
    v=2166136261
    for c in x.lower().encode():v=((v*16777619)^c)&0xffffffff
    return v
def oid(obj):
    val=obj['id']
    return val['Hash'] if 'Hash' in val else h(val['String'])
index={oid(x):x for x in objs}
syncs=json.loads((root/'tools/yonder-source/resources/gamedata/er/gamesyncs.json').read_text(encoding='utf-8'))['states']
names={h(k):k for k in syncs}
for vs in syncs.values():
    for v in vs:
        if isinstance(v,str):names.setdefault(h(v),v)
names[0]='*'
main=index[h('Play_m000000000')]
action=index[main['body']['Event']['actions'][0]]
master_id=action['body']['Action']['external_id']
msc=index[master_id]['body']['MusicSwitchContainer']
args=[names.get(x['group_id'],str(x['group_id'])) for x in msc['arguments']]
def leaves(node, path=()):
    if node['children']:
        for child in node['children']:
            yield from leaves(child,path+(child['key'],))
    else:yield path,node['node_id']
rows=[]
for keys,node_id in leaves(msc['tree']):
    if len(keys)!=len(args):continue
    row={group:names.get(key,str(key)) for group,key in zip(args,keys)}
    if row.get('BgmEnemyType')=='*':continue
    row.update({'node_id':node_id,'node_type':next(iter(index[node_id]['body'])) if node_id in index else 'none'})
    rows.append(row)
out=root/'deck-baseline/vanilla-bank/reference-routes.csv'
with out.open('w',newline='',encoding='utf-8-sig') as f:
    w=csv.DictWriter(f,fieldnames=args+['node_id','node_type']);w.writeheader();w.writerows(rows)
print(json.dumps({'master_id':master_id,'arguments':args,'boss_routes':len(rows),'distinct_states':len(set(x['BgmEnemyType'] for x in rows)),'state_phase_pairs':len(set((x['BgmEnemyType'],x.get('BossBattleState')) for x in rows)),'output':str(out)},indent=2))
