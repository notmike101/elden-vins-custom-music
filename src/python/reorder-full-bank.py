from workspace import workspace
import pathlib,json,shutil,subprocess,hashlib
r=workspace();source=r/'custom-full-candidate';d=r/'reordered-bank';d.mkdir();work=d/'bank-work';shutil.copytree(source/'bank-readback',work);p=work/'soundbank.json';bank=json.loads(p.read_text());section=bank['sections'][1]['body']['HIRC'];o=section['objects']; routes=json.loads((source/'custom-route-manifest.json').read_text())['routes']; newids={a['switch_id']for a in routes}|{i for a in routes for q in a['tracks']for i in q['nodes']};ix={x['id'].get('Hash'):x for x in o if 'Hash'in x['id']}
new=[]
for a in routes:
 for q in a['tracks']:
  for i in reversed(q['nodes']):new.append(ix[i])
 new.append(ix[a['switch_id']])
assert len(new)==len(newids);old=[x for x in o if x['id'].get('Hash')not in newids];pos=next(i for i,x in enumerate(old) if x['id'].get('Hash')==1001573296);section['objects']=old[:pos]+new+old[pos:];assert len(section['objects'])==len(o);p.write_text(json.dumps(bank,ensure_ascii=False),encoding='utf-8');packer=r/'tools/yonder-source/external/rewwise/bnk2json.exe';subprocess.run([str(packer),str(work)],check=True,capture_output=True);out=d/'cs_smain.bnk';shutil.copyfile(d/'bank-work.created.bnk',out);subprocess.run([str(packer),str(out)],check=True,capture_output=True);reb=json.loads((d/'cs_smain/soundbank.json').read_text());a={x['id'].get('Hash'):x for x in reb['sections'][1]['body']['HIRC']['objects']if 'Hash'in x['id']};assert set(a)==set(ix);print('new child-first objects',len(new),'bank bytes',out.stat().st_size,'sha256',hashlib.sha256(out.read_bytes()).hexdigest())
