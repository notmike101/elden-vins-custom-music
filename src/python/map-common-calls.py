from workspace import workspace
import pathlib,json,struct,collections
r=workspace()
j=json.loads((r/'deck-baseline/effective-bgm-events.json').read_text())
p={x['id']:x for x in j['paramsBySource']['vins']}
common={9005822,9005823,9005824,90005872,90005885}
rows=[]
for e in j['events']:
 for i in e['instructions']:
  if i['bank']!=2000 or i['id'] not in (0,6):continue
  d=bytes.fromhex(i['args'])
  if len(d)<16:continue
  f=struct.unpack_from('<I',d,4)[0]
  if f not in common:continue
  x=struct.unpack_from('<I',d,12)[0]
  rows.append({'map':e['map'],'event':e['eventId'],'instruction':i['index'],'template':f,'param':x,'state':p.get(x,{}).get('state'),'label':p.get(x,{}).get('name'),'args':list(struct.unpack('<'+'I'*(len(d)//4),d[:len(d)//4*4]))})
out=r/'deck-baseline/common-boss-calls.json'
out.write_text(json.dumps(rows,indent=2),encoding='utf-8')
print('calls',len(rows),'param ids',len(set(x['param'] for x in rows)),'known',sum(x['state'] is not None for x in rows))
print('\n'.join(f"{x['map']} {x['template']} {x['param']} {x['state']} {x['label']} {x['args']}" for x in rows[:20]))
