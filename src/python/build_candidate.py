"""Build and verify an isolated soundtrack candidate from local WEMs and decoded bank."""
from __future__ import annotations
import argparse, hashlib, json, math, shutil, subprocess, sys
from pathlib import Path

from workspace import workspace
from bank_sizes import patch_bank_sizes
from bank_levels import compensate_track_volumes, hierarchy
from patch_exploration import patch_bank, verify_readback


def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def read(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def write(path, data):
    with path.open('x', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def inside(root, relative):
    path = (root / relative).resolve()
    if not path.is_relative_to(root.resolve()):
        raise ValueError('Unsafe relative path')
    return path


def checked_file(path, size, digest):
    if not path.is_file() or path.stat().st_size != size or sha(path) != digest:
        raise ValueError(f'Source size or digest mismatch: {path.name}')


def files(package):
    return [{'path':p.relative_to(package).as_posix(),'bytes':p.stat().st_size,'sha256':sha(p)}
            for p in sorted(package.rglob('*')) if p.is_file()]


def index(bank):
    return {o['id']['Hash']:o for section in bank['sections']
            for o in section['body'].get('HIRC',{}).get('objects',[]) if 'Hash'in o['id']}


def verify_normalized(bank, overlay, targets):
    idx=index(bank)
    sizes={row['source_id']:row['bytes'] for row in overlay}
    refs={sid:0 for sid in sizes}
    for obj in idx.values():
        track=obj['body'].get('MusicTrack')
        if not track: continue
        for source in track['sources']:
            inf=source['media_information'];sid=inf['source_id']
            if sid not in targets: continue
            if sid in sizes:
                assert inf['in_memory_media_size']==sizes[sid], (sid,inf)
                refs[sid]+=1
            gain=sum(i['volume_db'] for i in hierarchy(obj,idx))
            assert math.isclose(gain,targets[sid],abs_tol=1e-6),(sid,gain)
    assert all(refs.values()), 'Missing original normalized source references'
    return sum(refs.values())


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--base-package',required=True,type=Path)
    p.add_argument('--output',required=True,type=Path)
    p.add_argument('--normalization-dir',required=True,type=Path)
    p.add_argument('--packer',required=True,type=Path)
    p.add_argument('--exploration-manifest',type=Path)
    p.add_argument('--exploration-media-dir',type=Path)
    p.add_argument('--field-events',type=Path,help='Optional verified event overlay produced by the field-fix command')
    p.add_argument('--archive-keys',nargs='*',default=[],type=Path)
    args=p.parse_args()
    if args.output.exists(): raise FileExistsError(args.output)
    if bool(args.exploration_manifest)!=bool(args.exploration_media_dir): p.error('Exploration manifest and media dir must be supplied together')
    base=args.base_package.resolve(strict=True)
    if not (base/'sd/cs_smain.bnk').is_file(): raise ValueError('Source package missing bank')
    out=workspace(args.output)
    normal=args.normalization_dir.resolve(strict=True)
    sources=[base,normal]+([args.field_events.resolve(strict=True)] if args.field_events else [])+([args.exploration_media_dir.resolve(strict=True)] if args.exploration_media_dir else [])
    if any(out.is_relative_to(x) or x.is_relative_to(out) for x in sources):
        raise ValueError('Output must be separate from inputs')
    package=out/'package';shutil.copytree(base,package)
    before={r['path']:r for r in files(base)}
    field_paths=set()
    if args.field_events:
        for source in sorted(args.field_events.glob('*.emevd.dcx')):
            relative='event/'+source.name
            dest=inside(package,relative)
            if not dest.is_file():raise ValueError('Unexpected map in field event overlay')
            shutil.copyfile(source,dest)
            checked_file(dest,source.stat().st_size,sha(source))
            field_paths.add(relative)
        if not field_paths:raise ValueError('Empty field event overlay')
    overlay=read(normal/'package-overlay.json')
    for row in overlay:
        source=inside(normal/'overlay',row['path']); dest=inside(package,row['path'])
        checked_file(dest,row['previous_bytes'],row['previous_sha256'])
        checked_file(source,row['bytes'],row['sha256'])
        shutil.copyfile(source,dest)
    original=out/'original.bnk';shutil.copyfile(package/'sd/cs_smain.bnk',original)
    subprocess.run([str(args.packer),str(original)],check=True,capture_output=True)
    work=out/'bank-work';shutil.copytree(out/'original',work)
    data=read(work/'soundbank.json');size_report=patch_bank_sizes(data,overlay)
    targets={r['source_id']:-2.5 for r in overlay};report=None
    if args.exploration_manifest:
        import re
        m=read(args.exploration_manifest);assert not m.get('errors');media=m['media'];root=args.exploration_media_dir.resolve(strict=True)
        for row in media:checked_file(inside(root,row['wem']),row['wem_bytes'],row['wem_sha256'])
        reserved=set()
        for path in args.archive_keys:reserved.update(int(n) for n in re.findall(r'[/\\](\d+)\.wem',path.read_text(encoding='utf-8-sig'),re.I))
        data,report=patch_bank(data,media,reserved)
        for row in report['media']:
            sid=row['source_id'];targets[sid]=-4.;path=str(sid);dest=package/'sd/wem'/path[:2]/(path+'.wem')
            if dest.exists(): raise ValueError('Exploration WEM collision')
            dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(inside(root,row['wem']),dest)
            checked_file(dest,row['wem_bytes'],row['wem_sha256'])
        write(out/'exploration-report.json',report)
    volume_report=compensate_track_volumes(data,targets)
    write(out/'volume-report.json',volume_report)
    (work/'soundbank.json').write_text(json.dumps(data,ensure_ascii=False),encoding='utf-8')
    subprocess.run([str(args.packer),str(work)],check=True,capture_output=True)
    shutil.copyfile(out/'bank-work.created.bnk',package/'sd/cs_smain.bnk')
    bank_copy=out/'verification.bnk';shutil.copyfile(package/'sd/cs_smain.bnk',bank_copy)
    subprocess.run([str(args.packer),str(bank_copy)],check=True,capture_output=True)
    actual=read(out/'verification/soundbank.json')
    # HIRC serialized length is derived by the packer. Only the exact normalized
    # track leaves whose Volume list changed may acquire a different derived size.
    aidx=index(actual);eidx=index(data)
    for row in volume_report['references']:
        if row['changed']:
            eidx[row['track_id']]['size']=aidx[row['track_id']]['size']
    verify_readback(data,actual,report or {'new_ids': [], 'gates': []})
    assert {p.name:sha(p) for p in (out/'original').glob('*.wem')} == {p.name:sha(p) for p in (out/'verification').glob('*.wem')}
    nrefs=verify_normalized(actual,overlay,targets)
    after=files(package);idx={r['path']:r for r in after};allowed={r['path']for r in overlay}|{'sd/cs_smain.bnk'}|field_paths
    assert all(idx[k]==v for k,v in before.items() if k not in allowed)
    for row in overlay:checked_file(inside(package,row['path']),row['bytes'],row['sha256'])
    write(out/'package-manifest.json',after)
    print(json.dumps({'package':str(package),'files':len(after),'bytes':sum(x['bytes'] for x in after),'field_event_files':len(field_paths),'normalized_sources':len(overlay),'normalized_references':nrefs,'exploration_sources':len(report['media']) if report else 0,'bank_sha256':sha(package/'sd/cs_smain.bnk')},indent=2))

if __name__=='__main__':main()
