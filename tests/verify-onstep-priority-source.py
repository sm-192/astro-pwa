"""Check the generated patch against pinned upstream; no compiler/hardware."""
import argparse,hashlib,importlib.util,pathlib,tempfile
root=pathlib.Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('onstep_prepare',root/'drivers/onstep-priority/prepare_source.py')
module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
parser=argparse.ArgumentParser();parser.add_argument('--source-dir',type=pathlib.Path,required=True);args=parser.parse_args()
before=(args.source_dir/'lx200_OnStep.cpp').read_bytes()
with tempfile.TemporaryDirectory(prefix='astro-onstep-source-') as temporary:
    output=pathlib.Path(temporary)/'generated';counts=module.generate(args.source_dir,output)
    assert counts=={'OSUpdateRotator':6,'OSUpdateFocuser':13,'UpdateAlignErr':2,'ReadScopeStatus':21},counts
    cpp=(output/'lx200_OnStep.cpp').read_text();header=(output/'lx200_OnStep.h').read_text()
    assert 'AstroPollTask<bool> LX200_OnStep::AstroReadScopeStatus()' in cpp
    for name in ['ISNewSwitch','ISNewNumber']:
        _,_,_,body=module.function(cpp,name)
        assert body.index('AstroCancelPoll();')<body.index('if ')
    assert 'while (astroOSUpdateFocuser.next()) { co_yield 0; }' in cpp
    assert 'while (astroOSUpdateRotator.next()) { co_yield 0; }' in cpp
    assert 'while (astroUpdateAlignErr.next()) { co_yield 0; }' in cpp
    assert 'if (!isConnected()) AstroCancelPoll();' in cpp
    assert '~LX200_OnStep() { AstroCancelPoll(); }' in header
    assert 'ASTROBERRY_POLLING' in cpp and 'cooperative-v1' in cpp
    assert all(prop in cpp for prop in ('ASTROBERRY_FOCUS_MOVE','ASTROBERRY_FOCUS',':Fs%ld#',':Fg#',':Fu#',':Fi#',':Fm#'))
    assert all(cmd in cpp for cmd in (':FS%06d#',':FG#',':FQ#'))
    dispatch=module.function(cpp,'astroFocusCommand')[3]
    assert 'current==from' in dispatch and 'fabs(to-from)<=300' in dispatch
    assert not any(cmd in dispatch for cmd in (':FZ#',':FH#',':Fh#',':FS',':Fr'))
    update=module.function(cpp,'updateProperties')[3]
    assert 'setText("initializing")' in update and 'setText("ready")' not in update
    advance=cpp[cpp.index('void LX200_OnStep::AstroAdvancePoll()'):]
    assert advance.index('const bool success')<advance.index('setText("ready")')
    assert cpp.count('SetTimer(astroRestorePoll);')==2
    assert 'setCurrentPollingPeriod(m_RememberPollingPeriod);' not in cpp
    assert 'getLX200RA(PortFD, &currentRA) < 0 || getLX200DEC' not in cpp
    assert before==(args.source_dir/'lx200_OnStep.cpp').read_bytes()
    invalid=pathlib.Path(temporary)/'invalid';invalid.mkdir()
    (invalid/'lx200_OnStep.cpp').write_bytes(before+b'\n')
    try:module.generate(invalid,pathlib.Path(temporary)/'refused')
    except ValueError as error:assert 'hash mismatch' in str(error)
    else:raise AssertionError('different source revision accepted')
print('PASS pinned source, isolated generation, query checkpoints, command preemption, disconnect/destructor cancellation; NOT a compiled driver validation')
