from workspace import workspace
import json,pathlib,re,collections
r=workspace();d=r/'deck-baseline'
rows=json.loads((d/'resolved-route-candidates.json').read_text())
major=json.loads((d/'major-state-plan.json').read_text())
already={k for x in major['plan'] for k in x['cues']}
def slug(x):return re.sub(r'[^a-z0-9]+','-',x.lower()).strip('-')
def locmatch(x,loc):
 ml=slug(x['location'])
 if not loc or not ml:return False
 return ml==loc or ('-'+loc+'-') in ('-'+ml+'-')
result=[];pending=[]
for row in rows:
 cue_keys=[row['encounter']+'|'+str(c[0]) for c in row['cues']]
 if all(k in already for k in cue_keys):continue
 boss,loc=row['cues'][0][-2:]
 locs=[x for x in row['candidates'] if locmatch(x,loc) and x['routes']]
 exact=[x for x in locs if x['match']=='exact']
 hits=exact or locs
 # Require a single exact map/entity or a combined group of same named route.
 if len(hits)!=1:
  pending.append({'encounter':row['encounter'],'cues':cue_keys,'reason':'no unique location/entity match','candidates':[(x['map'],x['entity'],x['label'],x['location'],x['routes']) for x in row['candidates']]});continue
 x=hits[0]
 result.append({'encounter':row['encounter'],'cues':cue_keys,'entity':x['entity'],'map':x['map'],'name':x['label'],'location':x['location'],'routes':x['routes'],'calls':x['calls']})
# Any same entity mapped to different cues gets quarantined.
counts=collections.Counter((x['map'],x['entity']) for x in result)
ok=[]
for x in result:
 if counts[x['map'],x['entity']]>1: pending.append({'encounter':x['encounter'],'cues':x['cues'],'reason':'same entity assigned multiple encounter groups','candidates':[(x['map'],x['entity'],x['name'],x['location'],x['routes'])]})
 else:ok.append(x)
d.joinpath('location-verified-candidate-plan.json').write_text(json.dumps({'candidates':ok,'pending':pending},indent=2),encoding='utf-8')
print('verified location candidates',len(ok),'cues',sum(len(x['cues']) for x in ok),'unresolved encounters',len(pending),'cues',sum(len(x['cues']) for x in pending))
print(collections.Counter(tuple(sorted({r[0] for r in x['routes']})) for x in ok))
