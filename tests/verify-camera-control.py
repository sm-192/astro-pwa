"""Pure contract tests. Fake D-Bus and definitions: NEVER starts any hardware."""
from pathlib import Path
from datetime import datetime, timezone
import sys, tempfile, time, xml.etree.ElementTree as ET
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'integration'))
from camera_control import (CameraController, CameraError, capabilities, configuration,
                            sequence_xml, slug, FRAME_ENUM, Bus, CAPTURE)

def expect(code, callback):
    try:callback()
    except CameraError as e:assert e.code == code, (code, e.code)
    else:raise AssertionError('Expected ' + code)

vectors={
 'CCD_EXPOSURE':dict(permission='rw',elements=[dict(name='CCD_EXPOSURE_VALUE',min='.000125',max='7200')]),
 'CCD_FRAME_TYPE':dict(elements=[dict(name='FRAME_'+k,label=k,value='On' if k=='LIGHT' else 'Off') for k in ['LIGHT','DARK','FLAT','BIAS']]),
 'CCD_TRANSFER_FORMAT':dict(elements=[dict(name='FORMAT_FITS',label='FITS',value='On'),dict(name='FORMAT_NATIVE',label='Native',value='Off')]),
 'CCD_ISO':dict(elements=[dict(name='ISO0',label='100',value='Off'),dict(name='ISO1',label='800',value='On')]),
 'CCD_CAPTURE_FORMAT':dict(elements=[dict(name='RAW',label='RAW',value='On')])}
caps=capabilities(vectors)
assert caps['exposure']==dict(min=.000125,max=3600)
assert caps['iso'][1]['label']=='800'
assert slug('Rho Ophiuchi / região')=='rho-ophiuchi-regiao'
assert slug('../../M42%t')=='m42-t'
assert slug('')=='sem-alvo'
expect('invalid-target',lambda:slug('M42\npath'))
settings=dict(camera='Any Camera',exposure=.5,quantity=3,frameType='LIGHT',target='M 42',
              isoIndex=1,formatId='RAW',encoding='Native',separateFolders=True)
for field,value in [('exposure',float('nan')),('exposure',float('inf')),('quantity',True),('quantity',0),
                    ('isoIndex',99),('formatId','shell'),('encoding','JPEG'),('frameType','VIDEO')]:
 expect('invalid-settings',lambda field=field,value=value:configuration(dict(settings,**{field:value}),caps))
expect('invalid-settings',lambda:configuration(dict(settings,path='/etc'),caps))

# Default-argument overloads must not hide the full native signature.
required={'camera':'','loadSequenceQueue':'ssbs','start':'s','abort':'s','pause':'','toggleSequence':'',
          'getJobCount':'','getJobImageCount':'i','getJobImageProgress':'i',
          'getJobExposureDuration':'i','getJobExposureProgress':'i','getJobFrameType':'i',
          'getJobPlaceholderFormat':'','getSequenceQueueStatus':''}
node=ET.Element('node');interface=ET.SubElement(node,'interface',name=CAPTURE)
for name, signature in required.items():
 method=ET.SubElement(interface,'method',name=name)
 for typ in signature:ET.SubElement(method,'arg',type=typ,direction='in')
ET.SubElement(interface,'method',name='loadSequenceQueue')
class ContractBus(Bus):
 def _run(self,args):return ET.tostring(node,encoding='unicode')
ContractBus().contract()
camera_method=next(m for m in interface if m.get('name')=='camera')
camera_method.set('name','mainCameraDeviceName')
lookup=ET.SubElement(interface,'method',name='findCameraPosition')
for typ in 'sb':ET.SubElement(lookup,'arg',type=typ,direction='in')
native=ContractBus();native.contract()
assert native._camera_method[1]=='mainCameraDeviceName'
camera_method.set('name','camera')
interface.remove(lookup)
interface.remove(next(m for m in interface if m.get('name')=='loadSequenceQueue'))
expect('capture-contract-unsupported',lambda:ContractBus().contract())
for kind in FRAME_ENUM:
 config=configuration(dict(settings,frameType=kind),caps)
 xml,prefix=sequence_xml(config,Path('/safe/data'),'24112026')
 root=ET.fromstring(xml);job=root.find('Job')
 assert prefix==kind.lower()+'-m42-24112026'
 assert job.findtext('PlaceholderFormat')=='/'+prefix+'-%s4'
 assert job.findtext('UploadMode')=='0' and job.findtext('Encoding')=='Native'
 assert job.findtext('Calibration/PreAction/Type')=='0'
 assert job.findtext('Calibration/FlatDuration/Type')=='Manual'
 assert job.findtext('GuideDitherPerJob')=='-1'
 assert not any(job.find(t) is not None for t in ['Rotation','Temperature','Filter','Properties','PreCaptureScript','PostCaptureScript','PreJobScript','PostJobScript'])
 assert all(e.get('enabled')=='false' for e in root if e.tag!='Job')

