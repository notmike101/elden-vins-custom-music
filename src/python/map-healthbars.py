from workspace import workspace
import json,struct,pathlib,collections
r=workspace()
j=json.loads((r/'deck-baseline/effective-bgm-events.json').read_text())
p={x['id']:x for x in j['paramsBySource']['vins']}; names=j['npcText']
def words(h):return list(struct.unpack('<'+'I'*(len(h)//8),bytes.fromhex(h)[:len(h)//8*4]))
labels=[]
for e in j['events']:
 for i in e['instructions']:
  if i['bank']==2003 and i['id']==11:
   w=words(i['args'])
   if len(w)<4:continue
   labels.append({'map':e['map'],'event':e['eventId'],'instruction':i['index'],'flag':w[0],'entity':w[1],'slot':w[2],'nameId':w[3],'name':names.get(str(w[3])),'parameterized':i['param']})
(r/'deck-baseline/boss-healthbars.json').write_text(json.dumps(labels,indent=2),encoding='utf-8')
print('healthbar calls',len(labels),'concrete names',sum(x['name'] is not None for x in labels),'unique name/map/entity',len(set((x['map'],x['entity'],x['name']) for x in labels if x['name'])))
print('\n'.join(f"{x['map']} {x['entity']} {x['nameId']} {x['name']}" for x in labels if x['map']=='m10_00_00_00.emevd.dcx'))
