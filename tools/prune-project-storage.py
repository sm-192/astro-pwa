"""Remove verified redundant project copies only. Dry-run unless --apply.

Never touches captures, published data, source caches, archives or unique files.
All deletions are recorded privately under run/maintenance for audit/recovery.
"""
from pathlib import Path
from datetime import datetime,timezone
import argparse,hashlib,json,os,re,stat,subprocess,shutil

ROOT=Path(__file__).resolve().parents[1]


def digest(path):
    h=hashlib.sha256()
    with path.open('rb') as source:
        for block in iter(lambda:source.read(1024*1024),b''):h.update(block)
    return h.hexdigest()


def regular(path):
    return stat.S_ISREG(path.lstat().st_mode) and not path.is_symlink()


def contained(path,parent):
    return path.resolve().is_relative_to(parent.resolve()) and not path.is_symlink()


def git(*args):
    return subprocess.run(['git',*args],cwd=ROOT,check=True,capture_output=True).stdout


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--apply',action='store_true');args=parser.parse_args()
    assert ROOT==Path.home()/'astro-pwa','Run only from the Pi project'
    head=git('rev-parse','HEAD').decode().strip()
    assert git('rev-parse','origin/feature/gaia16-offline').decode().strip()==head
    remote=git('ls-remote','origin','refs/heads/feature/gaia16-offline').decode().split()[0]
    assert remote==head,'Current code must be preserved remotely first'
    objects={line.split()[0] for line in git('rev-list','--objects','HEAD').decode().splitlines()}
    def backup_date(path):
        stamp=re.search(r'(20\d{6})(?:-(\d{6}))?',path.name)
        return stamp[1]+(stamp[2] or '000000') if stamp else ''
    recent=sorted((p for p in (ROOT/'backups').iterdir() if p.is_dir() and not p.is_symlink()),key=backup_date,reverse=True)
    protected={p.name for p in recent[:3]}
    plan=[];skipped=0
    for path in (ROOT/'backups').rglob('*'):
        if not regular(path) or not contained(path,ROOT/'backups'):continue
        if path.relative_to(ROOT/'backups').parts[0] in protected:continue
        if path.stat().st_size>64*1024*1024 or path.name in ['VERIFICADO.json','manifest.json'] or path.name.endswith(('.tar.gz','.zip','.tgz')):continue
        data=path.read_bytes();oid=hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()
        if oid in objects:
            # Verify actual recovery bytes, not only an object ID's existence.
            if git('cat-file','blob',oid)!=data:raise RuntimeError('Git blob mismatch')
            plan.append(dict(path=str(path),bytes=len(data),sha256=hashlib.sha256(data).hexdigest(),gitBlob=oid))
        else:skipped+=1
    pairs=[(Path.home()/'astro-catalog-build-20261118/frontend/vendor/stellarium/skydata/gaia16',ROOT/'frontend/vendor/stellarium/skydata/gaia16')]
    pairs += [(Path.home()/'astro-dss-build-20261120'/('Norder'+str(n)),ROOT/'frontend/vendor/stellarium/skydata/surveys/dss'/('Norder'+str(n))) for n in range(4,8)]
    for source,destination in pairs:
        if not source.exists():continue
        assert contained(source,Path.home()) and source!=destination and not source.is_symlink()
        for path in source.rglob('*'):
            if not regular(path) or not contained(path,source):continue
            live=destination/path.relative_to(source)
            if live.is_file() and regular(live) and contained(live,ROOT/'frontend') and path.stat().st_size==live.stat().st_size:
                sha=digest(path)
                if sha==digest(live):
                    plan.append(dict(path=str(path),bytes=path.stat().st_size,sha256=sha,liveCopy=str(live)));continue
            skipped+=1
    stamp=datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')
    output=ROOT/'run/maintenance'/('cleanup-'+stamp+'.json');output.parent.mkdir(parents=True,exist_ok=True)
    report=dict(head=head,apply=args.apply,files=plan,uniqueOrChangedPreserved=skipped,removedBytes=0,removedFiles=0)
    output.write_text(json.dumps(report,indent=2));before=shutil.disk_usage(ROOT).free
    print('PLAN',len(plan),'verified redundant files;',round(sum(p['bytes'] for p in plan)/1048576,2),'MiB',flush=True)
    if args.apply:
        for entry in plan:
            path=Path(entry['path'])
            assert regular(path) and digest(path)==entry['sha256'],'Source changed; stopping'
            if 'liveCopy' in entry:assert digest(Path(entry['liveCopy']))==entry['sha256'],'Live copy changed; stopping'
            else:assert hashlib.sha256(git('cat-file','blob',entry['gitBlob'])).hexdigest()==entry['sha256']
            # Unlink only this verified regular file, never recursive directory deletion.
            path.unlink();report['removedBytes']+=entry['bytes'];report['removedFiles']+=1
        report['freeSpaceIncreaseBytes']=shutil.disk_usage(ROOT).free-before
        output.write_text(json.dumps(report,indent=2))
    print('RESULT',report['removedFiles'],'files removed;',round(report['removedBytes']/1048576,2),'MiB logical',flush=True)
    print('REPORT',output,flush=True)


if __name__=='__main__':main()
