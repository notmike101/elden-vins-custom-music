from workspace import workspace
import json,pathlib,collections
r=workspace();d=r/'deck-baseline';p=json.loads((d/'custom-night-plan.json').read_text());plan=p['plan'];rows=json.loads((d/'resolved-route-candidates.json').read_text());major=json.loads((d/'major-state-plan.json').read_text())['plan'];built={x['encounter']for x in plan}|{k.split('|')[0] for a in major for k in a['cues']};
# Exact actor IDs from the user's own game MSB and effective Vins event references.
# (event map, existing initializer, actor list, engagement radius in world units)
selected={
'alecto-black-knife-ringleader--ringleaders-evergaol':[('m60_33_42_00',0,[1033420800],80)],
'count-ymir-mother-of-fingers--cathedral-of-manus-metyr':[('m61_51_45_00',0,[2051450720],80)],
'demi-human-queen--demi-human-forest-ruins':[('m60_43_34_00',0,[1043340340],100)],
'divine-beast-dancing-lion--ancient-ruins-of-rauh':[('m61_46_46_00',0,[2046460800],150),('m61_46_46_10',0,[2046460800],150)],
'erdtree-avatar--mountaintops-of-the-giants':[('m60_52_56_00',0,[1052560800,1052560801],145)],
'extra-1':[('m61_46_42_00',250,[2246420300],300)],
'extra-2':[('m61_48_40_00',200,[2248400200],300)],
'extra-3':[('m61_48_46_00',250,[2248460291],300)],
'extra-4':[('m61_51_45_00',250,[2251450280],300)],
'extra-5':[('m61_45_46_00',250,[2045460200],300),('m61_45_46_10',250,[2045460200],300)],
'extra-6':[('m61_50_46_00',250,[2050460310],300)],
'extra-7':[('m61_50_46_00',250,[2050460300],300)],
'extra-8':[('m61_46_39_00',200,[2246390200],300)],
'extra-9':[('m20_00_00_00',0,[20000410],100)],
'extra-10':[('m61_47_43_00',0,[2047430300],120)],
'extra-11':[('m21_00_00_00',0,[21000470,21000471,21000472,21000473],145)],
'extra-12':[('m61_51_44_00',0,[2051440300],100)],
'extra-13':[('m61_51_44_00',0,[2051440310],100)],
'extra-14':[('m61_46_46_00',0,[2046460290],100),('m61_46_46_10',0,[2046460290],100)],
'extra-15':[('m61_47_39_00',0,[2047390400],100)],
'extra-16':[('m43_01_00_00',0,[43010350],100)],
'extra-17':[('m61_49_44_00',0,[2049440710],100)],
'extra-18':[('m20_00_00_00',0,[20000700],100)],
'extra-19':[('m61_47_46_00',0,[2047460700],100),('m61_47_46_10',0,[2047460700],100)],
'extra-20':[('m61_47_42_00',0,[2047420300],100)],
'extra-21':[('m61_47_40_00',0,[2047400499],100)],
'extra-22':[('m61_47_44_00',0,[2047440360],100),('m61_47_44_10',0,[2047440360],100)],
'extra-23':[('m61_52_42_00',0,[2052420300],100)],
'extra-24':[('m61_51_45_00',0,[2051450730],100)],
'extra-25':[('m61_51_45_00',0,[2051450701],100)],
'extra-26':[('m61_44_46_00',0,[2044460700],100),('m61_44_46_10',0,[2044460700],100)],
'extra-27':[('m22_00_00_00',0,[22000706],100)],
'extra-28':[('m21_00_00_00',0,[21000735,21000745],100)],
'extra-29':[('m21_01_00_00',0,[21010735,21010745],100)],
'flying-dragon-agheel--limgrave':[('m60_43_36_00',0,[1043360800],180)],
'godskin-noble--carian-study-hall':[('m34_11_00_00',0,[34110280],130)],
'magma-wyrm--mt-gelmir':[('m60_35_53_00',0,[1035530800],150)],
'magma-wyrm--volcano-manor':[('m16_00_00_00',0,[16000510],125)],
'nights-cavalry--consecrated-snowfield':[('m60_48_55_00',200,[1248550800,1248550801],150)],
'tree-sentinel--altus-plateau':[('m60_41_51_00',0,[1041510800,1041510801],150)],
'tree-sentinel-shield--scaduview':[('m61_50_47_00',0,[2050480860],150)],
'tree-sentinel-torch--scaduview':[('m61_50_47_00',0,[2050470800],150)],
}
missing={x['encounter']for x in rows}-built;assert missing==set(selected),(missing-set(selected),set(selected)-missing)
msbs=json.loads((d/'effective-map-enemies.json').read_text());known={a['EntityID']for m in msbs for a in m['parts']};refs=json.loads((d/'target-entity-events.json').read_text());refset={(x['map'][:12],a)for x in refs for a in x['entities']}
# Exact confirmation from actual map file or cross-tile EMEVD references. Snowfield duo lives in a neighboring MSB, in the actual map initializer and named healthbar.
for k,items in selected.items():
 a=next(x for x in rows if x['encounter']==k); pid=830000+len(plan);cues=[k+'|'+str(c[0])for c in a['cues']];assert len(items)>0 and len(cues)>0
 for mp,evt,actors,rad in items:
  assert all(x in known or (mp,x) in refset for x in actors),(k,actors)
  assert (d/'vanilla-event'/f'{mp}.emevd.dcx').exists(),mp
 plan.append({'encounter':k,'cues':cues,'entity':items[0][2][0],'map':items[0][0]+'.emevd.dcx','original_state':'specific encounter AI engagement monitor (experimental)','base_param':931000,'patches':[],'ai_patches':[{'map':mp+'.emevd.dcx','event':evt,'actors':actors,'radius':rad,'local_event':90000000+pid,'thresholds':([0.67,0.33] if len(cues)==3 else [0.55] if len(cues)==2 else [])}for mp,evt,actors,rad in items],'new_param':pid,'new_state':f'MikeBoss{len(plan)+1:03d}'})
assert len(set(k for a in plan for k in a['cues']))==sum(len(a['cues'])for a in plan)
(d/'custom-full-plan.json').write_text(json.dumps(p,indent=2),encoding='utf-8');print('states',len(plan),'new cues',sum(len(a['cues'])for a in plan),'total',42+sum(len(a['cues'])for a in plan))
