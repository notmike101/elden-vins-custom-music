from workspace import workspace
import json,pathlib,struct
r=workspace(); d=r/'deck-baseline'; p=json.loads((d/'custom-expanded-plan.json').read_text()); plan=p['plan']; all=json.loads((d/'all-bgm-init-healthbars.json').read_text()); rows=json.loads((d/'resolved-route-candidates.json').read_text());
# The stock event already takes a nonzero per-encounter BGM parameter: branches at indexes 6/16/23/28 choose that parameter instead of generic fallbacks.
selected={'bols-carian-knight--cuckoos-evergaol':'m60_33_45_00','onyx-lord--royal-grave-evergaol':'m60_36_50_00','adan-thief-of-fire--malefactors-evergaol':'m60_38_41_00','godefroy-the-grafted--golden-lineage-evergaol':'m60_39_50_00','ancient-hero-of-zamor--weeping-evergaol':'m60_42_33_00','crucible-knight--stormhill-evergaol':'m60_42_37_00','bloodhound-knight-darriwil--forlorn-hound-evergaol':'m60_44_35_00','roundtable-knight-vyke--lord-contenders-evergaol':'m60_53_56_00'}
for k,mp in selected.items():
 a=next(x for x in rows if x['encounter']==k); assert not any(x['encounter']==k for x in plan)
 ev=next(x for x in all if x['map']==mp+'.emevd.dcx' and x['eventId']==0); match=[]
 for i in ev['instructions']:
  b=bytes.fromhex(i['args']);
  if i['bank']==2000 and i['id']==6 and len(b)==32 and struct.unpack_from('<I',b,4)[0]==90005885:
   v=struct.unpack('<8I',b); assert not i['param'] and v[3] in (0,921100); match.append((i,v))
 assert len(match)==1,(k,match); i,v=match[0]
 plan.append({'encounter':k,'cues':[k+'|'+str(c[0]) for c in a['cues']],'entity':v[2],'map':ev['map'],'original_state':'MidBoss_NewCircle' if v[3] else 'Evergaol fallback','base_param':921100,'patches':[{'map':ev['map'],'event':0,'instruction':i['index'],'template':90005885,'old_param':v[3],'offset':12}],'new_param':830000+len(plan),'new_state':f'MikeBoss{len(plan)+1:03d}'})
(d/'custom-evergaol-plan.json').write_text(json.dumps(p,indent=2),encoding='utf-8'); print('states',len(plan),'cues',sum(len(a['cues']) for a in plan))
