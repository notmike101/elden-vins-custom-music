from workspace import workspace
import json,pathlib,struct
r=workspace();d=r/'deck-baseline';p=json.loads((d/'custom-evergaol-plan.json').read_text());plan=p['plan'];all=json.loads((d/'all-bgm-init-healthbars.json').read_text());rows=json.loads((d/'resolved-route-candidates.json').read_text());
# Explicit map and boss entity from the actual effective Vins files, including Vins replacement names.
selected={
'beastman-of-farum-azula--dragonbarrow-cave':('m31_10_00_00',[31100800]),
'cleanrot-knight--abandoned-cave':('m31_20_00_00',[31200800]),
'commander-gaius--scaduview':('m61_49_48_00',[2049480800]),
'crystalian--academy-crystal-cave':('m31_06_00_00',[31060800]),
'crystalian--altus-tunnel':('m32_05_00_00',[32050800]),
'curseblade-labirith--bonny-gaol':('m41_01_00_00',[41010800]),
'erdtree-burial-watchdog--minor-erdtree-catacombs':('m30_14_00_00',[30140800]),
'fias-champions--deeproot-depths':('m12_03_00_00',[12030800]),
'full-grown-fallingstar-beast--mt-gelmir':('m60_36_54_00',[1036540800]),
'godskin-apostle--divine-tower-of-caelid':('m34_13_00_00',[34130800,34130850]),
'godskin-apostle-godskin-noble-spiritcaller-snail--spiritcaller-cave':('m31_22_00_00',[31220800]),
'godskin-noble--volcano-manor':('m16_00_00_00',[16000850]),
'grave-warden-duelist-little-living-jars--auriza-side-tomb':('m30_13_00_00',[30130800]),
'magma-wyrm-makar--ruin-strewn-precipice':('m39_20_00_00',[39200800]),
'midra-lord-of-frenzied-flame--midras-manse':('m28_00_00_00',[28000800]),
'mimic-tear--nokron-eternal-city':('m12_02_00_00',[12020850]),
'miquellan-loyalists--enir-ilim':('m20_01_00_00',[20010850]),
'miranda-the-blighted-bloom--tombsward-cave':('m31_02_00_00',[31020800]),
'necromancer-garris--sages-cave':('m31_19_00_00',[31190850]),
'nox-swordstress-nox-monk--sellia-town-of-sorcery':('m60_49_39_00',[1049390800]),
'omenkiller-miranda-the-blighted-bloom--perfumers-grotto':('m31_18_00_00',[31180800]),
'patches--murkwater-cave':('m31_00_00_00',[31000800,31000850]),
'perfumer-tricia-misbegotten-warrior--unsightly-catacombs':('m30_12_00_00',[30120800]),
'sir-gideon-the-all-knowing--leyndell-ashen-capital':('m11_05_00_00',[11050850]),
'soldier-of-godrick--cave-of-knowledge':('m18_00_00_00',[18000850]),
}
used={(v['map'],v['event'],v['instruction']) for a in plan for v in a['patches']};
for k,(mp,entities) in selected.items():
 a=next(x for x in rows if x['encounter']==k); assert not any(x['encounter']==k for x in plan); sites=[]
 for ev in all:
  if ev['map']!=mp+'.emevd.dcx':continue
  for i in ev['instructions']:
   b=bytes.fromhex(i['args']);
   if i['bank']!=2000 or i['id'] not in (0,6) or len(b)<16:continue
   v=struct.unpack_from('<4I',b);
   if v[2] not in entities or v[1] not in (9005822,9005823,9005824,28002830,31002833,31002873):continue
   assert not i['param'];assert (ev['map'],ev['eventId'],i['index']) not in used
   sites.append({'map':ev['map'],'entity':v[2],'event':ev['eventId'],'instruction':i['index'],'template':v[1],'old_param':v[3],'offset':12,'init_id':i['id']})
 assert sites and set(s['entity'] for s in sites)==set(entities),(k,sites)
 base=sites[0]['old_param'] if sites[0]['old_param'] not in (900000,90003101) else 931000
 plan.append({'encounter':k,'cues':[k+'|'+str(c[0]) for c in a['cues']],'entity':entities[0],'map':mp+'.emevd.dcx','original_state':'exact Vins encounter BGM call','base_param':base,'patches':sites,'new_param':830000+len(plan),'new_state':f'MikeBoss{len(plan)+1:03d}'})
(d/'custom-vins-plan.json').write_text(json.dumps(p,indent=2),encoding='utf-8');print('states',len(plan),'cues',sum(len(a['cues']) for a in plan))
