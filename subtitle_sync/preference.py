"""Shared model for a before-analysis subtitle appearance preference."""
from __future__ import annotations
from math import isfinite

MIN_OFFSET=-2.0
MAX_OFFSET=2.0
EXAMPLE_LENGTH=1.4
AXIS_START=-2.5
AXIS_END=4.0
STEP=.05


def snap_offset(seconds:float)->float:
    if not isfinite(seconds):return 0.0
    return round(max(MIN_OFFSET,min(MAX_OFFSET,round(seconds/STEP)*STEP)),2)


def description(offset:float)->str:
    value=snap_offset(offset)
    if value==0:return 'At the same time as speech'
    return f'{abs(value):.2f} s '+('before speech' if value<0 else 'after speech')


def pixel_for_time(time:float,left:float,right:float)->float:
    return left+(time-AXIS_START)/(AXIS_END-AXIS_START)*max(1,right-left)


def time_for_pixel(x:float,left:float,right:float)->float:
    return AXIS_START+(x-left)/max(1,right-left)*(AXIS_END-AXIS_START)


def offset_for_drag(origin:float,delta_px:float,left:float,right:float)->float:
    return snap_offset(origin+delta_px*(AXIS_END-AXIS_START)/max(1,right-left))
