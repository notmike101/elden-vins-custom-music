from workspace import workspace
import json,re,pathlib,collections,csv
r=workspace();d=r/'deck-baseline'
x=json.loads((d/'resolved-bgm-healthbars.json').read_text())
m=json.loads((r/'manifest.json').read_text())
maps=dict(line.strip().split(' ',1) for line in (r/'tools/er-common.MapName.txt').read_text(encoding='utf-8-sig').splitlines() if ' ' in line.strip())
def slug(x):return re.sub(r'[^a-z0-9]+','-',x.lower()).strip('-')
catalog={v['cue_key']:v for v in csv.DictReader((pathlib.Path(__file__).resolve().parents[2]/'profiles/vins-1.9.1/cues.csv').open(encoding='utf-8-sig'))}
cues=collections.defaultdict(list)
for v in m['media']:
 for k in v['cue_keys']:
  k=k.strip();name,phase=k.rsplit('|',1)
  if '--' in name:boss,loc=name.split('--',1)
  else:
   parts=catalog[k]['encounter'].split(' / ');boss=slug(' / '.join(parts[:-2]));loc=slug(parts[-2])
  cues[name].append((int(phase),v['song'],boss,loc))
h=collections.defaultdict(list); route=collections.defaultdict(list)
for v in x:
 if v['kind']=='healthbar' and v['name']:
  k=(v['map'],v['entity'],v['name'])
  if k not in h[slug(v['name'])]:h[slug(v['name'])].append(k)
 if v['kind'] in ('boss-music','field-heatup') and v.get('entity'):
  k=(v['map'],v['entity'])
  route[k].append(v)
rows=[]
for k,cs in sorted(cues.items()):
 boss,loc=cs[0][2:]
 hits=h[boss]
 type_='exact'
 if not hits:
  type_='partial'
  hits=[a for name,v in h.items() if len(name)>5 and (boss.startswith(name+'-') or name.startswith(boss+'-')) for a in v]
 candidates=[]
 for mp,e,n in hits:
  locname=maps.get(mp.split('.')[0],'')
  z=route[mp,e]
  # Group actual resolved state and origin callsite, not only name.
  zuniq={(q['kind'],q.get('param'),q.get('param_state'),q.get('threat')) for q in z}
  candidates.append({'map':mp,'location':locname,'entity':e,'label':n,'location_match':slug(locname)==loc,'match':type_,'routes':[list(y) for y in sorted(zuniq,key=str)],'calls':z})
 rows.append({'encounter':k,'cues':sorted(cs),'candidates':candidates})
(d/'resolved-route-candidates.json').write_text(json.dumps(rows,indent=2),encoding='utf-8')
print('encounters',len(rows),'cues',sum(len(v['cues']) for v in rows),'named',sum(bool(v['candidates']) for v in rows),'exact unique',sum(len(v['candidates'])==1 and v['candidates'][0]['match']=='exact' for v in rows),'exact loc',sum(sum(z['location_match'] for z in v['candidates'])==1 for v in rows),'routed',sum(any(z['routes'] for z in v['candidates']) for v in rows))
for v in rows:
 if len(v['candidates'])==1 and v['candidates'][0]['match']=='exact':
  z=v['candidates'][0]
  if z['routes']:print(v['encounter'],'->',z['map'],z['location'],z['entity'],z['routes'])
