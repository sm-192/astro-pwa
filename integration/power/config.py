import json
import math
from pathlib import Path

CONFIG_PATH=Path('/etc/astro-power/config.json')
RUNTIME=Path('/run/astro-power')
DEFAULTS=dict(mode='simulation',bus=1,address=8,poll_seconds=1.0,reconnect_seconds=3.0,
              stale_seconds=5.0,chemistry='3S Li-ion/LiPo',cells=3,capacity_mah=None,
              warning_mv=10500,critical_mv=9900,firmware_low_mv=9600,firmware_low_seconds=10,
              real_shutdown=False,board_enabled=True,host_shutdown_mv=None,application_uid=1000,mount_device='LX200 OnStep',
              prepare_url='http://127.0.0.1:8767/pwa/bridge/power/prepare',
              curve=[[3.0,0],[3.3,5],[3.5,10],[3.65,20],[3.7,30],[3.75,40],
                     [3.8,50],[3.85,60],[3.9,70],[4.0,80],[4.1,90],[4.2,100]])


def load_config(path=CONFIG_PATH):
    value=json.loads(Path(path).read_text())
    if not isinstance(value,dict) or set(value)-set(DEFAULTS):raise ValueError('invalid-power-config')
    c=dict(DEFAULTS,**value)
    if c['mode'] not in ['real','simulation'] or type(c['real_shutdown']) is not bool:raise ValueError('invalid-mode')
    if type(c['board_enabled']) is not bool:raise ValueError('invalid-board-enabled')
    if c['host_shutdown_mv'] is not None and (type(c['host_shutdown_mv']) is not int or not 6000<=c['host_shutdown_mv']<=9600):raise ValueError('invalid-host-shutdown-mv')
    for k,lo,hi in [('bus',0,255),('address',3,119),('application_uid',1,1000000),('cells',3,3)]:
        if type(c[k]) is not int or not lo<=c[k]<=hi:raise ValueError('invalid-'+k)
    for k,lo,hi in [('poll_seconds',.2,60),('reconnect_seconds',.5,120),('stale_seconds',1,300),
                    ('warning_mv',9000,12600),('critical_mv',9000,12600)]:
        if type(c[k]) not in [int,float] or not math.isfinite(c[k]) or not lo<=c[k]<=hi:raise ValueError('invalid-'+k)
    if c['critical_mv']>c['warning_mv'] or c['stale_seconds']<2*c['poll_seconds']:raise ValueError('invalid-thresholds')
    if c['firmware_low_mv']!=9600 or c['firmware_low_seconds']!=10:raise ValueError('firmware-V04-threshold-is-fixed')
    if not isinstance(c['mount_device'],str) or not 1<=len(c['mount_device'])<=96 or any(ord(x)<32 for x in c['mount_device']):raise ValueError('invalid-mount')
    if c['prepare_url']!=DEFAULTS['prepare_url']:raise ValueError('fixed-local-prepare-endpoint')
    curve=c['curve']
    if not isinstance(curve,list) or not 2<=len(curve)<=64:raise ValueError('invalid-curve')
    prior=(0,-1)
    for point in curve:
        if not isinstance(point,list) or len(point)!=2 or any(type(x) not in [int,float] or not math.isfinite(x) for x in point):raise ValueError('invalid-curve')
        if not 2.5<=point[0]<=4.3 or not 0<=point[1]<=100 or not point[0]>prior[0] or point[1]<prior[1]:raise ValueError('invalid-curve')
        prior=point
    if curve[0][1]!=0 or curve[-1][1]!=100:raise ValueError('curve-endpoints-required')
    if c['capacity_mah'] is not None and (type(c['capacity_mah']) not in [int,float] or not 0<c['capacity_mah']<1000000):raise ValueError('invalid-capacity')
    return c


def battery(mv,c):
    cell=mv/1000/c['cells'];curve=c['curve']
    percent=0 if cell<=curve[0][0] else 100
    for (v0,p0),(v1,p1) in zip(curve,curve[1:]):
        if v0<=cell<=v1:percent=p0+(p1-p0)*(cell-v0)/(v1-v0);break
    return dict(voltage=mv/1000,millivolts=mv,averageCellVoltage=cell,cells=c['cells'],
                percent=round(percent,1),estimated=True,estimateMethod='voltage-curve-under-load',
                individualCellsMeasured=False,chemistry=c['chemistry'],
                state='critical' if mv<=c['critical_mv'] else 'low' if mv<=c['warning_mv'] else 'normal')
