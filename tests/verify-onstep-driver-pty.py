"""Full compiled driver against an isolated fake PTY. Driver runs as nobody.

Requires root ONLY to drop the child to nobody and assign the fake PTY.
The child has no serial-device groups and no real configuration directory.
"""
import argparse,collections,os,pathlib,pwd,select,shutil,subprocess,tempfile,termios,threading,time,tty,fcntl,xml.etree.ElementTree as ET,hashlib,json
from xml.sax.saxutils import quoteattr

parser=argparse.ArgumentParser();parser.add_argument('--binary',required=True);parser.add_argument('--delay',type=float,default=.025)
parser.add_argument('--baseline',action='store_true')
parser.add_argument('--firmware',default='10.30h')
parser.add_argument('--validation-report',type=pathlib.Path)
args=parser.parse_args();assert os.geteuid()==0,'Run harness as root to isolate driver uid; it never connects real hardware'
assert 1<=len(args.firmware)<=12 and args.firmware.isascii() and args.firmware.replace('.','').isalnum()
unpriv=pwd.getpwnam('nobody');device='LX200 OnStep'
for path in ['/dev/rfcomm0','/dev/ttyAMA0','/dev/ttyS0']:
 if os.path.exists(path):
  mode=os.stat(path);assert mode.st_uid!=unpriv.pw_uid and not mode.st_mode&0o006,'Physical device accessible to nobody'

