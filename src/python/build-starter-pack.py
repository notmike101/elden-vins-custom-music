from workspace import workspace
import copy,hashlib,json,pathlib,shutil,subprocess,math
r=workspace()
baseline=r/'deck-baseline/vanilla-bank/sd-cs_smain'
dest=r/'starter-pack'
if dest.exists():raise FileExistsError(dest)
dest.mkdir()
bankdir=dest/'bank-work';shutil.copytree(baseline,bankdir)
package=dest/'package/sd';package.mkdir(parents=True)
data=json.loads((bankdir/'soundbank.json').read_text())
objs=data['sections'][1]['body']['HIRC']['objects'];idx={x['id'].get('Hash'):x for x in objs if 'Hash'in x['id']}
manifest=json.loads((r/'manifest.json').read_text())
byid={m['id']:m for m in manifest['media']}
plan=json.loads((r/'deck-baseline/major-state-plan.json').read_text())
assert not plan['errors']
assert len({n for x in plan['plan'] for n in x['nodes']})==sum(len(x['nodes']) for x in plan['plan'])
old_ids={s['media_information']['source_id'] for x in objs for s in x['body'].get('MusicTrack',{}).get('sources',[])}
keys=r/'tools/nuxe/Nuxe 1.2.1/res/BinderKeys/EldenRing_PC/Hash'
allpaths='\n'.join(p.read_text(encoding='utf-8-sig') for p in (keys/'sd.txt',keys/'sd_dlc02.txt'))
used=[]; created={}; changed=set()
def copy_media(rec):
 if rec['id'] in created:return created[rec['id']]
 source_id=950001000+len(created)
 assert source_id not in old_ids and source_id not in idx and f'/{source_id}.wem' not in allpaths
 wem=r/'media'/rec['wem'];assert hashlib.sha256(wem.read_bytes()).hexdigest()==rec['wem_sha256']
 out=package/'wem'/str(source_id)[:2]/f'{source_id}.wem';out.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(wem,out)
 created[rec['id']]=source_id
 return source_id
def patch_track(track,rec,source_id,duration,menu=False):
 assert len(track['sources'])==1 and len(track['playlist'])>=1 and all(x['source_id']==0 and x['event_id'] for x in track['playlist'][1:])
 for clip in track['playlist'][1:]:clip['play_at']=min(clip['play_at'],max(duration-1000,0))
 track['sources'][0].update(source_type='Streaming',media_information={'source_id':source_id,'in_memory_media_size':rec['wem_bytes'],'source_flags':0})
 track['playlist'][0].update(source_id=source_id,play_at=0.,begin_trim_offset=0.,end_trim_offset=0.,source_duration=duration)
 if menu:
  fadein=copy.deepcopy(next(c for c in track['clip_items'] if c['auto_type']=='FadeIn'));fadeout=copy.deepcopy(next(c for c in track['clip_items'] if c['auto_type']=='FadeOut'));fadeout['graph_points'][1]['from']=max(0,duration/1000-1.5);fadeout['graph_points'][2]['from']=duration/1000;track['clip_items']=[fadein,fadeout]
 else:track['clip_items']=[]
 track['clip_item_count']=len(track['clip_items'])
for item in plan['plan']:
 rec=byid[item['media_id']];source_id=copy_media(rec);duration=rec['sample_count']*1000/rec['sample_rate']
 container_id,segment_id,track_id=item['nodes'];changed.update(item['nodes'])
 cont=idx[container_id]['body']['MusicRandomSequenceContainer']
 assert segment_id in cont['music_trans_node_params']['music_node_params']['children']['items']
 root,loop=copy.deepcopy(cont['playlist_items'][0]),copy.deepcopy(cont['playlist_items'][-1]);assert root['segment_id']==0 and loop['segment_id']==segment_id
 root.update(child_count=1,loop_base=0);loop.update(loop_base=0)
 cont['playlist_items']=[root,loop];cont['playlist_item_count']=2
 base=copy.deepcopy(cont['music_trans_node_params']['transition_rules'][0])
 base['source_transition_rule'].update(sync_type='ExitMarker',transition_time=500,fade_offet=500,fade_curve='Sine',play_post_exit=0)
 base['destination_transition_rule'].update(transition_time=100,fade_curve='Linear',fade_offet=0,play_pre_entry=1)
 cont['music_trans_node_params'].update(transition_rule_count=1,transition_rules=[base])
 seg=idx[segment_id]['body']['MusicSegment'];assert seg['music_node_params']['children']['items']==[track_id]
 seg['duration']=duration;seg['markers']=[{'id':43573010,'position':0.,'string_length':0,'string':''},{'id':3898567437,'position':max(duration-3000,0.),'string_length':10,'string':'LoopCheck'},{'id':1539036744,'position':duration,'string_length':0,'string':''}];seg['marker_count']=3
 patch_track(idx[track_id]['body']['MusicTrack'],rec,source_id,duration)
 used.append({**item,'source_id':source_id,'duration_ms':duration,'sha256':rec['wem_sha256']})
