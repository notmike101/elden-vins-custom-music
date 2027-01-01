from workspace import workspace
from bank_levels import compensate_track_volumes, hierarchy
import copy,hashlib,json,pathlib,shutil,subprocess,math,sys
r=workspace()
d=r/(sys.argv[1] if len(sys.argv)>1 else 'custom-common-candidate'); package=d/'package'; sd=package/'sd';sd.mkdir()
starter=r/'starter-pack'
bankdir=d/'bank-work';shutil.copytree(starter/'bank-readback',bankdir)
shutil.copytree(starter/'package/sd/wem',sd/'wem')
data=json.loads((bankdir/'soundbank.json').read_text())
objs=data['sections'][1]['body']['HIRC']['objects'];ix={x['id'].get('Hash'):x for x in objs if 'Hash'in x['id']}
old=copy.deepcopy(data)
master=ix[1001573296]['body']['MusicSwitchContainer']
def h(s):
 v=2166136261
 for x in s.lower().encode():v=((v*16777619)^x)&0xffffffff
 return v
def pathmap(tree,path=()):
 if not tree['children']:return {path:tree['node_id']}
 return {k:v for n in tree['children'] for k,v in pathmap(n,path+(n['key'],)).items()}
oldroutes=pathmap(master['tree'])
def update_tree(b):
 flat=[b['tree']]
 def add(n):
  n['children'].sort(key=lambda x:x['key'])
  n['child_count']=len(n['children'])
  n['first_child_index']=len(flat) if n['children'] else 0
  flat.extend(n['children'])
  for ch in n['children']:add(ch)
 add(b['tree']);b['tree_size']=len(flat)*12
def node(key=0,target=0,children=None):
 return {'key':key,'node_id':target,'first_child_index':0,'child_count':0,'weight':50,'probability':100,'children':children or []}
def newbranch(key,nid):
 n=node(0,nid)
 for _ in range(4):n=node(0,0,[n])
 return node(key,0,[n])
used=set(ix);counter=1200000000
def uid():
 global counter
 while counter in used:counter+=1
 x=counter;used.add(x);counter+=1
 return x
def clone(oid,newid):
 x=copy.deepcopy(ix[oid]);x['id']={'Hash':newid};objs.append(x);ix[newid]=x
 return next(iter(x['body'].values()))
def children(b,items):b['children']={'count':len(items),'items':items}
def mnp(b):return b['music_trans_node_params']['music_node_params']
def parent(b,nid):b['node_base_params']['direct_parent_id']=nid
manifest=json.loads((r/'manifest.json').read_text());bycue={k.strip():v for v in manifest['media'] for k in v['cue_keys']}
plan=json.loads((r/'deck-baseline'/(sys.argv[2] if len(sys.argv)>2 else 'custom-common-plan.json')).read_text())['plan']
sources={z['media_information']['source_id'] for x in objs for z in x['body'].get('MusicTrack',{}).get('sources',[])}
keys=r/'tools/nuxe/Nuxe 1.2.1/res/BinderKeys/EldenRing_PC/Hash';allpaths='\n'.join((keys/k).read_text(encoding='utf-8-sig') for k in ('sd.txt','sd_dlc02.txt'))
media={};routes=[]
def copy_media(rec):
 if rec['id'] in media:return media[rec['id']]
 source=950002000+len(media)
 assert source not in sources and f'/{source}.wem' not in allpaths
 src=r/'media'/rec['wem'];assert hashlib.sha256(src.read_bytes()).hexdigest()==rec['wem_sha256']
 out=sd/'wem'/str(source)[:2]/f'{source}.wem';out.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(src,out)
 media[rec['id']]=source
 return source
