"""Read-only deployment audit. No network, hardware, installs or configuration writes."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess


def compare(source, installed):
    if not installed.is_file():
        return dict(installed=False, matches=False)
    if not source.is_file():
        return dict(installed=True, matches=False)
    return dict(installed=True, matches=hashlib.sha256(source.read_bytes()).digest() == hashlib.sha256(installed.read_bytes()).digest())


def main():
    root = Path(__file__).resolve().parents[1]
    recipes = {'deploy/caddy-pwa.conf': compare(root/'deploy/caddy-pwa.conf', Path('/etc/caddy/astro-pwa.conf'))}
    for name in ['astro-pwa-readonly-api.service', 'astro-pwa-telemetry.service']:
        try:
            result = subprocess.run(['systemctl','--user','show',name,'-p','FragmentPath','--value'], capture_output=True, text=True, timeout=3)
            target = Path(result.stdout.strip()) if result.returncode == 0 and result.stdout.strip() else None
        except (OSError, subprocess.TimeoutExpired):
            target = None
        recipes['deploy/'+name] = compare(root/'deploy'/name, target) if target else dict(installed=False,matches=False)
    modules = {}
    for name in ['dbus','PIL','rawpy','astropy','numpy']:
        try:
            modules[name] = importlib.util.find_spec(name) is not None
        except (ValueError, ImportError):
            modules[name] = False
    print(json.dumps(dict(readOnly=True, recipes=recipes, pythonModules=modules,
                         executables={name:bool(shutil.which(name) or any(
                             (Path(folder)/name).is_file() and os.access(Path(folder)/name, os.X_OK)
                             for folder in ['/usr/bin','/usr/sbin','/bin','/sbin']))
                             for name in ['kstars','indiserver','qdbus6','solve-field','gpsd','caddy']},
                         cleanInstallValidated=False), indent=2))


if __name__ == '__main__':
    main()
