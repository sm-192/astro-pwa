"""Server-side exposure->file->solve workflow with a fake camera only."""
from pathlib import Path
import sys,time,threading
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'integration'))
from capture_files import CaptureFiles
from plate_alignment import PlateAlignment
from polar_alignment import SOLVER_SLOT


class Camera:
    def __init__(self,mode='complete'):
        self.calls=[];self.run=None;self.mode=mode
    def command(self,action,body):
        self.calls.append((action,body))
        if action=='start':self.run=dict(id='owned-run');return dict(id='owned-run')
        if action=='abort':assert self.run['id']=='owned-run';self.run['finished']=True
    def snapshot(self):
        if self.mode=='replaced':return dict(run=dict(id='external'),error=None)
        if self.mode=='waiting':return dict(run=dict(id='owned-run',state='Running'),error=None)
        return dict(run=dict(id='owned-run',state='Complete',latestImage='target/light/0001.fits'),error=None)


def wait(job):
    for _ in range(300):
        if job.snapshot()['state']!='solving':return
        time.sleep(.01)
    raise AssertionError('worker timeout')


body=dict(requestId='workflow-test-request-001',fov=10,target=None,toleranceArcsec=30,
          settings=dict(camera='Test camera',quantity=99,frameType='DARK',encoding='Native',exposure=2))
camera=Camera();job=PlateAlignment(CaptureFiles(Path('/no-real-images')),camera=camera)
paths=[]
def solve(path,fov,cancel):paths.append(path);return dict(raDegrees=10,decDegrees=20)
job.solve_reserved=solve
original=dict(body['settings']);accepted=job.command('capture',body);assert job.command('capture',body)==accepted
wait(job);assert job.snapshot()['state']=='complete'
assert paths==['target/light/0001.fits'] and len(camera.calls)==1
settings=camera.calls[0][1]['settings'];assert settings['quantity']==1 and settings['frameType']=='LIGHT' and settings['encoding']=='FITS'
assert body['settings']==original,'Input/session configuration changed'

camera=Camera('waiting');job=PlateAlignment(CaptureFiles(Path('/no-real-images')),camera=camera);job.solve_reserved=solve
job.command('capture',body)
for _ in range(200):
    if job.snapshot()['captureRun']:break
    time.sleep(.01)
job.command('cancel',dict(requestId='cancel-workflow-test-001'));wait(job)
assert job.snapshot()['error']=='cancelled' and [c[0] for c in camera.calls]==['start','abort']

camera=Camera('replaced');job=PlateAlignment(CaptureFiles(Path('/no-real-images')),camera=camera)
job.command('capture',body);wait(job)
assert job.snapshot()['error']=='capture-ownership-lost' and [c[0] for c in camera.calls]==['start']

camera=Camera();job=PlateAlignment(CaptureFiles(Path('/no-real-images')),camera=camera)
SOLVER_SLOT.acquire()
try:
    job.command('capture',body);wait(job)
    assert job.snapshot()['error']=='solver-busy' and not camera.calls,'Exposure started without solver reservation'
finally:SOLVER_SLOT.release()
print('PASS: one Light/FITS, confirmed file only, server-side workflow, settings preserved, idempotency, scoped cancellation, queue replacement refusal, solver reserved before capture; no hardware')