def phase_graph(switch_id,cue):
 rec=bycue[cue];dur=rec['sample_count']*1000/rec['sample_rate'];source=copy_media(rec)
 cont_id,seg_id,track_id=uid(),uid(),uid()
 cont=clone(525584902,cont_id);parent(mnp(cont),switch_id);children(mnp(cont),[seg_id])
 root,leaf=copy.deepcopy(cont['playlist_items'][0]),copy.deepcopy(cont['playlist_items'][-1])
 root.update(playlist_item_id=uid(),child_count=1,loop_base=0)
 leaf.update(playlist_item_id=uid(),segment_id=seg_id,child_count=0,loop_base=0)
 cont['playlist_items']=[root,leaf];cont['playlist_item_count']=2
 rule=copy.deepcopy(cont['music_trans_node_params']['transition_rules'][0]);rule['source_ids']=[-1];rule['destination_ids']=[-1]
 rule['source_transition_rule'].update(sync_type='ExitMarker',transition_time=500,fade_offet=500,fade_curve='Sine',play_post_exit=0)
 rule['destination_transition_rule'].update(transition_time=100,fade_curve='Linear',fade_offet=0,play_pre_entry=1)
 cont['music_trans_node_params'].update(transition_rule_count=1,transition_rules=[rule])
 seg=clone(728137174,seg_id);parent(seg['music_node_params'],cont_id);children(seg['music_node_params'],[track_id])
 seg['duration']=dur;seg['markers']=[{'id':43573010,'position':0.,'string_length':0,'string':''},{'id':3898567437,'position':max(dur-3000,0.),'string_length':10,'string':'LoopCheck'},{'id':1539036744,'position':dur,'string_length':0,'string':''}];seg['marker_count']=3
 t=clone(725679064,track_id);parent(t,seg_id);assert len(t['playlist'])==1 and len(t['sources'])==1
 t['sources'][0].update(source_type='Streaming',media_information={'source_id':source,'in_memory_media_size':rec['wem_bytes'],'source_flags':0})
 t['playlist'][0].update(source_id=source,play_at=0.,begin_trim_offset=0.,end_trim_offset=0.,source_duration=dur)
 t['clip_items']=[];t['clip_item_count']=0
 return {'cue':cue,'source':source,'nodes':[cont_id,seg_id,track_id],'duration_ms':dur,'sha256':rec['wem_sha256'],'song':rec['song']}
wild=next(c for c in master['tree']['children'] if c['key']==0)
for a in plan:
 switch_id=uid();switch=clone(83391947,switch_id);parent(mnp(switch),1001573296)
 a['tracks']=[phase_graph(switch_id,cue) for cue in a['cues']]
 a['switch_id']=switch_id
 a['state_hash']=h(a['new_state'])
 assert a['state_hash'] not in {x['key'] for x in wild['children']}
 children(mnp(switch),[x['nodes'][0] for x in a['tracks']])
 rule=copy.deepcopy(switch['music_trans_node_params']['transition_rules'][0])
 rule['source_transition_rule'].update(sync_type='Immediate',transition_time=500,fade_offet=500,play_post_exit=0)
 rule['destination_transition_rule'].update(transition_time=500,fade_offet=0,play_pre_entry=1,clue_filter_hash=0)
 switch['music_trans_node_params'].update(transition_rule_count=1,transition_rules=[rule])
 phasekeys=[0,h('HU1'),h('HU2')]
 switch['tree']=node(0,0,[node(k,t['nodes'][0]) for k,t in zip(phasekeys,a['tracks'])]+[node(h('NoBattle'),0)])
 update_tree(switch)
 wild['children'].append(newbranch(a['state_hash'],switch_id))
 mnp(master)['children']['items'].append(switch_id);mnp(master)['children']['count']+=1
 routes.append(a)
update_tree(master)
newroutes=pathmap(master['tree'])
assert all(newroutes[k]==v for k,v in oldroutes.items())
assert len(newroutes)==len(oldroutes)+len(routes)
for a in routes:
 assert newroutes[(0,a['state_hash'],0,0,0,0,0)]==a['switch_id']
