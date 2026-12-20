"""Sweep one repeating tooth interval using the generated trapezoidal profiles in mm."""
from math import pi, cos, sin
from pathlib import Path
from shapely.geometry import Polygon
P={s.split()[0]:float(s.split()[1]) for s in Path('params.tsv').read_text('utf-8').splitlines()[1:] if s.strip()}
def gear(z,x,phase):
    root=P['Module']*(z/2-P['GearDed'])
    tip=P['Module']*(z/2+P['GearAdd'])
    h,k=P['GearHalfIn'],P['GearHalfOut']
    return Polygon([(x+r*cos(a),r*sin(a)) for i in range(z)
        for q,r in [(-h,root),(-k,tip),(k,tip),(h,root)] for a in [phase+2*pi*(i+q)/z]])
p,g=int(P['Zp']),int(P['Zg'])
assert p%2==0 and g%2==1
N=720
for side in [-1,1]:
    results=[]
    for i in range(N+1):
        a=i*2*pi/p/N
        b=(pi/g if side==-1 else 0)-a*p/g
        small=gear(p,0,a)
        big=gear(g,side*P['Base']/2,b)
        results.append((small.intersection(big).area,small.distance(big)))
    print('side',side,'samples',len(results),'max overlap mm2',max(s for s,d in results),'min separation mm',min(d for s,d in results))
    assert max(s for s,d in results)<1e-8
print('PASS')
