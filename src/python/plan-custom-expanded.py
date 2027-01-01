from workspace import workspace
import json,pathlib,collections
r=workspace(); d=r/'deck-baseline'
base=json.loads((d/'custom-common-plan.json').read_text()); plan=base['plan']; known=json.loads((d/'resolved-route-candidates.json').read_text());
# Aliases whose arena/map and named healthbar independently agree; do not use a same-name boss elsewhere.
selected={
'ancestor-spirit--hallowhorn-grounds-south':['m12_08_00_00'],
'ancient-dragon-man--dragons-pit':['m43_01_00_00'],
'ancient-hero-of-zamor--giant-conquering-heros-grave':['m30_17_00_00'],
'ancient-hero-of-zamor--sainted-heros-grave':['m30_08_00_00'],
'astel-naturalborn-of-the-void--lake-of-rot':['m12_04_00_00'],
'crucible-knight-ordovis-crucible-knight--auriza-heros-grave':['m30_10_00_00'],
'elemer-of-the-briar--the-shaded-castle':['m60_39_54_00'],
'erdtree-burial-watchdog-imps--impalers-catacombs':['m30_01_00_00'],
'esgar-priest-of-blood--leyndell-catacombs':['m35_00_00_00'],
'fell-twin--forbidden-lands':['m34_14_00_00'],
'lamenter--lamenters-gaol':['m41_02_00_00'],
'leonine-misbegotten--castle-morne':['m60_43_30_00'],
'loretta-knight-of-the-haligtree--miquellas-haligtree':['m15_00_00_00'],
'onyx-lord--sealed-tunnel':['m34_12_00_00'],
'red-wolf-of-the-champion--gelmir-heros-grave':['m30_09_00_00'],
'regal-ancestor-spirit--hallowhorn-grounds-north':['m12_09_00_00'],
'romina-saint-of-the-bud--ancient-ruins-of-rauh':['m61_44_45_00','m61_44_45_10'],
'spiritcaller-snail--roads-end-catacombs':['m30_03_00_00'],
'ulcerated-tree-spirit--fringefolk-heros-grave':['m18_00_00_00'],
'valiant-gargoyle--siofra-aqueduct':['m12_02_00_00'],
}
used={(v['map'],v['event'],v['instruction']) for a in plan for v in a['patches']}; old_cues=sum(len(a['cues']) for a in plan)
for a in known:
 k=a['encounter'];
 if k not in selected:continue
 sites=set(); entities=set()
 for q in a['candidates']:
  if q['map'].split('.')[0] not in selected[k]:continue
  for call in q['calls']:
   if call['kind']!='boss-music' or not call.get('param_state') or call.get('param',0)<=0:continue
   for z in call['chain']:
    if z['map']==q['map'] and z['callee'] in (9005822,9005823,9005824) and len(z['args'])>=4 and z['args'][2]==q['entity'] and z['args'][3]==call['param']:
     sites.add((z['map'],z['event'],z['instruction'],z['callee'],call['param'],call['param_state']));entities.add(q['entity'])
 assert sites and len(entities)==1 and len({x[-1]for x in sites})==1,k
 assert all(x[:3] not in used for x in sites),k
 assert {x[0].split('.')[0] for x in sites}==set(selected[k]),k
 used.update(x[:3] for x in sites)
 plan.append({'encounter':k,'cues':[k+'|'+str(c[0]) for c in a['cues']], 'map':sorted(sites)[0][0],'entity':next(iter(entities)),'original_state':next(iter(sites))[-1],'patches':[{'map':z[0],'event':z[1],'instruction':z[2],'template':z[3],'old_param':z[4],'offset':12} for z in sorted(sites)],'new_param':830000+len(plan),'new_state':f'MikeBoss{len(plan)+1:03d}'})
assert len({k for a in plan for k in a['cues']})==sum(len(a['cues'])for a in plan)
(d/'custom-expanded-plan.json').write_text(json.dumps({'plan':plan,'hold':base['hold']},indent=2),encoding='utf-8')
print('additional',len(plan)-58,'cues',sum(len(a['cues'])for a in plan)-old_cues,'total',len(plan),sum(len(a['cues'])for a in plan))
