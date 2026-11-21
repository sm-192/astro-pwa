"""Publish a fully verified regional DSS package; no service/hardware changes."""
from pathlib import Path
import argparse, datetime, hashlib, importlib.util, json, re, shutil


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stage', type=Path, required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    spec = importlib.util.spec_from_file_location('dss', root/'tools/build-dss-regions.py')
    dss = importlib.util.module_from_spec(spec); spec.loader.exec_module(dss)
    stage = args.stage.resolve(); manifest = dss.verify(stage)
    marker = json.loads((stage/'READY.json').read_text())
    assert marker['complete'] is True and marker['tiles'] == len(manifest['files'])
    dest = root/'frontend/vendor/stellarium/skydata/surveys/dss'
    assert (dest/'Norder3').is_dir() and (dest/'properties.upstream.txt').is_file()
    # Refuse to overwrite any different existing texture.
    for row in manifest['files']:
        p = dest/row['path']
        if p.exists():
            assert hashlib.sha256(p.read_bytes()).hexdigest() == row['sha256'], p
    backup = root/'backups'/('dss-publication-'+datetime.datetime.now().strftime('%Y%m%d-%H%M%S'))
    backup.mkdir(parents=True)
    for name in ['properties', 'regions.json', 'REGIONS-READY.json']:
        p = dest/name
        if p.exists():
            shutil.copy2(p, backup/name)
            assert p.read_bytes() == (backup/name).read_bytes()
    print('BACKUP VERIFIED', backup, flush=True)
    for row in manifest['files']:
        p = dest/row['path']; p.parent.mkdir(parents=True, exist_ok=True)
        if not p.exists():
            temp = p.with_suffix('.partial'); shutil.copy2(stage/row['path'], temp)
            assert hashlib.sha256(temp.read_bytes()).hexdigest() == row['sha256']
            temp.replace(p)
    for name, data in [('regions.json', (stage/'manifest.json').read_bytes()),
                       ('REGIONS-READY.json', (stage/'READY.json').read_bytes())]:
        temp = dest/(name+'.partial'); temp.write_bytes(data); temp.replace(dest/name)
    # Activate deeper levels last; missing regional tiles use native parent fallback.
    text = (dest/'properties').read_text()
    text = re.sub(r'^hips_order\s*=.*$', 'hips_order = 7', text, flags=re.M)
    temp = dest/'properties.partial'; temp.write_text(text, encoding='utf-8'); temp.replace(dest/'properties')
    print('PUBLISHED', len(manifest['files']), 'verified regional textures; base level 3 preserved')


if __name__ == '__main__':
    main()