class FakeBus:
 def __init__(self):
  self.owner=':1.99';self.state='Invalid';self.count=0;self.completed=0;self.writes=[]
  self.camera='Any Camera';self.extra=False;self.connected=True;self.fail_start=False
 def bind(self):pass
 def contract(self,live=False):pass
 def prop(self,path,interface,name):
  if path.endswith('/Capture') and name=='status':return '4' if self.state=='Paused' else '3' if self.state=='PausePending' else '0'
  return '0' if name=='status' else '2'
 def indi(self,method,*args):
  if method=='getDevices':return self.camera+ ('\nMount' if self.extra else '')
  if method=='getSwitch':return 'On' if self.connected else 'Off'
  if method=='getProperties':return self.camera+'.CCD_EXPOSURE.CCD_EXPOSURE_VALUE' if args[0]==self.camera else 'Mount.EQUATORIAL_EOD_COORD.RA'
  raise AssertionError('Unknown INDI method')
 def capture(self,method,*args):
  if method=='camera':return self.camera
  if method=='getSequenceQueueStatus':return 'Running' if self.state in ['Paused','PausePending'] else self.state
  if method=='getJobCount':return str(self.count)
  if method=='getJobImageProgress':return str(self.completed)
  if method=='getJobExposureProgress':return '.25'
  if method=='getJobImageCount':return self.job.findtext('Count')
  if method=='getJobExposureDuration':return self.job.findtext('Exposure')
  if method=='getJobFrameType':return str(FRAME_ENUM[self.job.findtext('Type').upper()])
  if method=='getJobPlaceholderFormat':return self.job.findtext('PlaceholderFormat')
  if method=='loadSequenceQueue':
   self.writes.append((method,args));self.count=1;self.job=ET.parse(args[0]).getroot().find('Job');return 'true'
  if method in ['start','pause','abort','toggleSequence']:
   self.writes.append((method,args))
   if self.fail_start and method=='start':raise CameraError('ekos-response-uncertain',503)
   if method=='abort':assert args==('Primary',), 'Never abort all camera trains'
   self.state={'start':'Running','pause':'Paused','abort':'Aborted','toggleSequence':'Running'}[method];return 'Primary'
  raise AssertionError('Unknown Capture method: '+method)

with tempfile.TemporaryDirectory() as folder:
 b=FakeBus();c=CameraController(root=folder,bus=b,definitions=lambda name:caps,
                               clock=lambda:datetime(2026,11,24,1,0,tzinfo=timezone.utc))
 i=0
 def body(**extra):
  global i
  i+=1;return dict(requestId=f'request-test-{i:016d}',camera=b.camera,**extra)
 assert c.snapshot()['ready'] and not b.writes
 expect('camera-not-armed',lambda:c.command('start',body(settings=settings)))
 expect('action-denied',lambda:c.command('goto',body()))
 b.extra=True
 expect('camera-only-required',lambda:c.command('arm',body()));assert not b.writes
 b.extra=False;b.count=1
 expect('existing-ekos-queue',lambda:c.command('arm',body()));assert not b.writes
 b.count=0;c.command('arm',body());assert not b.writes
 req=body(settings=settings);result=c.command('start',req)
 assert c.command('start',req)==result and [m for m,_ in b.writes]==['loadSequenceQueue','start']
 expect('request-id-reused',lambda:c.command('start',dict(req,settings=dict(settings,quantity=2))))
 expect('command-pending',lambda:c.command('start',body(settings=settings)))
 data=c.snapshot();assert data['run']['completed']==0 and data['run']['remaining']==.25
 assert data['run']['prefix']=='light-m42-24112026-'+data['run']['id'][9:] and data['run']['state']=='Running'
 directory=Path(folder)/data['run']['directory'];assert (directory/'session.json').is_file()
 assert data['run']['directory'].startswith('m42_24112026/light/')
 c.command('pause',body());b.state='PausePending'
 assert c.snapshot()['run']['state']=='PausePending' and c.pending is None
 expect('capture-state-changed',lambda:c.command('resume',body()))
 b.state='Paused';assert c.snapshot()['run']['state']=='Paused'
 c.command('resume',body());assert c.snapshot()['run']['state']=='Running'
 c.command('abort',body());assert c.snapshot()['run']['state']=='Aborted'
 old=directory;c.command('start',body(settings=dict(settings,frameType='DARK',target='')))
 data=c.snapshot();assert data['run']['prefix']=='dark-sem-alvo-24112026-'+data['run']['id'][9:]
 assert Path(folder)/data['run']['directory']!=old and (old/'sequence.esq').is_file()
 b.camera='Other Camera'
 expect('camera-not-armed',lambda:c.command('abort',body()))
 assert c.snapshot()['error']=='capture-ownership-lost'
 b.camera='Any Camera';c.arm=dict(owner=b.owner,camera=b.camera)
 c.command('abort',body());c.snapshot()
 b.fail_start=True
 req=body(settings=settings)
 expect('ekos-response-uncertain',lambda:c.command('start',req))
 before=len(b.writes)
 expect('ekos-response-uncertain',lambda:c.command('start',req))
 expect('command-pending',lambda:c.command('start',body(settings=settings)))
 assert len(b.writes)==before
 b.state='Idle';c.pending=('start',time.monotonic()-26)
 assert c.snapshot()['error']=='command-response-uncertain'
 expect('method-denied',lambda:Bus().capture('restartCamera','Any Camera'))
 expect('method-denied',lambda:Bus().indi('setSwitch','Mount','GOTO'))
print('PASS: driver capabilities, all frame types, native ESQ, isolated names/folders, no scripts/motors')
print('PASS: explicit arm, existing queue preserved, ownership, pause/resume/abort, idempotency and uncertain responses')
