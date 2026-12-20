"""Isolated fixtures. No user database, service or hardware calls."""
import sqlite3, tempfile, sys, json
from contextlib import closing
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'integration'))
from native_profiles import ProfileStore,ProfileEditor,CameraError,ONSTEP
from operation_gate import OperationGate
from ekos_session import profiles

def denied(code,func):
    try:func()
    except CameraError as exc:assert exc.code==code,(code,exc.code)
    else:raise AssertionError(code)

with tempfile.TemporaryDirectory() as tmp:
    folder=Path(tmp)
    store=ProfileStore(folder/'fixtures.sqlite',folder/'private',{'Camera driver':'indi_test_ccd'})
    with closing(sqlite3.connect(store.path)) as db,db:
        db.executescript("""
        CREATE TABLE profile(id INTEGER PRIMARY KEY AUTOINCREMENT,name,host,port,autoconnect,scripts,remotedrivers,driversource DEFAULT 'system',indiwebmanagerport,portselector);
        CREATE TABLE driver(id INTEGER PRIMARY KEY,profile,role,label);
        CREATE TABLE profilesettings(profile,settings);
        CREATE TABLE opticaltrains(id INTEGER PRIMARY KEY AUTOINCREMENT,profile,name,camera,mount,focuser,rotator,scope,dustcap,lightbox,filterwheel,guider);
        CREATE TABLE opticaltrainsettings(opticaltrain,settings);
        CREATE TABLE opticaltraindevices(opticaltrain,devices);
        CREATE TABLE effectivefov(Profile,Train);
        INSERT INTO profile(name) VALUES('Simulators');
        INSERT INTO driver(profile,role,label) VALUES(1,'CCD','CCD Simulator');
        """)
    def request(op,pid=0,**fields):
        return dict(operation=op,id=pid,revision=store.catalog()['revision'],**fields)
    v=dict(name='Fixture',camera='Test',mount=True,gps=True,sky=True,ccd='Camera driver',scope='--',train=0,focus=True,rotator=True)
    create=request('create',profile=v)
    store.change(create,preview=True)
    assert len(store.catalog()['items'])==1 and not store.backups.exists()
    pid=store.change(create)['id']
    assert next(p for p in profiles(store.path) if p['name']==v['name'])['attachOnly']
    denied('profiles-changed',lambda:store.change(create))
    denied('duplicate-profile',lambda:store.change(request('create',profile=v)))
    denied('profile-protected',lambda:store.change(request('delete',1,name='Simulators')))
    denied('last-profile',lambda:store.change(request('delete',pid,name='Fixture')))
    denied('invalid-camera',lambda:store.change(request('create',profile=dict(v,name='Untrusted',ccd='unknown'))))
    other=store.change(request('create',profile=dict(v,name='Other')))['id']
    first=next(p for p in store.catalog()['items'] if p['id']==pid)
    before=store.catalog()
    assert store.change(request('select',pid,name='Fixture'))['id']==pid
    assert store.catalog()==before
    tid=first['primary']
    with closing(sqlite3.connect(store.path)) as db,db:
        db.execute('INSERT INTO opticaltrainsettings VALUES(?,?)',(tid,'private settings'))
        db.execute("INSERT INTO opticaltrains(profile,name,camera) VALUES(?, 'Second','Other camera')",(pid,))
    edit=request('edit',pid,profile=dict(v,train=tid,name='Changed',focus=False))
    store.change(edit)
    p=next(p for p in store.catalog()['items'] if p['id']==pid)
    assert p['name']=='Changed' and not p['trains'][0]['focus'] and p['trains'][1]['camera']=='Other camera'
    deletion=request('delete',pid,name=p['name'])
    with patch.object(store,'backup',side_effect=CameraError('failed')):
        denied('failed',lambda:store.change(deletion))
    editor=ProfileEditor(OperationGate(),None,None,store)
    denied('restart-confirmation-required',lambda:editor.command(deletion))
    with patch.object(editor,'guard',side_effect=CameraError('equipment-operation-active')),patch.object(editor,'system') as system,patch('operation_gate.shutting_down',return_value=False):
        denied('equipment-operation-active',lambda:editor.command(dict(deletion,confirmRestart=True,requestId='test-busy-profile-01')))
        system.assert_not_called()
    store.change(deletion)
    with closing(sqlite3.connect(store.path)) as db,db:
        assert db.execute('select count(*) from opticaltrainsettings').fetchone()==(0,)
        assert db.execute('select profile from opticaltrains').fetchall()==[(other,)]
    assert len(list(store.backups.glob('*/userdb.sqlite')))==4
    print('PASS: native CRUD, optical trains, backup, rollback, revision, protection and busy guards')
