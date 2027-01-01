from workspace import workspace
import json,pathlib,collections
r=workspace();d=r/'deck-baseline';p=json.loads((d/'custom-field-plan.json').read_text());plan=p['plan'];rows=json.loads((d/'resolved-route-candidates.json').read_text());all=json.loads((d/'resolved-bgm-healthbars.json').read_text());h=collections.defaultdict(list)
for z in all:
 if z['kind']=='healthbar':h[z['map'],z['entity']].append(z)
# Exact names/locations in runtime healthbar records after normalizing punctuation.
selected={
'commander-oneil--swamp-of-aeonia':('m60_49_38_00',1049380800,90005870),
'nights-cavalry--bellum-highway':('m60_36_48_00',1036480340,90005871),
'nights-cavalry--caelid':('m60_49_37_00',1049370800,90005871),
'nights-cavalry--dragonbarrow':('m60_52_41_00',1052410850,90005871),
'nights-cavalry--forbidden-lands':('m60_48_51_00',1048510800,90005871),
'nights-cavalry--limgrave':('m60_43_37_00',1043370340,90005871),
'nights-cavalry--liurnia-of-the-lakes':('m60_39_43_00',1039430340,90005871),
'nights-cavalry--weeping-peninsula':('m60_44_32_00',1044320342,90005871),
}
for k,(mp,entity,template) in selected.items():
 a=next(x for x in rows if x['encounter']==k); mp+='.emevd.dcx';sites=set()
 for q in h[mp,entity]:
  for t in q['chain']:
   if t['callee']==template and t['map']==mp and t['args'][2]==entity:sites.add((t['map'],t['event'],t['instruction'],t['args'][2],tuple(t['args'])))
 assert len(sites)==1,k;pid=830000+len(plan); plan.append({'encounter':k,'cues':[k+'|'+str(c[0]) for c in a['cues']],'entity':entity,'map':mp,'original_state':'field-healthbar transition (experimental)','base_param':931000,'patches':[], 'field_patches':[{'map':x[0],'event':x[1],'instruction':x[2],'entity':x[3],'args':list(x[4]),'local_event':89000000+pid,'template':template} for x in sorted(sites)],'new_param':pid,'new_state':f'MikeBoss{len(plan)+1:03d}'})
# These actual local events already consume a per-encounter BGM parameter at argument word 4.
for k,mp,entity,template in [('ghostflame-dragon--scadu-altus','m61_49_43_00',2049430800,2049430830),('jagged-peak-drake--jagged-peak','m61_52_40_00',2052400800,2052400202)]:
 a=next(x for x in rows if x['encounter']==k);mp+='.emevd.dcx';site={(t['map'],t['event'],t['instruction'],t['args'][4]) for q in h[mp,entity] for t in q['chain'] if t['callee']==template and t['args'][2]==entity and t['args'][4]==920300};assert len(site)==1,k
 z=next(iter(site));pid=830000+len(plan);plan.append({'encounter':k,'cues':[k+'|'+str(c[0]) for c in a['cues']],'entity':entity,'map':mp,'original_state':'actual local event BGM arg','patches':[{'map':z[0],'event':z[1],'instruction':z[2],'template':template,'old_param':z[3],'offset':16,'init_id':0}],'new_param':pid,'new_state':f'MikeBoss{len(plan)+1:03d}'})
(d/'custom-night-plan.json').write_text(json.dumps(p,indent=2),encoding='utf-8');print('states',len(plan),'cues',sum(len(a['cues']) for a in plan))
