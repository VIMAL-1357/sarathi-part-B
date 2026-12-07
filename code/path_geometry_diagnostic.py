"""Small endpoint-preserving internal-path perturbation, diagnostic copies only."""
import math


def offset_path(points,offset):
    if len(points)<2 or not math.isfinite(offset):
        raise ValueError('Need a finite offset and a nondegenerate path')
    distances=[0.]
    for a,b in zip(points,points[1:]):
        distances.append(distances[-1]+math.hypot(b[0]-a[0],b[1]-a[1]))
    if distances[-1]<=0:
        raise ValueError('Degenerate internal path')
    out=[]
    for i,(x,y) in enumerate(points):
        if i in (0,len(points)-1) or offset==0:
            out.append((x,y))
            continue
        a,b=points[i-1],points[i+1]
        dx,dy=b[0]-a[0],b[1]-a[1]
        norm=math.hypot(dx,dy)
        if norm==0:
            raise ValueError('Undefined local path normal')
        shift=offset*math.sin(math.pi*distances[i]/distances[-1])**2
        out.append((x-dy/norm*shift,y+dx/norm*shift))
    return out
