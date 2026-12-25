// OnStepX focuser. Included in LX200_OnStep.cpp, using its single serial owner.
#include <chrono>
#include <cmath>
#include <cstdlib>
#include <cstring>

static long long focusMs()
{
    using namespace std::chrono;
    return duration_cast<milliseconds>(steady_clock::now().time_since_epoch()).count();
}

bool LX200_OnStep::astroFocusRead(const char *cmd, double &value, bool nv)
{
    char reply[RB_MAX_LEN] = {};
    if (getCommandSingleCharErrorOrLongResponse(PortFD, reply, cmd) < 2) return false;
    char *end = nullptr;
    value = strtod(reply, &end);
    return end != reply && std::isfinite(value) && *end == (nv ? ',' : 0);
}

void LX200_OnStep::astroFocusInit()
{
    const char *fields[] = {"POSITION","MINIMUM","MAXIMUM","UM_PER_STEP","RATE","SESSION","STAMP",
                            "NV_SCALE","MICROSTEPS","GOTO_STEPS","HOLD","RUN","GOTO_MA","DECAY","GOTO_DECAY"};
    for (int i=0; i<15; ++i)
        astroFocus[i].fill(fields[i],fields[i],"%.10g",-1e7,1e13,0,0);
    astroFocus.fill(getDeviceName(),"ASTROBERRY_FOCUS","Axis 4 (steps)",FOCUS_TAB,IP_RO,0,IPS_IDLE);
    const char *inputs[] = {"FROM","TARGET","SESSION","TOKEN"};
    for (int i=0; i<4; ++i)
        astroFocusMove[i].fill(inputs[i],inputs[i],"%.0f",0,1e13,1,0);
    astroFocusMove.fill(getDeviceName(),"ASTROBERRY_FOCUS_MOVE","Axis 4 target (steps)",FOCUS_TAB,IP_RW,0,IPS_IDLE);
}

bool LX200_OnStep::astroFocusCommand(double values[], char *names[], int n)
{
    double args[4] = {};
    unsigned seen = 0;
    for (int i=0; i<n; ++i)
        for (int j=0; j<4; ++j)
            if (strcmp(names[i],astroFocusMove[j].getName())==0 &&
                std::isfinite(values[i]) && values[i]>=0 && values[i]<=1e13 && floor(values[i])==values[i])
            { args[j]=values[i]; seen |= 1u<<j; }
    const auto from=args[0], to=args[1];
    bool ok = n==4 && seen==15 && isConnected() && !isSimulation() &&
        astroFocus.getState()==IPS_OK && astroFocusMove.getState()!=IPS_BUSY &&
        args[2]==astroFocus[5].getValue() && args[3]>0 && args[3]!=astroFocusMove[3].getValue() &&
        focusMs()-astroFocus[6].getValue()<10000 &&
        from==astroFocus[0].getValue() && to>=astroFocus[1].getValue() && to<=astroFocus[2].getValue() &&
        to!=from && fabs(to-from)<=300 && FocusAbsPosNP.getState()!=IPS_BUSY &&
        FocusRelPosNP.getState()!=IPS_BUSY;
    // Recheck selected axis, state and position at dispatch. No relative replay.
    char reply[RB_MAX_LEN] = {};
    double current = 0;
    if (ok) ok = OSFocuser1 && getCommandSingleCharResponse(PortFD,reply,":FA#")==1 && reply[0]=='1' &&
        getCommandSingleCharErrorOrLongResponse(PortFD,reply,":FT#")==3 && reply[0]=='S' &&
        reply[1]>='1' && reply[1]<='5' &&
        astroFocusRead(":Fg#",current) && current==from;
    if (ok)
    {
        char cmd[40];
        snprintf(cmd,sizeof(cmd),":Fs%ld#",long(to));
        ok = getCommandSingleCharResponse(PortFD,reply,cmd)==1 && reply[0]=='1';
    }
    if (astroFocusMove.getState()!=IPS_BUSY)
    {
        if (seen==15) for (int j=0; j<4; ++j) astroFocusMove[j].setValue(args[j]);
        astroFocusMove.setState(ok ? IPS_BUSY : IPS_ALERT);
        astroFocusMove.apply();
        if (ok)
        {
            astroFocus.setState(IPS_BUSY);
            astroFocus.apply();
            FocusAbsPosNP.setState(IPS_BUSY);
            FocusAbsPosNP.apply();
        }
    }
    return true;
}
