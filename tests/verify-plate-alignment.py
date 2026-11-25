"""Pure geometry, worker and HTTP fixture checks; no hardware or network solver."""
from pathlib import Path
import sys,time,threading,json,urllib.request,urllib.error
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'integration'))
from plate_alignment import PlateAlignment,target_values,compare_target
from polar_alignment import PolarAlignment,PolarError,SOLVER_SLOT
from capture_files import CaptureFiles
import readonly_api as api


def fail(code,fn):
    try:fn()
    except PolarError as error:assert error.code==code,(error.code,code)
    else:raise AssertionError(code)


def wait(job):
    for _ in range(200):
        if job.snapshot()['state']!='solving':return
        time.sleep(.01)
    raise AssertionError('worker did not finish')


target=target_values(dict(name='Across RA zero',raDegrees=.001,decDegrees=0,frame='ICRS'))
comparison=compare_target(dict(raDegrees=359.999,decDegrees=0),target,30)
assert abs(comparison['separationArcsec']-7.2)<1e-6 and comparison['eastArcsec']>0 and comparison['withinTolerance']
assert comparison['appliesTo']=='saved-image-only'
polar=compare_target(dict(raDegrees=0,decDegrees=89.999),dict(target,raDegrees=180,decDegrees=89.999),1)
assert abs(polar['separationArcsec']-7.2)<1e-5 and not polar['withinTolerance']
assert compare_target(dict(raDegrees=0,decDegrees=0),None,30) is None
j2000=compare_target(dict(raDegrees=0,decDegrees=0),dict(target,raDegrees=0,frame='J2000'),30)
assert j2000['targetICRS']!=dict(raDegrees=0.,decDegrees=0.),'FK5 J2000 was silently treated as ICRS'
fail('invalid-target',lambda:target_values(dict(target,frame='EOD')))
fail('invalid-target',lambda:target_values(dict(target,raDegrees=True)))
fail('invalid-target',lambda:target_values(dict(target,decDegrees=float('nan'))))

files=CaptureFiles(Path('/nonexistent-test-captures'));job=PlateAlignment(files)
point=dict(raDegrees=359.999,decDegrees=0,utc='2026-11-24T22:00:00',sha256='fixture',frame='ICRS')
job.solve=lambda *args:point
body=dict(requestId='solve-unique-request-001',path='test.fits',fov=20,target=target,toleranceArcsec=30)
result=job.command('solve',body);assert job.command('solve',body)==result;wait(job)
assert job.snapshot()['result']['comparison']['withinTolerance']
fail('request-id-reused',lambda:job.command('solve',dict(body,path='other.fits')))
fail('invalid-alignment-settings',lambda:job.command('solve',dict(body,requestId='invalid-request--002',toleranceArcsec=0)))
fail('alignment-needs-fits',lambda:job.command('solve',dict(body,requestId='invalid-request--003',path='photo.jpg')))
def cancel_solver(path,fov,cancel):
    cancel.wait(2);return point
job.solve=cancel_solver
job.command('solve',dict(body,requestId='cancel-this-solve-001'))
fail('alignment-busy',lambda:job.command('solve',dict(body,requestId='parallel-solve-001')))
job.command('cancel',dict(requestId='cancel-request---001'));wait(job)
assert job.snapshot()['error']=='cancelled' and job.snapshot()['result'] is None
SOLVER_SLOT.acquire()
try:fail('solver-busy',lambda:PolarAlignment(files).solve_file('test.fits',None,threading.Event()))
finally:SOLVER_SLOT.release()

server=api.ThreadingHTTPServer(('127.0.0.1',0),api.Handler)
thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
base='http://127.0.0.1:'+str(server.server_port)
try:
    with patch.object(api,'ALIGNMENT',job):
        with urllib.request.urlopen(base+'/pwa/bridge/alignment') as response:
            state=json.load(response);assert state['mountCommandsEnabled'] is False
        def post(action,token):
            request=urllib.request.Request(base+'/pwa/bridge/alignment/'+action,data=b'{"requestId":"http-test-request-001"}',
                headers={'Origin':base,'Content-Type':'application/json','X-Astroberry-CSRF':token})
            try:
                with urllib.request.urlopen(request) as response:return response.status
            except urllib.error.HTTPError as error:return error.code
        assert post('cancel','invalid')==403
        assert post('goto',state['csrf'])==409 and post('sync',state['csrf'])==404
        assert post('cancel',state['csrf'])==200
finally:server.shutdown();server.server_close();thread.join()
print('PASS: spherical target error/RA wrap/poles, J2000->ICRS, immutable comparison, validation, cancellation/idempotency, shared solver slot, HTTP/CSRF; no hardware')
