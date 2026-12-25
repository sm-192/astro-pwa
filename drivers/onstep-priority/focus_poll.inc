    // Probe the selected focuser with getters only. A version string does
    // not establish whether the controller understands step units.
    if (OSFocuser1)
    {
        char reply[RB_MAX_LEN] = {};
        int axis = getCommandSingleCharResponse(PortFD,reply,":FA#");
        bool ok = axis==1 && reply[0]=='1';
        if (ok && !astroReadNv)
        {
            const int params[] = {1,5,6,7,8,9,10,11};
            for (int i=0; i<8; ++i)
            {
                co_yield 0;
                char cmd[32];
                snprintf(cmd,sizeof(cmd),":GXA4,%d#",params[i]);
                double v = 0;
                if (!astroFocusRead(cmd,v,true)) break;
                astroFocus[7+i].setValue(v);
            }
            astroReadNv=true;
        }
        double pos=0,low=0,high=0,unit=0,maxMicrons=0;
        co_yield 0;
        ok = ok && astroFocusRead(":Fu#",unit) && unit>=0.001 && unit<=1000;
        co_yield 0;
        ok = ok && astroFocusRead(":Fi#",low) && low>=0 && floor(low)==low;
        co_yield 0;
        ok = ok && astroFocusRead(":Fm#",high) && high>low && high<=1e7 && floor(high)==high;
        // Detect controllers aliasing :Fm# (steps) to :FM# (microns).
        // Both limits round to integers and :Fu# has five decimal places.
        co_yield 0;
        ok = ok && astroFocusRead(":FM#",maxMicrons) && maxMicrons>0 &&
             floor(maxMicrons)==maxMicrons &&
             fabs(high*unit-maxMicrons)<=0.5*(unit+1)+high*0.0000051;
        co_yield 0;
        ok = ok && astroFocusRead(":Fg#",pos) && pos>=low && pos<=high && floor(pos)==pos;
        int status = getCommandSingleCharErrorOrLongResponse(PortFD,reply,":FT#");
        ok = ok && status==3 && (reply[0]=='S'||reply[0]=='M') && reply[1]>='1' && reply[1]<='5';
        // The last step can land between Fg and FT. Only for an accepted
        // command, confirm a mismatched stopped sample before publishing it.
        // Never repeat Fs or promote an explicit refusal to success.
        if (ok && astroFocusMove.getState()==IPS_BUSY && reply[0]=='S' &&
            pos!=astroFocusMove[1].getValue())
        {
            co_yield 0;
            ok = astroFocusRead(":Fg#",pos) && pos>=low && pos<=high && floor(pos)==pos;
            co_yield 0;
            status = getCommandSingleCharErrorOrLongResponse(PortFD,reply,":FT#");
            ok = ok && status==3 && (reply[0]=='S'||reply[0]=='M') && reply[1]>='1' && reply[1]<='5';
        }
        if (ok)
        {
            astroFocus[0].setValue(pos);
            astroFocus[1].setValue(low);
            astroFocus[2].setValue(high);
            astroFocus[3].setValue(unit);
            astroFocus[4].setValue(reply[1]-'0');
            astroFocus[6].setValue(focusMs());
        }
        astroFocus.setState(!ok ? IPS_ALERT : reply[0]=='M' ? IPS_BUSY : IPS_OK);
        astroFocus.apply();
        if (astroFocusMove.getState()==IPS_BUSY && astroFocus.getState()!=IPS_BUSY)
        {
            astroFocusMove.setState(ok && pos==astroFocusMove[1].getValue() ? IPS_OK : IPS_ALERT);
            astroFocusMove.apply();
        }
    }
