from workspace import workspace
import pathlib,json,collections
r=workspace();d=r/'deck-baseline'
j=json.loads((d/'location-verified-candidate-plan.json').read_text())
res=[];hold=[]
for a in j['candidates']:
 sites=set()
 for call in a['calls']:
  if call['kind']!='boss-music' or not call.get('param_state') or call.get('param',0)<=0:continue
  for z in call['chain']:
   if z['map']==a['map'] and z['callee'] in (9005822,9005823,9005824) and len(z['args'])>=4 and z['args'][2]==a['entity'] and z['args'][3]==call['param']:
    sites.add((z['map'],z['event'],z['instruction'],z['callee'],call['param'],call['param_state']))
 if not sites:hold.append((a['encounter'],'no verified nonzero direct common callsite'));continue
 if len(set(z[-1] for z in sites))>1:hold.append((a['encounter'],'multiple states',sorted(sites)));continue
 res.append({'encounter':a['encounter'],'cues':a['cues'],'entity':a['entity'],'map':a['map'],'original_state':next(iter(sites))[-1],'patches':[{'map':z[0],'event':z[1],'instruction':z[2],'template':z[3],'old_param':z[4],'offset':12} for z in sorted(sites)]})
# Do not silently override duplicate callsites.
counts=collections.Counter((x['map'],x['event'],x['instruction']) for a in res for x in a['patches'])
ok=[]
for a in res:
 if any(counts[x['map'],x['event'],x['instruction']]>1 for x in a['patches']):hold.append((a['encounter'],'duplicate patchsite'))
 else:ok.append(a)
for i,a in enumerate(ok):
 a['new_param']=830000+i
 a['new_state']=f'MikeBoss{i+1:03d}'
(d/'custom-common-plan.json').write_text(json.dumps({'plan':ok,'hold':hold},indent=2),encoding='utf-8')
print('verified common routed encounters',len(ok),'cues',sum(len(a['cues'])for a in ok),'patchsites',sum(len(a['patches'])for a in ok),'held',len(hold))
print(collections.Counter(len(a['cues']) for a in ok))
print('\n'.join(str(x) for x in hold[:16]))