rec=json.loads((r/'menu-manifest.json').read_text());source_id=copy_media(rec);duration=rec['sample_count']*1000/rec['sample_rate']
seg=idx[534166703]['body']['MusicSegment'];seg['duration']=duration;seg['markers'][0]['position']=0.;seg['markers'][1]['position']=duration
patch_track(idx[547411112]['body']['MusicTrack'],rec,source_id,duration,True);changed.update((534166703,547411112))
used.append({'state':'menu','cues':['main-menu|1'],'song':rec['song'],'nodes':[534166703,547411112],'source_id':source_id,'duration_ms':duration,'sha256':rec['wem_sha256']})
(bankdir/'soundbank.json').write_text(json.dumps(data,ensure_ascii=False),encoding='utf-8')
packer=r/'tools/yonder-source/external/rewwise/bnk2json.exe'
subprocess.run([str(packer),str(bankdir)],check=True,capture_output=True)
shutil.copyfile(dest/'bank-work.created.bnk',package/'cs_smain.bnk')
subprocess.run([str(packer),str(package/'cs_smain.bnk')],check=True,capture_output=True)
read=package/'cs_smain/soundbank.json';rep=json.loads(read.read_text())
actual=rep['sections'][1]['body']['HIRC']['objects'];after={x['id'].get('Hash'):x for x in actual if 'Hash'in x['id']}
def eq(a,b):
 if isinstance(a,float) and isinstance(b,(int,float)):return math.isclose(a,b,rel_tol=1e-12,abs_tol=1e-12)
 if type(a)!=type(b):return False
 if isinstance(a,dict):return a.keys()==b.keys() and all(eq(a[k],b[k]) for k in a)
 if isinstance(a,list):return len(a)==len(b) and all(eq(x,y) for x,y in zip(a,b))
 return a==b
original=json.loads((baseline/'soundbank.json').read_text());orig=original['sections'][1]['body']['HIRC']['objects'];assert len(actual)==len(orig)
for x,y in zip(orig,actual):
 assert x['id']==y['id']
 if x['id'].get('Hash') not in changed: assert eq(x,y),x['id']
for x in used:
 s,t=x['nodes'][-2:];source=after[t]['body']['MusicTrack']['sources'][0]
 assert source['source_type']=='Streaming' and source['media_information']['source_id']==x['source_id'];assert math.isclose(after[s]['body']['MusicSegment']['duration'],x['duration_ms'],abs_tol=1e-8)
hashes=lambda p:{x.name:hashlib.sha256(x.read_bytes()).hexdigest() for x in p.glob('*.wem')}
assert hashes(baseline)==hashes(package/'cs_smain')
shutil.move(str(package/'cs_smain'),str(dest/'bank-readback'))
files={str(x.relative_to(package)).replace('\\','/'):hashlib.sha256(x.read_bytes()).hexdigest() for x in package.rglob('*') if x.is_file()}
out={'states':len(set(i['state'] for i in used)),'cues':sum(len(i['cues']) for i in used),'tracks':len(created),'changed_nodes':len(changed),'non_target_nodes':len(actual)-len(changed),'files':files,'routes':used,'bytes':sum(x.stat().st_size for x in package.rglob('*') if x.is_file())}
(dest/'starter-manifest.json').write_text(json.dumps(out,indent=2),encoding='utf-8')
print(json.dumps({k:out[k] for k in ['states','cues','tracks','changed_nodes','non_target_nodes','bytes']}))
