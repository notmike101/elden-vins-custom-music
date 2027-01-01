from workspace import workspace
import json,pathlib,collections
r=workspace();d=r/'deck-baseline';p=json.loads((d/'custom-vins-plan.json').read_text());plan=p['plan'];rows=json.loads((d/'resolved-route-candidates.json').read_text());all=json.loads((d/'resolved-bgm-healthbars.json').read_text());h=collections.defaultdict(list)
for z in all:
 if z['kind']=='healthbar':h[z['map'],z['entity']].append(z)
# Existing encounter-specific boss healthbar function provides exact engagement and exit boundaries.
selected={
'ancient-dragon-lansseax--altus-plateau':['m60_37_51_00'],
'ancient-dragon-senessax--jagged-peak':['m61_54_39_00'],
'bell-bearing-hunter--church-of-vows':['m60_37_46_00'],
'bell-bearing-hunter--hermit-merchants-shack':['m60_43_53_00'],
'bell-bearing-hunter--isolated-merchants-shack-dragonbarrow':['m60_48_41_00'],
'bell-bearing-hunter--warmasters-shack':['m60_42_38_00'],
'black-blade-kindred--dragonbarrow':['m60_51_43_00'],
'black-blade-kindred--forbidden-lands':['m60_49_52_00'],
'black-knife-assassin--altus-plateau':['m60_40_52_00'],
'black-knight-edredd--fort-of-reprimand':['m61_49_43_00'],
'black-knight-garrew--fog-rift-fort':['m61_47_45_00','m61_47_45_10'],
'borealis-the-freezing-fog--mountaintops-of-the-giants':['m60_54_56_00'],
'crucible-knight-siluria--deeproot-depths':['m12_03_00_00'],
'death-rite-bird--caelid':['m60_49_37_00'],
'death-rite-bird--charos-hidden-grave':['m61_47_39_00'],
'death-rite-bird--consecrated-snowfield':['m60_48_57_00'],
'death-rite-bird--liurnia-of-the-lakes':['m60_36_45_00'],
'death-rite-bird--mountaintops-of-the-giants':['m60_50_57_00'],
'deathbird--capital-outskirts':['m60_44_53_00','m60_44_53_10'],
'deathbird--liurnia-of-the-lakes':['m60_37_42_00'],
'deathbird--stormhill':['m60_42_38_00'],
'deathbird--weeping-peninsula':['m60_44_32_00'],
'decaying-ekzykes--caelid':['m60_48_37_00'],
'demi-human-queen-maggie--hermit-village':['m60_37_53_00'],
'demi-human-queen-marigga--cerulean-coast':['m61_46_40_00'],
'draconic-tree-sentinel--capital-outskirts':['m60_45_52_00','m60_45_52_10'],
'dragonkin-soldier--lake-of-rot':['m12_01_00_00'],
'dragonkin-soldier--siofra-river':['m12_02_00_00'],
'erdtree-avatar--east-liurnia':['m60_38_48_00'],
'erdtree-avatar--minor-erdtree-weeping-peninsula':['m60_43_33_00'],
'erdtree-avatar--west-liurnia':['m60_33_43_00'],
'fallingstar-beast--altus-plateau':['m60_41_50_00'],
'fallingstar-beast--scaduview':['m61_52_48_00'],
'flying-dragon-greyll--dragonbarrow':['m60_52_41_00'],
'ghostflame-dragon--cerulean-coast':['m61_48_38_00'],
'ghostflame-dragon--gravesite-plain':['m61_45_44_00','m61_45_44_10'],
'glintstone-dragon-adula--moonlight-altar':['m60_34_42_00'],
'glintstone-dragon-adula--three-sisters':['m60_34_50_00'],
'glintstone-dragon-smarag--liurnia-of-the-lakes':['m60_34_45_00'],
'godskin-apostle--dominula-windmill-village':['m60_42_55_00'],
'great-wyrm-theodorix--consecrated-snowfield':['m60_50_56_00'],
'jagged-peak-drake--foot-of-the-jagged-peak':['m61_49_41_00'],
'omenkiller--village-of-the-albinaurics':['m60_35_42_00'],
'putrid-avatar--caelid':['m60_47_40_00'],
'putrid-avatar--consecrated-snowfield':['m60_50_57_00'],
'putrid-avatar--minor-erdtree-dragonbarrow':['m60_51_40_00'],
'ralva-the-great-red-bear--scadu-altus':['m61_49_45_00'],
'rugalea-the-great-red-bear--rauh-base':['m61_44_47_00','m61_44_47_10'],
' tibia-mariner--liurnia-of-the-lakes'.strip():['m60_39_44_00'],
' tibia-mariner--summonwater-village'.strip():['m60_45_39_00','m60_45_39_10'],
' tibia-mariner--wyndham-ruins'.strip():['m60_38_52_00'],
'tree-sentinel--limgrave':['m60_42_36_00'],
'ulcerated-tree-spirit--minor-erdtree-mt-gelmir':['m60_37_54_00'],
'wormface--minor-erdtree-altus-plateau':['m60_41_53_00'],
}
# Altus Lansseax has second encounter not using this healthbar function; retain a specific caveat. No unsupported dual fight guessed.
for k,maps in selected.items():
 a=next(x for x in rows if x['encounter']==k);assert not any(x['encounter']==k for x in plan);sites=set()
 for v in a['candidates']:
  if v['map'].split('.')[0] not in maps:continue
  for q in h[v['map'],v['entity']]:
   for t in q['chain']:
    if t['callee']==90005870 and t['map']==v['map'] and t['args'][2]==v['entity']:sites.add((t['map'],t['event'],t['instruction'],t['args'][2],tuple(t['args'])))
 assert sites and {x[0].split('.')[0] for x in sites}==set(maps),(k,sites)
 assert len({x[3]for x in sites})==1,k
 pid=830000+len(plan);plan.append({'encounter':k,'cues':[k+'|'+str(c[0]) for c in a['cues']],'entity':next(iter(sites))[3],'map':sorted(sites)[0][0],'original_state':'field-healthbar transition (experimental)','base_param':931000,'patches':[], 'field_patches':[{'map':x[0],'event':x[1],'instruction':x[2],'entity':x[3],'args':list(x[4]),'local_event':89000000+pid} for x in sorted(sites)],'new_param':pid,'new_state':f'MikeBoss{len(plan)+1:03d}'})
assert len({(q['map'],q['event'],q['instruction'])for a in plan for q in a.get('field_patches',[])})==sum(len(a.get('field_patches',[])) for a in plan)
(d/'custom-field-plan.json').write_text(json.dumps(p,indent=2),encoding='utf-8'); print('field states',len(selected),'total states',len(plan),'cues',sum(len(a['cues']) for a in plan))
