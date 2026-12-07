"""Compare JSON archives with live TraCI values without hiding physical differences."""
import math


def numeric_close(a,b,tolerance=1e-7):
    if isinstance(a,(int,float)) and isinstance(b,(int,float)):
        return math.isfinite(a) and math.isfinite(b) and abs(a-b)<=tolerance
    if isinstance(a,dict) and isinstance(b,dict):
        return a.keys()==b.keys() and all(numeric_close(a[k],b[k],tolerance) for k in a)
    if isinstance(a,(list,tuple)) and isinstance(b,(list,tuple)):
        return len(a)==len(b) and all(numeric_close(x,y,tolerance) for x,y in zip(a,b))
    return a==b
