from workspace import workspace
import pathlib,json,struct,collections
r=workspace();d=r/'deck-baseline'
events=json.loads((d/'all-bgm-init-healthbars.json').read_text())
meta=json.loads((d/'effective-bgm-events.json').read_text())
names=meta['npcText'];params={x['id']:x for x in meta['paramsBySource']['vins']}
by={(x['map'],x['eventId']):x for x in events}
seen=set(); resolved=[]; unresolved=[]
def words(a):
 return list(struct.unpack('<'+'I'*(len(a)//4),a[:len(a)//4*4]))
def resolve(i,par):
 a=bytearray.fromhex(i['args'])
 for p in i['param']:
  s,t,n=p['source'],p['target'],p['length']
  if s+n>len(par) or t+n>len(a):return None
  a[t:t+n]=par[s:s+n]
 return bytes(a)
def iterate(context,source,event,par,chain):
 if len(chain)>12:return
 sig=(context,source,event,par)
 if sig in seen:return
 seen.add(sig)
 e=by.get((source,event))
 if not e:return
 for i in e['instructions']:
  a=resolve(i,par)
  if a is None:continue
  w=words(a)
  if i['bank']==2000 and i['id'] in (0,6):
   if len(w)<2:continue
   source2='common_func.emevd.dcx' if i['id']==6 else source
   if (source2,w[1]) in by:
    iterate(context,source2,w[1],a[8:],chain+[{'map':source,'event':event,'instruction':i['index'],'callee':w[1],'args':w}])
   continue
  rec={'map':context,'source':source,'event':event,'instruction':i['index'],'chain':chain,'args':w}
  if i['bank']==2003 and i['id']==11 and len(w)>=4:
   rec.update(kind='healthbar',entity=w[1],nameId=w[3],name=names.get(str(w[3])))
  elif i['bank']==2010 and i['id']==10 and len(w)>=2:
   rec.update(kind='boss-music',param=w[0],state=struct.unpack_from('<i',a,4)[0],param_state=params.get(w[0],{}).get('state'))
   # Actual common music templates pass entity as parameter 0.
   if source=='common_func.emevd.dcx' and len(par)>=4:rec['entity']=struct.unpack_from('<I',par,0)[0]
  elif i['bank']==2010 and i['id']==12 and len(w)>=2:
   rec.update(kind='field-heatup',threat=w[0],active=w[1])
   if source=='common_func.emevd.dcx' and len(par)>=4:rec['entity']=struct.unpack_from('<I',par,0)[0]
  else:continue
  resolved.append(rec)
# Each localized event can trigger on its own; resolve parameterless direct instructions and calls.
for e in events:
 if e['map']=='common_func.emevd.dcx':continue
 iterate(e['map'],e['map'],e['eventId'],b'',[])
(d/'resolved-bgm-healthbars.json').write_text(json.dumps(resolved,indent=2),encoding='utf-8')
counts=collections.Counter(x['kind'] for x in resolved)
print('resolved',counts)
unique={(x['map'],x['entity'],x['name']) for x in resolved if x['kind']=='healthbar' and x['name']}
print('named encounters',len(unique),'unique names',len(set(z[2] for z in unique)))
print('named music entities',len({(x['map'],x.get('entity')) for x in resolved if x['kind']=='boss-music' and x.get('entity')}))
