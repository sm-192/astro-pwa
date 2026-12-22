"""Generate an isolated cooperative OnStep driver from the pinned upstream source.

Does not download/install/run anything. Refuses a different source revision.
Upstream license/comments remain in generated files; original files stay intact.
"""
import argparse,hashlib,pathlib,re,shutil

SOURCE_COMMIT='1384307f841b2914183a958343271c912f75ab65'
ARCHIVE_SHA256='6e0503d6102692377f88b933cb60c288284ef10b67c84be8eeb5eaadca98bb9b'
CPP_SHA256='36b15b4b6d1bf5ca1fdf30290229324696408909c29c11fd6d584348274b8de5'

def mask(source):
    return re.sub(r'//[^\n]*|/\*.*?\*/|"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'',lambda m:' '*len(m[0]),source,flags=re.S)

def function(source,name):
    match=re.search(r'(bool|int|IPState)\s+LX200_OnStep::'+re.escape(name)+r'\s*\([^)]*\)\s*\{',source)
    if not match:raise ValueError('missing upstream function: '+name)
    lexical=mask(source);start=source.index('{',match.start());depth=1;end=start+1
    while depth:
        if end>=len(source):raise ValueError('unbalanced source')
        depth+=(lexical[end]=='{')-(lexical[end]=='}');end+=1
    return match.start(),end,match[1],source[match.start():end]

def returns(source):
    # Rewrite code tokens only, preserving strings/comments and upstream logs.
    spans=list(re.finditer(r'\breturn\b',mask(source)))
    for m in reversed(spans):source=source[:m.start()]+'co_return'+source[m.end():]
    return source

def checkpoints(source):
    lines=source.splitlines(keepends=True);out=[];count=0
    for line in lines:
        code=mask(line).strip()
        if re.search(r'\b(getCommand\w*|getLX200RA|UpdateAlignStatus|PECStatus)\s*\(',code):
            previous=next((x.strip() for x in reversed(out) if mask(x).strip()),'')
            if re.match(r'^(if|for|while|else)\b.*\)\s*$',previous):raise ValueError('unbraced query guard')
            out.append(re.match(r'\s*',line)[0]+'co_yield 0; // allow queued INDI commands before the next serial transaction\n');count+=1
        out.append(line)
    return ''.join(out),count

WRAPPER='''bool LX200_OnStep::ReadScopeStatus()
{
    if (!isConnected()) { AstroCancelPoll(); return true; }
    if (!astroPollTask)
    {
        astroPollTask = AstroReadScopeStatus();
        astroPollTimer = IEAddTimer(1, [](void *p) { static_cast<LX200_OnStep *>(p)->AstroAdvancePoll(); }, this);
    }
    return true;
}

void LX200_OnStep::AstroCancelPoll()
{
    if (astroPollTimer >= 0) IERmTimer(astroPollTimer);
    astroPollTimer = -1;
    astroPollTask = {};
}

void LX200_OnStep::AstroAdvancePoll()
{
    astroPollTimer = -1;
    if (!isConnected()) { AstroCancelPoll(); return; }
    if (!astroPollTask) return;
    if (astroPollTask.next())
        astroPollTimer = IEAddTimer(1, [](void *p) { static_cast<LX200_OnStep *>(p)->AstroAdvancePoll(); }, this);
    else
    {
        const bool success = !astroPollTask.failed() && astroPollTask.result();
        astroPollTask = {};
        if (!success) { EqNP.setState(IPS_ALERT); EqNP.apply(); }
        else if (strcmp(astroPollingInfo[1].getText(), "initializing") == 0)
        {
            astroPollingInfo[1].setText("ready");
            astroPollingInfo.apply();
        }
    }
}
'''

def generate(source_dir,output_dir):
    source_dir=pathlib.Path(source_dir);output_dir=pathlib.Path(output_dir)
    if source_dir.resolve()==output_dir.resolve():raise ValueError('output must be isolated')
    raw=(source_dir/'lx200_OnStep.cpp').read_bytes()
    if hashlib.sha256(raw).hexdigest()!=CPP_SHA256:raise ValueError('upstream source hash mismatch')
    source=raw.decode('utf-8-sig');header=(source_dir/'lx200_OnStep.h').read_text(encoding='utf-8-sig')
    source=source.replace('RI::SetCapability(ROTATOR_CAN_ABORT | ROTATOR_CAN_HOME | ROTATOR_HAS_BACKLASH);','RI::SetCapability(ROTATOR_CAN_ABORT | ROTATOR_CAN_HOME | ROTATOR_HAS_BACKLASH | ROTATOR_CAN_SYNC);',1)
    header=header.replace('    private:\n','    private:\n        bool SyncRotator(double angle) override;\n',1)
    source+='''
#include <chrono>
bool LX200_OnStep::SyncRotator(double angle)
{
    // Zero only: rZ resets the current position and unparks AXIS3, never rC/hR.
    if (angle != 0 || !isConnected() || !OSRotator1) return false;
    // One ordered transaction: never flush pending rZ output before readback.
    std::unique_lock<std::mutex> guard(lx200CommsLock);
    tcflush(PortFD, TCIFLUSH);
    auto write = [this](const char *command) {
        int written = 0;
        return tty_write_string(PortFD, command, &written) == TTY_OK && written == (int)strlen(command);
    };
    auto query = [this, &write](const char *command, char *reply) {
        if (!write(command)) return false;
        const auto deadline = std::chrono::steady_clock::now() + std::chrono::seconds(1);
        for (int i = 0; i < RB_MAX_LEN - 1; i++) {
            char byte = 0; int received = 0;
            if (std::chrono::steady_clock::now() >= deadline || tty_read(PortFD, &byte, 1, 1, &received) != TTY_OK || received != 1) return false;
            if (byte == '#') { reply[i] = 0; return i > 0; }
            reply[i] = byte;
        }
        return false;
    };
    char status[RB_MAX_LEN] = {0};
    if (!query(":rT#", status) || status[0] != 'S' || strchr(status, 'D')) return false;
    if (!write(":rZ#")) return false;
    char error[RB_MAX_LEN] = {0};
    if (!query(":GE#", error) || (strcmp(error, "00") != 0 && strcmp(error, "0") != 0)) return false;
    char position[RB_MAX_LEN] = {0}; double actual = 0;
    if (!query(":rG#", position) || f_scansexa(position, &actual) || fabs(actual) > 0.1) return false;
    if (!query(":rT#", status) || status[0] != 'S' || strchr(status, 'D')) return false;
    GotoRotatorNP[0].setValue(actual); GotoRotatorNP.setState(IPS_OK); GotoRotatorNP.apply();
    return true;
}
'''
    a,b,_,body=function(source,'MoveRotator')
    old='if(setStandardProcedure(PortFD, cmd))'
    if old not in body:raise ValueError('rotator acknowledgement anchor changed')
    body=body.replace(old,'''const int astroRotatorResult = setStandardProcedure(PortFD, cmd);
    astroRotatorCommand[0].setText(astroRotatorResult == 0 ? "accepted" : "rejected");
    astroRotatorCommand[1].setText(std::to_string(astroRotatorResult).c_str());
    astroRotatorCommand[2].setText("unavailable");
    if (astroRotatorResult != 0)
    {
        char astroError[RB_MAX_LEN] = {0};
        const int astroErrorLength = getCommandSingleCharErrorOrLongResponse(PortFD, astroError, ":GE#");
        if (astroErrorLength > 0 && astroError[0] && strspn(astroError, "0123456789") == strlen(astroError))
            astroRotatorCommand[2].setText(astroError);
    }
    astroRotatorCommand.apply();
    if(astroRotatorResult == 0)''')
    old='snprintf(cmd, sizeof(cmd), ":rS%.03d:%02d:%02d#", d, m, s);'
    if old not in body:raise ValueError('rotator sign anchor changed')
    body=body.replace(old,'snprintf(cmd, sizeof(cmd), ":rS%s%03d:%02d:%02d#", angle < 0 ? "-" : "", std::abs(d), std::abs(m), std::abs(s));')
    source=source[:a]+body+source[b:]
    old='setCurrentPollingPeriod(m_RememberPollingPeriod);'
    if source.count(old)!=2:raise ValueError('polling restore anchors changed')
    source=source.replace(old,'''const uint32_t astroRestorePoll = m_RememberPollingPeriod > 0 ? m_RememberPollingPeriod : (getPollingPeriod() > 0 ? getPollingPeriod() : 1000);
            setCurrentPollingPeriod(astroRestorePoll);
            SetTimer(astroRestorePoll);''')
    output_dir.mkdir(parents=True,exist_ok=True);generated=[];counts={}
    for name in ['OSUpdateRotator','OSUpdateFocuser','UpdateAlignErr','ReadScopeStatus']:
        a,b,result,body=function(source,name)
        cloned=returns(body)
        cloned=re.sub(r'^(bool|int)\s+LX200_OnStep::'+name+r'\s*\(',f'AstroPollTask<{result}> LX200_OnStep::Astro{name}(',cloned,count=1)
        if name=='OSUpdateRotator':
            opening=cloned.index('{')+1
            cloned=cloned[:opening]+'''
    if (OSRotator1)
    {
        double astroStep = 0;
        char astroStepResponse[RB_MAX_LEN] = {0};
        if (getCommandDoubleResponse(PortFD, &astroStep, astroStepResponse, ":rD#") > 1 && astroStep > 0 && astroStep <= 180)
        { astroRotatorStep[0].setValue(astroStep); astroRotatorStep.apply(); }
    }
'''+cloned[opening:]
        if name=='ReadScopeStatus':
            old='if (getLX200RA(PortFD, &currentRA) < 0 || getLX200DEC(PortFD, &currentDEC) < 0)'
            if old not in cloned:raise ValueError('RA/DEC anchor changed')
            cloned=cloned.replace(old,'const int astroRA = getLX200RA(PortFD, &currentRA);\n            co_yield 0;\n            const int astroDEC = astroRA < 0 ? -1 : getLX200DEC(PortFD, &currentDEC);\n            if (astroRA < 0 || astroDEC < 0)')
            for child in ['OSUpdateRotator','OSUpdateFocuser','UpdateAlignErr']:
                call=re.search(r'^([ \t]*)([^\n]*\b'+child+r'\(\)[^\n]*)$',cloned,re.M)
                if not call:raise ValueError('missing helper call '+child)
                indent=call[1];variable='astro'+child
                prelude=(indent+'auto '+variable+' = Astro'+child+'();\n'+indent+'while ('+variable+'.next()) { co_yield 0; }\n'+indent+'if ('+variable+'.failed()) co_return false;\n')
                cloned=cloned[:call.start()]+prelude+indent+call[2].replace(child+'()',variable+'.result()')+cloned[call.end():]
            source=source[:a]+WRAPPER+source[b:]
        if name=='OSUpdateFocuser':
            opening=cloned.index('{')+1
            cloned=cloned[:opening]+'\n'+pathlib.Path(__file__).with_name('focus_poll.inc').read_text() + cloned[opening:]
        cloned,count=checkpoints(cloned);counts[name]=count;generated.append(cloned)
        header=header.replace('    private:\n',f'    private:\n        AstroPollTask<{result}> Astro{name}();\n',1)
    for name in ['ISNewSwitch','ISNewNumber']:
        a,b,_,body=function(source,name);opening=body.index('{')+1
        source=source[:a]+body[:opening]+'\n    AstroCancelPoll(); // discard stale polling before any command\n'+body[opening:]+source[b:]
    a,b,_,body=function(source,'updateProperties');opening=body.index('{')+1
    body=body[:opening]+'\n    if (!isConnected()) AstroCancelPoll();\n    if (isConnected()) { astroPollingInfo[1].setText("initializing"); defineProperty(astroPollingInfo); defineProperty(astroRotatorCommand); defineProperty(astroRotatorStep); }\n    else { deleteProperty(astroPollingInfo.getName()); deleteProperty(astroRotatorCommand.getName()); deleteProperty(astroRotatorStep.getName()); }\n'+body[opening:]
    end=body.rfind('return true;')
    if end<0:raise ValueError('updateProperties return anchor changed')
    # Readiness is published only after a successful hardware polling cycle.
    # updateProperties can still contain the position from the previous connection.
    source=source[:a]+body+source[b:]
    a,b,_,body=function(source,'initProperties');end=body.rfind('return true;')
    if end<0:raise ValueError('initProperties return anchor changed')
    info='astroPollingInfo[0].fill("MODE", "Mode", "cooperative-v1");\n    astroPollingInfo[1].fill("STATE", "State", "disconnected");\n    astroPollingInfo.fill(getDeviceName(), "ASTROBERRY_POLLING", "Polling", OPTIONS_TAB, IP_RO, 0, IPS_OK);\n    '
    info+='astroRotatorCommand[0].fill("RESULT", "Command result", "none");\n    astroRotatorCommand[1].fill("TRANSPORT", "Transport result", "none");\n    astroRotatorCommand[2].fill("FIRMWARE_ERROR", "Firmware error", "unavailable");\n    astroRotatorCommand.fill(getDeviceName(), "ASTROBERRY_ROTATOR_COMMAND", "Rotator command diagnostic", OPTIONS_TAB, IP_RO, 0, IPS_OK);\n    '
    info+='astroRotatorStep[0].fill("DEGREES", "Degrees per step", "%g", 0, 180, 0, 0);\n    astroRotatorStep.fill(getDeviceName(), "ASTROBERRY_ROTATOR_STEP", "Rotator resolution", OPTIONS_TAB, IP_RO, 0, IPS_OK);\n    '
    source=source[:a]+body[:end]+info+body[end:]+source[b:]
    if '~LX200_OnStep() {}' not in header:raise ValueError('destructor anchor changed')
    header=header.replace('~LX200_OnStep() {}','~LX200_OnStep() { AstroCancelPoll(); }')
    header='#include "astro_poll_task.hpp"\n'+header
    header=header.replace('    private:\n','    private:\n        void AstroCancelPoll();\n        void AstroAdvancePoll();\n        AstroPollTask<bool> astroPollTask;\n        int astroPollTimer = -1;\n        INDI::PropertyText astroPollingInfo {2};\n        INDI::PropertyText astroRotatorCommand {3};\n        INDI::PropertyNumber astroRotatorStep {1};\n',1)
    header=header.replace('    private:\n','''    private:
        INDI::PropertyNumber astroFocus {15}, astroFocusMove {4};
        bool astroReadNv = false;
        void astroFocusInit();
        bool astroFocusRead(const char*, double&, bool nv=false);
        bool astroFocusCommand(double[],char*[],int);
''',1)
    source='static long long focusMs();\n'+source
    source=source.replace('astroPollingInfo[0].fill(', 'astroFocusInit();\n    astroPollingInfo[0].fill(',1)
    source=source.replace('defineProperty(astroRotatorStep);','''defineProperty(astroRotatorStep);
        astroReadNv=false;
        for (int i=0; i<15; ++i) astroFocus[i].setValue(0);
        astroFocus[5].setValue(focusMs());
        astroFocus.setState(IPS_IDLE); astroFocusMove.setState(IPS_IDLE);
        defineProperty(astroFocus); defineProperty(astroFocusMove);''',1)
    source=source.replace('deleteProperty(astroRotatorStep.getName());','deleteProperty(astroRotatorStep.getName()); deleteProperty(astroFocus.getName()); deleteProperty(astroFocusMove.getName());',1)
    a,b,_,body=function(source,'ISNewNumber')
    opening=body.index('discard stale polling before any command')+len('discard stale polling before any command')
    source=source[:a]+body[:opening]+'''
    if (dev && !strcmp(dev,getDeviceName()) && astroFocusMove.isNameMatch(name))
        return astroFocusCommand(values,names,n);
'''+body[opening:]+source[b:]
    source+='\n'+pathlib.Path(__file__).with_name('focus_steps.inc').read_text()
    source+='\n// Astroberry cooperative polling; original command methods remain synchronous.\n'+'\n\n'.join(generated)+'\n'
    (output_dir/'lx200_OnStep.cpp').write_text(source,encoding='utf-8')
    (output_dir/'lx200_OnStep.h').write_text(header,encoding='utf-8')
    shutil.copy2(pathlib.Path(__file__).with_name('astro_poll_task.hpp'),output_dir/'astro_poll_task.hpp')
    (output_dir/'astro_onstep_main.cpp').write_text('#include "lx200_OnStep.h"\nstatic LX200_OnStep astroberryOnStep;\n',encoding='utf-8')
    return counts

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--source-dir',required=True);parser.add_argument('--output-dir',required=True)
    args=parser.parse_args();print(generate(args.source_dir,args.output_dir))
