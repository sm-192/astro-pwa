"""Interactive local password entry before switching Pi Wi-Fi. Never log secrets.

Run explicitly in a Windows console, not in automated tests or captured tooling.
The existing NetworkManager profile must have been prepared on the Pi first.
"""
import base64
import getpass
import json
import os
from pathlib import Path
import re
import shlex
import subprocess
import sys

REMOTE = r'''
import dbus,json,subprocess,sys,secrets
try:
    payload=json.loads(sys.stdin.read(8193))
    name=payload['profile'];password=payload['password']
    assert isinstance(name,str) and 0<len(name.encode())<=128
    assert isinstance(password,str) and (8<=len(password.encode())<=63 or len(password)==64 and all(c in '0123456789abcdefABCDEF' for c in password))
    bus=dbus.SystemBus()
    manager=dbus.Interface(bus.get_object('org.freedesktop.NetworkManager','/org/freedesktop/NetworkManager/Settings'),'org.freedesktop.NetworkManager.Settings')
    found=[]
    for path in manager.ListConnections():
        conn=dbus.Interface(bus.get_object('org.freedesktop.NetworkManager',path),'org.freedesktop.NetworkManager.Settings.Connection')
        settings=conn.GetSettings()
        if str(settings.get('connection',{}).get('id',''))==name:found.append((conn,settings))
    assert len(found)==1
    conn,settings=found[0]
    assert settings['connection']['type']=='802-11-wireless'
    previous=subprocess.check_output(['nmcli','-g','GENERAL.CONNECTION','device','show','wlan0'],text=True).strip()
    assert previous and previous!='--'
    security=settings.setdefault('802-11-wireless-security',dbus.Dictionary({},signature='sv'))
    security['key-mgmt']=dbus.String('wpa-psk')
    security['psk']=dbus.String(password)
    security['psk-flags']=dbus.UInt32(0)
    settings['connection']['autoconnect']=dbus.Boolean(False)
    conn.Update(settings)
    del password,payload
    # Activation runs independently of SSH; credentials are already saved.
    worker="""import subprocess,sys
new,old=sys.argv[1:]
try:
 r=subprocess.run(['nmcli','--wait','40','connection','up','id',new],stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=50)
 ok=r.returncode==0
except subprocess.TimeoutExpired:ok=False
if not ok and old!=new:
 subprocess.run(['nmcli','--wait','30','connection','up','id',old],stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=40)
sys.exit(0 if ok else 1)
"""
    unit='astro-pwa-wifi-'+secrets.token_hex(4)
    subprocess.run(['systemd-run','--quiet','--collect','--unit='+unit,'/usr/bin/python3','-c',worker,name,previous],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    print('Senha salva no NetworkManager. Troca de Wi-Fi iniciada; avise o assistente para verificar.')
except Exception:
    print('Nao foi possivel preparar a troca. Nenhuma senha foi exibida. Avise o assistente.')
    sys.exit(1)
'''


def main():
    if sys.platform != 'win32' or not sys.stdin.isatty():
        raise RuntimeError('Abra este programa explicitamente em um console Windows interativo.')
    profile = sys.argv[1] if len(sys.argv) > 1 else 'Redmi'
    if not 0 < len(profile.encode()) <= 128:
        raise RuntimeError('Nome de perfil invalido.')
    ssh = Path(os.environ.get('WINDIR', 'C:/Windows'))/'System32/OpenSSH/ssh.exe'
    if not ssh.is_file():
        raise RuntimeError('Cliente OpenSSH do Windows nao encontrado.')
    args = [str(ssh),'-o','StrictHostKeyChecking=yes','-o','ConnectTimeout=10','Astroberry']
    check = subprocess.run([*args,'hostname; whoami'],capture_output=True,text=True,timeout=15)
    if check.returncode or check.stdout.splitlines() != ['astroberry','astroberry']:
        raise RuntimeError('Pi ainda inacessivel. Nao houve troca de rede.')
    print('Conectar o Pi ao hotspot '+profile+'. O computador permanece no Wi-Fi de casa.')
    print('A senha sera enviada somente por SSH ao NetworkManager, sem arquivo local ou chat.')
    password = getpass.getpass('Senha do hotspot (digitacao oculta): ')
    if not (8 <= len(password.encode()) <= 63 or re.fullmatch(r'[0-9a-fA-F]{64}', password)):
        raise RuntimeError('Senha WPA2 precisa ter 8 a 63 bytes ou 64 digitos hexadecimais.')
    command = 'sudo -n python3 -c '+shlex.quote('import base64;exec(base64.b64decode('+repr(base64.b64encode(REMOTE.encode()).decode())+'))')
    payload = json.dumps(dict(profile=profile,password=password))
    del password
    result = subprocess.run([*args,command],input=payload,text=True,timeout=30)
    del payload
    if result.returncode:
        raise RuntimeError('A preparacao nao terminou. Informe somente a mensagem de erro, nunca a senha.')


if __name__ == '__main__':
    try:
        main()
    except (RuntimeError, subprocess.TimeoutExpired, OSError) as error:
        print(str(error) if isinstance(error, RuntimeError) else 'Falha de comunicacao com o Pi. Nenhuma senha foi exibida.')
    except KeyboardInterrupt:
        print('\nCancelado.')
    finally:
        if sys.stdin.isatty():
            input('Pressione Enter para fechar esta janela...')
