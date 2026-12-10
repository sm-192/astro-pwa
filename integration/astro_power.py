#!/usr/bin/env python3
"""Astroberry power service and IPC diagnostic CLI. Default install is simulated."""
import argparse
import json
import secrets
from power.client import request


def main():
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest='action',required=True)
    service=sub.add_parser('serve');service.add_argument('--config')
    sub.add_parser('status');sub.add_parser('battery')
    system=sub.add_parser('system-prepare');system.add_argument('--confirm',required=True,choices=['SYSTEM-SHUTDOWN'])
    shutdown=sub.add_parser('shutdown');shutdown.add_argument('--confirm',required=True,choices=['DESLIGAR'])
    late=sub.add_parser('late-cut');late.add_argument('target',choices=['poweroff','reboot','halt','kexec']);late.add_argument('--confirm',required=True,choices=['SYSTEM-SHUTDOWN'])
    sim=sub.add_parser('simulate')
    sim.add_argument('--connected',choices=['yes','no']);sim.add_argument('--millivolts',type=int)
    sim.add_argument('--gps-fix',type=int,choices=[0,2,3]);sim.add_argument('--mount',type=int,choices=[0,1,2])
    sim.add_argument('--power',type=int,choices=[0,1,2]);sim.add_argument('--failures',type=int);sim.add_argument('--reset',action='store_true')
    leds=sub.add_parser('indicators');leds.add_argument('--gps-fix',type=int,required=True,choices=[0,2,3]);leds.add_argument('--mount',type=int,required=True,choices=[0,1,2]);leds.add_argument('--confirm',choices=['TESTAR LEDS'],required=True)
    a=p.parse_args()
    if a.action=='serve':
        from power.service import serve
        return serve(a.config)
    if a.action=='late-cut':
        from power.late import late_cut
        print(late_cut(a.target));return
    data={}
    if a.action=='system-prepare':data=dict(confirm=a.confirm)
    if a.action=='shutdown':data=dict(confirm=a.confirm,requestId=secrets.token_hex(16))
    if a.action=='simulate':
        for arg,key in [('millivolts','millivolts'),('gps_fix','gpsFix'),('mount','mount'),('power','power'),('failures','failures')]:
            if getattr(a,arg) is not None:data[key]=getattr(a,arg)
        if a.connected is not None:data['connected']=a.connected=='yes'
        if a.reset:data['reset']=True
    if a.action=='indicators':data=dict(gpsFix=a.gps_fix,mount=a.mount,confirm=a.confirm)
    result=request('status' if a.action=='battery' else a.action,data,timeout=22 if a.action=='system-prepare' else 4)
    print(json.dumps(result.get('battery') if a.action=='battery' else result,indent=2))


if __name__=='__main__':main()