with tempfile.TemporaryDirectory(prefix='astro-onstep-pty-') as temporary:
 home=pathlib.Path(temporary);os.chown(home,unpriv.pw_uid,unpriv.pw_gid)
 binary=home/'indi_lx200_OnStep';shutil.copy2(args.binary,binary);os.chmod(binary,0o555)
 master,slave=os.openpty();port=os.ttyname(slave);assert port.startswith('/dev/pts/')
 tty.setraw(slave);os.chown(port,unpriv.pw_uid,unpriv.pw_gid);os.chmod(port,0o600)
 stop=threading.Event();queries=[];commands=[];errors=collections.deque(maxlen=12)
 responses={':GVP#':'OnStepX#',':GVN#':'10.29f#',':GVD#':'Jan 01 2026#',':GVT#':'00:00:00#',
 ':GU#':'nNpvz/ET170#',':GR#':'00:00:00#',':GD#':'+00*00:00#',':GL#':'00:00:00#',':GC#':'01/01/26#',':GG#':'+00#',
 ':Gt#':'+00*00#',':Gg#':'000*00#',':GX90#':'0.5#',':GX95#':'0#',':GX96#':'B#',':GXE9#':'30#',':GXEA#':'30#',
 ':Go#':'90#',':Gh#':'-30#',':GX9A#':'25#',':GX9B#':'1013#',':GX9C#':'50#',':GX9E#':'10#',':GX9F#':'40#',
 ':A?#':'900#',':GX02#':'0#',':GX03#':'0#',':GX98#':'R',':GE#':'42#',':rD#':'0.50625#',':rG#':'0.0#',':rI#':'-90#',':rM#':'90#',':rT#':'S#',':rb#':'0#'}
 responses.update({':GVN#':args.firmware+'#',':FA#':'1',':Fa#':'1',':Fu#':'2.00000#',':Fi#':'0#',':Fm#':'25000#',
                   ':Fg#':'100#',':FG#':'200#',':FI#':'0#',':FM#':'50000#',':FT#':'S3#',':Fc#':'0'})
 for i,v in zip([1,5,6,7,8,9,10,11],[.5,64,64,75,150,150,5,4]):
  responses[f':GXA4,{i}#']=f'{v},0,256,1,param#'
 rotator_position=['0.0#'];rotator_move=[None]
 # One query can see the penultimate step just before FT reports stopped.
 last_step=threading.Event()
 def position():
  move=rotator_move[0]
  if move is None:return float(rotator_position[0].strip('#'))
  start,target,begin=move;fraction=min(1,(time.monotonic()-begin)/3)
  return start+(target-start)*fraction
 def controller():
  buffer=b''
  while not stop.is_set():
   if not select.select([master],[],[],.1)[0]:continue
   try:buffer+=os.read(master,4096)
   except OSError:continue
   while buffer:
    if buffer[0]==6:os.write(master,b'P');buffer=buffer[1:];continue
    if b'#' not in buffer:break
    raw,buffer=buffer.split(b'#',1);command=raw.decode(errors='replace')+'#'
    if not command.startswith(':'):continue
    if command.startswith(':Fs'):
     commands.append((time.monotonic(),command));target=int(command[3:-1])
     if target==101:os.write(master,b'0')
     else:
      if target==110:last_step.set()
      responses[':Fg#']=str(target)+'#';responses[':FG#']=str(target*2)+'#';os.write(master,b'1')
    elif command==':FH#':
     commands.append((time.monotonic(),command))
     responses[':Fg#']='12500#';responses[':FG#']='25000#'
    elif command==':FQ#':commands.append((time.monotonic(),command))
    elif command==':rZ#':
     commands.append((time.monotonic(),command));rotator_move[0]=None;rotator_position[0]='0.0#';responses[':GE#']='00#'
    elif command.startswith(':rS'):
     commands.append((time.monotonic(),command))
     # Real setStandardProcedure: '1' => return 0 (success), '0' => -1.
     if command==':rS013:00:00#':os.write(master,b'0')
     else:
      parts=command[3:-1].split(':')
      target=(-1 if parts[0].startswith('-') else 1)*(abs(int(parts[0]))+int(parts[1])/60+int(parts[2])/3600)
      rotator_move[0]=(position(),target,time.monotonic());os.write(master,b'1')
    elif command.startswith((':G',':r',':F',':f',':%',':A?',':$Q')):
     queries.append((time.monotonic(),command));time.sleep(args.delay)
     value=str(position())+'#' if command==':rG#' else ('M3#' if rotator_move[0] and time.monotonic()-rotator_move[0][2]<3 else 'S3#') if command==':rT#' else responses.get(command,'0#')
     if command==':Fg#' and last_step.is_set():
      last_step.clear()
      value='109#'
     os.write(master,value.encode())
    else:
     commands.append((time.monotonic(),command))
     # OnStep acknowledges these setter procedures with a single byte.
     if command.startswith((':S',':T')):os.write(master,b'1')
 threading.Thread(target=controller,daemon=True).start()
 env=dict(os.environ,HOME=str(home),INDICONFIG=str(home/'config.xml'),XDG_CONFIG_HOME=str(home),TMPDIR=str(home))
 process=subprocess.Popen([str(binary)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,
     text=True,bufsize=1,env=env,cwd=home,user=unpriv.pw_uid,group=unpriv.pw_gid,extra_groups=[])
 condition=threading.Condition();vectors={};revisions={};sequence=[0]
 def output():
  parser=ET.XMLPullParser(events=['end']);parser.feed('<root>')
  try:
   for line in process.stdout:
    if line.startswith('<?xml'):continue
    parser.feed(line)
    for _,v in parser.read_events():
     if v.tag.endswith('Vector'):
      with condition:
       sequence[0]+=1;name=v.get('name');vectors[name]=dict(state=v.get('state'),values={x.get('name'):(x.text or '').strip() for x in v});revisions[name]=sequence[0];condition.notify_all()
      v.clear()
  except Exception as error:errors.append('output:'+type(error).__name__)
 def stderr():
  for line in process.stderr:errors.append(line.strip())
 threading.Thread(target=output,daemon=True).start();threading.Thread(target=stderr,daemon=True).start()
 def wait(name,predicate=lambda v:True,timeout=15,after=0):
  deadline=time.monotonic()+timeout
  with condition:
   while time.monotonic()<deadline:
    if revisions.get(name,0)>after and predicate(vectors.get(name,{})):return vectors[name]
    if process.poll() is not None:raise AssertionError('driver exited '+str(process.returncode))
    condition.wait(.02)
  raise AssertionError('timeout '+name+'; fixture log '+repr(list(errors)))
 def send(name,values,kind='Switch'):
  with condition:before=sequence[0]
  xml='<new'+kind+'Vector device='+quoteattr(device)+' name='+quoteattr(name)+'>'+''.join('<one'+kind+' name='+quoteattr(k)+'>'+str(v)+'</one'+kind+'>' for k,v in values.items())+'</new'+kind+'Vector>\n'
  process.stdin.write(xml);process.stdin.flush();return before
 try:
  process.stdin.write('<getProperties version="1.7"/>\n');process.stdin.flush();wait('DEVICE_PORT')
  before=send('DEVICE_AUTO_SEARCH',{'INDI_ENABLED':'Off','INDI_DISABLED':'On'});wait('DEVICE_AUTO_SEARCH',lambda v:v['values'].get('INDI_DISABLED')=='On',after=before)
  before=send('DEVICE_PORT',{'PORT':port},'Text');wait('DEVICE_PORT',lambda v:v['values'].get('PORT')==port,after=before)
  send('CONNECTION',{'CONNECT':'On','DISCONNECT':'Off'});wait('CONNECTION',lambda v:v['values'].get('CONNECT')=='On',timeout=35)
  if not args.baseline:wait('ASTROBERRY_POLLING',lambda v:v['values'].get('MODE')=='cooperative-v1' and v['values'].get('STATE')=='ready')
  wait('TELESCOPE_SLEW_RATE')
  settled=time.monotonic()+12
  while sum(command==':GU#' for _,command in queries)<3 and time.monotonic()<settled:time.sleep(.01)
  assert sum(command==':GU#' for _,command in queries)>=3,'periodic polling did not begin'
  # Send a rate change while a serial query is waiting for its fake response.
  deadline=time.monotonic()+4
  while (not queries or time.monotonic()-queries[-1][0]>args.delay*.7) and time.monotonic()<deadline:time.sleep(.001)
  start=time.monotonic();before=send('TELESCOPE_SLEW_RATE',{'9':'On'});wait('TELESCOPE_SLEW_RATE',lambda v:v['values'].get('9')=='On',after=before)
  latency=time.monotonic()-start
  if not args.baseline:assert latency<.25,('command did not preempt polling',latency,[q for t,q in queries if t>=start])
  send('TELESCOPE_MOTION_NS',{'MOTION_NORTH':'On','MOTION_SOUTH':'Off'});wait('TELESCOPE_MOTION_NS',lambda v:v['values'].get('MOTION_NORTH')=='On')
  send('TELESCOPE_ABORT_MOTION',{'ABORT':'On'});send('TELESCOPE_MOTION_NS',{'MOTION_NORTH':'Off','MOTION_SOUTH':'Off'})
  wait('TELESCOPE_MOTION_NS',lambda v:all(x=='Off' for x in v['values'].values()))
  send('TELESCOPE_MOTION_NS',{'MOTION_NORTH':'Off','MOTION_SOUTH':'On'});wait('TELESCOPE_MOTION_NS',lambda v:v['values'].get('MOTION_SOUTH')=='On')
  send('TELESCOPE_ABORT_MOTION',{'ABORT':'On'});send('TELESCOPE_MOTION_NS',{'MOTION_NORTH':'Off','MOTION_SOUTH':'Off'})
  wait('TELESCOPE_MOTION_NS',lambda v:all(x=='Off' for x in v['values'].values()))
  if not args.baseline:
   poll_count=sum(c==':GU#' for _,c in queries)
   for _ in range(2):
    send('TELESCOPE_MOTION_NS',{'MOTION_NORTH':'Off','MOTION_SOUTH':'Off'})
    send('TELESCOPE_MOTION_WE',{'MOTION_WEST':'Off','MOTION_EAST':'Off'})
   poll_deadline=time.monotonic()+4
   while sum(c==':GU#' for _,c in queries)<=poll_count and time.monotonic()<poll_deadline:time.sleep(.02)
   assert sum(c==':GU#' for _,c in queries)>poll_count,'idempotent STOP disabled periodic polling'
   wait('ASTROBERRY_ROTATOR_STEP',lambda v:abs(float(v['values'].get('DEGREES',0))-.50625)<1e-6)
   steps=wait('ASTROBERRY_FOCUS',lambda v:v['state']=='Ok')
   assert float(steps['values']['UM_PER_STEP'])==2 and float(steps['values']['MICROSTEPS'])==64
   # Version stays the same while a controller loses step-unit support.
   # A stale valid reading must never authorize a write after a bad probe.
   responses[':Fm#']='50000#'
   wait('ASTROBERRY_FOCUS',lambda v:v['state']=='Alert')
   before=send('ASTROBERRY_FOCUS_MOVE',{'FROM':100,'TARGET':110,'SESSION':steps['values']['SESSION'],'TOKEN':70},'Number')
   wait('ASTROBERRY_FOCUS_MOVE',lambda v:v['state']=='Alert',after=before)
   assert not any(cmd.startswith((':Fs',':FH',':Fh',':Fr')) for _,cmd in commands+queries)
   responses[':Fm#']='25000#'
   wait('ASTROBERRY_FOCUS',lambda v:v['state']=='Ok')
   for token,target,state in [(1,401,'Alert'),(2,101,'Alert'),(3,110,'Ok')]:
    before=send('ASTROBERRY_FOCUS_MOVE',{'FROM':100,'TARGET':target,'SESSION':steps['values']['SESSION'],'TOKEN':token},'Number')
    ack=wait('ASTROBERRY_FOCUS_MOVE',lambda v:v['state'] in ('Alert','Ok') and int(v['values']['TOKEN'])==token,after=before)
    assert ack['state']==state,(target,state,ack['state'])
   assert not last_step.is_set()
   wait('ABS_FOCUS_POSITION',lambda v:float(v['values']['FOCUS_ABSOLUTE_POSITION'])==220)
   assert [cmd for _,cmd in commands if cmd.startswith(':Fs')]==[':Fs101#',':Fs110#']
   send('FOCUS_ABORT_MOTION',{'ABORT':'On'})
   time.sleep(.2)
   assert any(cmd==':FQ#' for _,cmd in commands)
   assert not any(cmd in (':FH#',':Fh#',':FZ#') for _,cmd in queries)
   assert not any(cmd==':FH#' for _,cmd in commands)
   before=send('Foc1Rate',{'Focus1_0':'Off','Focus1_2':'On'})
   wait('Foc1Rate',lambda v:v['state']=='Ok',after=before)
   wait('ASTROBERRY_FOCUS',lambda v:v['state']=='Ok' and float(v['values']['POSITION'])==12500,after=before)
   assert [cmd for _,cmd in commands if cmd.startswith(':F')][-1]==':FH#'
   assert sum(cmd==':FH#' for _,cmd in commands)==1
   assert not any(cmd in (':Fh#',':FZ#') for _,cmd in queries)
   wait('ABS_ROTATOR_ANGLE')
   for target,expected in [(13,'Alert'),(10,'Busy'),(-.5,'Busy')]:
    before=send('ABS_ROTATOR_ANGLE',{'ANGLE':target},'Number')
    wait('ABS_ROTATOR_ANGLE',lambda v:v['state']==expected,after=before)
    command=wait('ASTROBERRY_ROTATOR_COMMAND',after=before)
    assert command['values']['RESULT']==('rejected' if expected=='Alert' else 'accepted')
    if expected=='Alert':assert command['values']['FIRMWARE_ERROR']=='42'
    if expected=='Busy':
     wait('ABS_ROTATOR_ANGLE',lambda v:v['state']=='Busy' and .1<abs(float(v['values']['ANGLE'])-target)<10,after=before)
     if target==10:
      sync_before=send('SYNC_ROTATOR_ANGLE',{'ANGLE':0},'Number')
      wait('SYNC_ROTATOR_ANGLE',lambda v:v['state']=='Alert',after=sync_before)
      assert not any(c==':rZ#' for _,c in commands),'zero sent while moving'
     wait('ABS_ROTATOR_ANGLE',lambda v:v['state']=='Ok' and abs(float(v['values']['ANGLE'])-target)<.1,after=before)
   assert any(c==':rS-000:30:00#' for _,c in commands),'negative subdegree sign lost'
   assert not any(c==':rZ#' for _,c in commands),'zero ran without explicit sync'
   before=send('SYNC_ROTATOR_ANGLE',{'ANGLE':0},'Number')
   wait('SYNC_ROTATOR_ANGLE',lambda v:v['state']=='Ok',after=before)
   assert abs(float(vectors['ABS_ROTATOR_ANGLE']['values']['ANGLE']))<.1
   assert sum(c==':rZ#' for _,c in commands)==1
   before=send('SYNC_ROTATOR_ANGLE',{'ANGLE':45},'Number')
   wait('SYNC_ROTATOR_ANGLE',lambda v:v['state']=='Alert',after=before)
   assert sum(c==':rZ#' for _,c in commands)==1,'nonzero sync sent rZ'
   # A disconnected controller can change independently. Old INDI position must
   # never be presented as ready on reconnection, even with the same device name.
   send('CONNECTION',{'CONNECT':'Off','DISCONNECT':'On'});wait('CONNECTION',lambda v:v['values'].get('CONNECT')=='Off')
   # The harness keeps a slave FD open, unlike an unplugged physical serial
   # port. Clear the exclusive flag on this fake PTY after the driver closes it.
   fcntl.ioctl(slave,termios.TIOCNXCL)
   rotator_move[0]=None;rotator_position[0]='35.0166666667#'
   before=send('CONNECTION',{'CONNECT':'On','DISCONNECT':'Off'})
   wait('CONNECTION',lambda v:v['values'].get('CONNECT')=='On',timeout=35,after=before)
   wait('ASTROBERRY_POLLING',lambda v:v['values'].get('STATE')=='ready',after=before)
   assert abs(float(vectors['ABS_ROTATOR_ANGLE']['values']['ANGLE'])-35.0166666667)<.1,'ready with stale rotator position'
   assert sum(c==':rZ#' for _,c in commands)==1,'zero repeated on reconnection'
  send('CONNECTION',{'CONNECT':'Off','DISCONNECT':'On'});wait('CONNECTION',lambda v:v['values'].get('CONNECT')=='Off')
  directions=[cmd for _,cmd in commands if cmd in [':Mn#',':Ms#',':Me#',':Mw#']]
  assert directions==[':Mn#',':Ms#'],directions
  if args.validation_report and not args.baseline:
   report=dict(binarySha256=hashlib.sha256(pathlib.Path(args.binary).read_bytes()).hexdigest(),cooperative=True,fakePtyOnly=True,rateAckMs=round(latency*1000,2),reversalAndStop=True,rotatorAckAndNegativeAngle=True)
   report['focusSteps']=True
   report['focusFirmware']=args.firmware
   report['focusCapabilityCheck']=True
   args.validation_report.parent.mkdir(parents=True,exist_ok=True);args.validation_report.write_text(json.dumps(report,indent=2));os.sync()
  print('PASS',('baseline' if args.baseline else 'cooperative'),'driver/fake PTY as nobody: rate ACK',round(latency*1000,2),'ms, synthetic N/stop/S/stop/disconnect; NO physical serial access')
 finally:
  stop.set();process.terminate()
  try:process.wait(3)
  except subprocess.TimeoutExpired:process.kill();process.wait()
  os.close(master);os.close(slave)
