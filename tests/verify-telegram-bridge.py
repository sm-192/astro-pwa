"""Pure Telegram/agent fixtures. No API, Codex, SSH, GPS or hardware invoked."""
import copy
import hashlib
import importlib.util
from pathlib import Path
import threading
import urllib.error
from unittest.mock import patch

path=Path(__file__).resolve().parents[1]/'tools/telegram_codex.py'
spec=importlib.util.spec_from_file_location('telegram_bridge',path)
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)

class Store:
    def __init__(self,data):self.data=copy.deepcopy(data)
    def read(self):return copy.deepcopy(self.data)
    def write(self,data):self.data=copy.deepcopy(data)
class API:
    def __init__(self):self.sent=[]
    def send(self,chat,text):self.sent.append((chat,text))
class Runner:
    def __init__(self):self.requests=[];self.release=threading.Event();self.stopped=False
    def run(self,prompt,thread,on_thread,cancel):
        self.requests.append((prompt,thread));on_thread('11111111-1111-1111-1111-111111111111')
        self.release.wait(2)
        return 'fixture response; no real equipment'
    def stop(self):self.stopped=True;self.release.set()

now=[1000.]
store=Store(dict(offset=0,enabled=False,route='local',pairHash=hashlib.sha256(b'fixture-code').hexdigest(),pairExpires=1100,tailHost='100.64.1.2'))
api=API();runner=Runner();bridge=m.Bridge(store,api,runner,clock=lambda:now[0])
next_id=[0]
def message(text,user=123,date=None,**changes):
    next_id[0]+=1
    msg={'text':text,'date':int(now[0]) if date is None else date,'from':{'id':user,'is_bot':False},'chat':{'id':user,'type':'private'}}
    msg.update(changes)
    update={'update_id':next_id[0],'message':msg};bridge.handle(update);return update

message('/status');assert not api.sent
message('/vincular wrong');assert not api.sent
message('/vincular fixture-code',chat={'id':-1,'type':'group'});assert not api.sent
message('/vincular fixture-code',date=500);assert not api.sent
message('/vincular fixture-code',forward_origin={'type':'user'});assert not api.sent
message('/vincular fixture-code')
assert store.data['owner']==123 and store.data['enabled'] is True
assert 'pairHash' not in store.data
assert len(api.sent)==1
before=len(api.sent)
message('/status',user=456);message('/vincular fixture-code',user=456)
assert len(api.sent)==before
message('/status');assert not runner.requests
message('/rede remota');assert store.data['route']=='remota'
stale=message('old task',date=700);assert not runner.requests
update=message('authorized fixture task')
assert store.data['offset']==update['update_id']+1  # persisted before worker
assert bridge.busy()
bridge.handle(update);assert len(runner.requests)<=1
message('second task');assert any('Nao enfileirei' in text for _,text in api.sent)
message('/rede local');assert store.data['route']=='remota'
message('/parar');assert runner.stopped
bridge.worker.join(2);assert not bridge.busy()
assert len(runner.requests)==1
assert 'HostName=100.64.1.2 Astroberry' in runner.requests[0][0]
assert 'fixture-code' not in runner.requests[0][0]
assert store.data['thread']=='11111111-1111-1111-1111-111111111111'
message('/rede local');assert store.data['route']=='local'
runner.release.set();message('local fixture request');bridge.worker.join(2)
assert 'DIRETO pela LAN' in runner.requests[-1][0]
assert 'HostName=100.64.1.2' not in runner.requests[-1][0]

# Restart clears busy but never resumes anything on its own or executes backlog.
store.data['busy']=True;now[0]=1050
restarted=m.Bridge(store,api,runner,clock=lambda:now[0])
assert not store.data['busy']
assert store.data['enabled'] is False  # Interrupted worker needs local review.
count=len(runner.requests)
restarted.handle({'update_id':999,'message':{'text':'queued before restart','date':1049,'from':{'id':123},'chat':{'id':123,'type':'private'}}})
assert len(runner.requests)==count

# No raw HTTP exception containing a token can escape. Outgoing text is plain.
token='123456:fixture_token_never_real_123456789'
telegram=m.Telegram(token)
with patch.object(m.urllib.request,'urlopen',side_effect=urllib.error.URLError('private URL '+token)):
    try:telegram.call('getMe');raise AssertionError()
    except m.BridgeError as error:assert token not in str(error)
with patch.object(telegram,'call',return_value=True) as call:
    telegram.send(123,'answer '+token+' https://login.tailscale.com/a/private')
    text=call.call_args.kwargs['text']
    assert token not in text and '/a/private' not in text
    assert call.call_args.kwargs['protect_content'] is True
print('PASS: private pairing/owner gate; stale/group/forward/replay ignored; serial jobs; cancellation; explicit network context; no restart replay; token redaction; zero hardware/network calls')