# Wwise loads HIRC children before their parents. Appending parent-first objects made the whole bank silent in the Deck test.
newids={a['switch_id'] for a in routes}|{i for a in routes for t in a['tracks'] for i in t['nodes']}
ordered=[]
for a in routes:
 for t in a['tracks']:
  ordered.extend(ix[i] for i in reversed(t['nodes']))
 ordered.append(ix[a['switch_id']])
assert len(ordered)==len(newids)
existing=[o for o in objs if o['id'].get('Hash') not in newids]
pos=next(i for i,o in enumerate(existing) if o['id'].get('Hash')==1001573296)
objs[:]=existing[:pos]+ordered+existing[pos:]
# Balance inherited static Wwise gains at the music track leaves, not shared parent nodes.
targets={route['source_id']:-2.5 for route in json.loads((starter/'starter-manifest.json').read_text())['routes']}
targets.update({source:-2.5 for source in media.values()})
gain_report=compensate_track_volumes(data,targets)
(d/'bank-static-levels.json').write_text(json.dumps(gain_report,indent=2),encoding='utf-8')
data['sections'][1]['body']['HIRC']['object_count']=len(objs)
(bankdir/'soundbank.json').write_text(json.dumps(data,ensure_ascii=False),encoding='utf-8')
packer=r/'tools/yonder-source/external/rewwise/bnk2json.exe'
subprocess.run([str(packer),str(bankdir)],check=True,capture_output=True)
shutil.copyfile(d/'bank-work.created.bnk',sd/'cs_smain.bnk')
subprocess.run([str(packer),str(sd/'cs_smain.bnk')],check=True,capture_output=True)
rep=json.loads((sd/'cs_smain/soundbank.json').read_text());idx={x['id'].get('Hash'):x for x in rep['sections'][1]['body']['HIRC']['objects'] if 'Hash'in x['id']}
assert len(rep['sections'][1]['body']['HIRC']['objects'])==len(objs)
assert pathmap(idx[1001573296]['body']['MusicSwitchContainer']['tree'])==newroutes
checked=set()
for obj in idx.values():
 track=obj['body'].get('MusicTrack')
 if not track:continue
 ids={v['media_information']['source_id'] for v in track['sources']} & targets.keys()
 if not ids:continue
 actual=sum(part['volume_db'] for part in hierarchy(obj,idx))
 assert all(math.isclose(actual,targets[i],abs_tol=1e-5) for i in ids)
 checked.update(ids)
assert checked==targets.keys()

for a in routes:
 switch=idx[a['switch_id']]['body']['MusicSwitchContainer'];assert set(pathmap(switch['tree']).values())=={0,*[t['nodes'][0] for t in a['tracks']]}
 for t in a['tracks']:
  i=idx[t['nodes'][-1]]['body']['MusicTrack'];assert i['sources'][0]['media_information']['source_id']==t['source']
  assert math.isclose(idx[t['nodes'][-2]]['body']['MusicSegment']['duration'],t['duration_ms'],abs_tol=1e-8)
shutil.move(str(sd/'cs_smain'),str(d/'bank-readback'))
dll=r/'tools/yonder-unlock-source/unlock_wwise_states_er.dll';shutil.copyfile(dll,package/dll.name)
(d/'custom-route-manifest.json').write_text(json.dumps({'routes':routes,'tracks':len(media),'cues':sum(len(x['tracks']) for x in routes),'existing_cues':json.loads((starter/'starter-manifest.json').read_text())['cues'],'candidate_files':sum(1 for x in package.rglob('*') if x.is_file()),'bytes':sum(x.stat().st_size for x in package.rglob('*') if x.is_file())},indent=2),encoding='utf-8')
print('new states',len(routes),'new cues',sum(len(x['tracks']) for x in routes),'new unique WEMs',len(media),'new bank nodes',len(objs)-len(old['sections'][1]['body']['HIRC']['objects']))
