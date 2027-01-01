from workspace import workspace
import csv,json,pathlib
r=workspace()
states={
'c2130_A':'margit-the-fell-omen--stormhill',
'c2130_B':'morgott-the-omen-king--leyndell-royal-capital',
'c4750':'godrick-the-grafted--stormveil-castle',
'c4760':'fire-giant--flame-peak',
'c4710':'god-devouring-serpent-rykard-lord-of-blasphemy--volcano-manor',
'c4720':'godfrey-first-elden-lord-hoarah-loux-warrior--leyndell-ashen-capital',
'c2190':'radagon-of-the-golden-order-elden-beast--stone-platform',
'c4800':'mohg-lord-of-blood--mohgwyn-dynasty-mausoleum',
'c4510':'lichdragon-fortissax--deeproot-depths',
'c5020':'putrescent-knight--stone-coffin-fissure',
'c5130':'messmer-the-impaler-base-serpent-messmer--specimen-storehouse',
'c5200':'metyr-mother-of-fingers--finger-ruins-of-miyr',
'c5210':'divine-beast-dancing-lion--belurat-tower-settlement',
'c5220':'promised-consort-radahn-radahn-consort-of-miquella--enir-ilim',
'c5230':'scadutree-avatar--scaduview',
'c5300':'rellana-twin-moon-knight--castle-ensis',
'c4730':'starscourge-radahn--wailing-dunes',
'c2120':'malenia-blade-of-miquella-malenia-goddess-of-rot--elphael-brace-of-the-haligtree',
'c2110':'beast-clergyman-maliketh-the-black-blade--crumbling-farum-azula',
}
a=json.loads((r/'deck-baseline/vanilla-bank/sd-cs_smain/soundbank.json').read_text())
ix={x['id'].get('Hash'):x for x in a['sections'][1]['body']['HIRC']['objects']}
m=json.loads((r/'manifest.json').read_text())
cues={k.strip():v for v in m['media'] for k in v['cue_keys']}
routes={v['BgmEnemyType']:int(v['node_id']) for v in csv.DictReader((r/'deck-baseline/vanilla-bank/reference-routes.csv').open(encoding='utf-8-sig'))}
def h(s):
 v=2166136261
 for x in s.lower().encode():v=((v*16777619)^x)&0xffffffff
 return v
phasekeys=[0,h('HU1'),h('HU2')]
plan=[]; errors=[]
for state,key in states.items():
 boss=ix[routes[state]]['body']['MusicSwitchContainer']
 phases={x['key']:x['node_id'] for x in boss['tree']['children']}
 q=sorted((k for k in cues if k.startswith(key+'|')),key=lambda k:int(k.rsplit('|',1)[1]))
 bysource={}
 for phase,pk in enumerate(phasekeys,1):
  if pk not in phases or not phases[pk] or phase>len(q):continue
  cue=q[phase-1];v=cues[cue];nid=phases[pk]
  if nid in bysource:
   if bysource[nid]['media_id']!=v['id']:errors.append((state,cue,'shared phase node',nid))
   else:bysource[nid]['cues'].append(cue)
   continue
  c=ix[nid]['body']['MusicRandomSequenceContainer'];sp=c['playlist_items'][-1]['segment_id']
  seg=ix[sp]['body']['MusicSegment'];ts=seg['music_node_params']['children']['items']
  if len(ts)!=1:errors.append((state,cue,'multiple tracks',ts));continue
  t=ix[ts[0]]['body']['MusicTrack']
  if len(t['sources'])!=1 or not t['playlist'] or any(x['source_id']!=0 or not x['event_id'] for x in t['playlist'][1:]):errors.append((state,cue,'complex playlist',t['sources'],t['playlist']));continue
  item={'state':state,'route':routes[state],'cues':[cue],'media_id':v['id'],'song':v['song'],'nodes':[nid,sp,ts[0]],'phase':phase}
  bysource[nid]=item;plan.append(item)
 # Explicitly duplicate approved same song phases even if engine has fewer states.
 for cue in q:
  if any(cue in z['cues'] for z in bysource.values()):continue
  same=[z for z in bysource.values() if z['media_id']==cues[cue]['id']]
  if same:same[0]['cues'].append(cue)
  else:errors.append((state,cue,'phase not separately routed'))
p=r/'deck-baseline/major-state-plan.json'
p.write_text(json.dumps({'plan':plan,'errors':errors},indent=2),encoding='utf-8')
print('states',len(states),'tracks',len(plan),'assigned cues',sum(len(x['cues']) for x in plan),'errors',len(errors))
for x in errors:print(str(x)[:600])
for x in plan:print(x['state'],x['phase'],x['song'],x['nodes'])
