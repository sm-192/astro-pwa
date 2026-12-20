"""Read-only explanations. These never authorize movement or clear faults."""
import math

def meridian_error(error):
    return error == 'Meridian Limit (W) Exceeded'

def mount_geometry_error(error):
    return meridian_error(error) or error in ['Below Horizon Limit','Above Overhead Limit']


def diagnostics(connected, ready, error, rotator, meridian):
    fault = error not in [None, 'None', 'No Error', 'No error', '']
    kind = 'meridian-limit' if fault and 'meridian' in str(error).lower() else 'controller-error' if fault else None
    if not connected:
        reason = 'disconnected'
    elif not ready:
        reason = 'initializing'
    elif fault and not mount_geometry_error(error):
        reason = kind
    elif not rotator['supported']:
        reason = 'not-advertised-or-incomplete'
    elif rotator['state'] == 'Alert':
        reason = 'driver-alert'
    else:
        reason = None
    limits = {}
    for name in ['East', 'West']:
        try:
            value = float(meridian.get(name))
            if math.isfinite(value):
                limits[name] = value
        except (ValueError, TypeError):
            pass
    return dict(controllerFault=kind, rotatorReason=reason,
                meridianLimitsMinutes=limits, recoveryImplemented=True,
                recoveryRequired=meridian_error(error))
