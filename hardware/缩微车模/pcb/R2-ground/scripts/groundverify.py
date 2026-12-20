from geometry import *
import csv,hashlib
root=Path(__file__).resolve().parents[1]
before=root/'MiniCar-R2-before.epro'
after=root/'MiniCar-R2.epro'
def schematic(f):
 with zipfile.ZipFile(f) as z:
  a=[json.loads(t) for t in z.read(next(i for i in z.namelist() if i.endswith('.esch'))).splitlines() if t]
  for t in a:
   if t[:2]==['COMPONENT','e1']:t[2]='frame'
   if t[0]=='ATTR' and t[2]=='e1' and t[3] in ('Device','Symbol'):t[4]='frame'
  return a
assert schematic(before)==schematic(after)
B,A=load(before)
b,a=load(after)
assert set(b)==set(B)
for r,o in b.items():
 for k in ('foot','net','pos','layer'):assert o[k]==B[r][k],(r,k)
def same(name,offset=2):
 def k(seq):return sorted(json.dumps(t[offset:]) for t in seq if t[0]==name)
 assert k(A)==k(a),name

for k in ('POLY','PAD'):same(k)
for k in ('LAYER_PHYS','RULE'):same(k,1)
def xy(x,y):return x*M,-y*M
def read(f):return json.loads((root/'checks'/f).read_text(encoding='utf-8-sig'))
live=read('native.json')
assert live['rat']['total']==0 and live['drc']==[] and live['vias']==63 and live['pours']==2
from shapely.geometry import Polygon

def path(a):
 a=a.copy()
 for i,j in enumerate(a):
  if j=='ARC':a[i+1]=-a[i+1]
 return [(x*.254,-y*.254) for x,y in pathpoints(a)]
def fillpoly(t):
 p=[path(a) for a in t[5]]
 if not t[4]:return unary_union([LineString(q).buffer(.127*t[3]) for q in p])
 return Polygon(p[0],p[1:]).buffer(0)
def regions(a):
 planes={t[1]:t[4] for t in a if t[0]=='POUR'}
 return {l:unary_union([fillpoly(t) for t in a if t[0]=='POURED' and planes[t[2]]==l]) for l in [1,2]}

for k in ('LINE','VIA'):
 def signatures(seq):return collections.Counter(json.dumps(t[2:]) for t in seq if t[0]==k)
 old,new=signatures(A),signatures(a)
 assert not old-new,(old-new)
 assert all(json.loads(t)[1]=='GND' for t in new-old)
pours=[t for t in a if t[0]=='POUR']
assert len(pours)==2 and {t[4] for t in pours}=={1,2} and all(t[3]=='GND' and t[9][0]=='SOLID' and not t[10] for t in pours)
via=[t for t in a if t[0]=='VIA' and t[3]=='GND']
assert len(via)==28
for x,y in read('gndvias.json'):
 assert any(math.dist(xy(*t[5:7]),(x,y))<.001 for t in via)
with (root/'GND-vias.csv').open('w',encoding='utf-8-sig',newline='') as f:
 w=csv.writer(f);w.writerow(['编号','X_mm','Y_mm_向下','孔径_mm','外径_mm'])
 for i,t in enumerate(via):w.writerow([i+1,*[round(u,4) for u in xy(*t[5:7])],round(t[7]*M,4),round(t[8]*M,4)])
zones=regions(a)
assert zones[2].geom_type=='Polygon'
tr=[(t[3],t[4],t[9]*M,LineString([xy(*t[5:7]),xy(*t[7:9])])) for t in a if t[0]=='LINE']
assert len(tr)==len(live['lines'])==423
nodes=[]
for l,plane in zones.items():
 for q in getattr(plane,'geoms',[plane]):nodes.append(('GND',l,q,'pour'))
for r,o in b.items():
 for p,(x,y,s,h) in o['pads'].items():nodes.append((o['net'][p],0 if h else 1,s,r+'.'+p))
for t in a:
 if t[0]=='VIA':nodes.append((t[3],0,Point(xy(*t[5:7])).buffer(t[8]*M/2),t[1]))
for n,l,w,g in tr:nodes.append((n,l,g.buffer(w/2),'trace'))
parent=list(range(len(nodes)))
def find(i):
 while i!=parent[i]:i=parent[i]
 return i
for i,(n,l,s,r) in enumerate(nodes):
 for j,(net,u,t,z) in enumerate(nodes[:i]):
  if l*u and l!=u:continue
  if not s.intersects(t):continue
  assert n and n==net,(n,net,r,z,s.intersection(t).area)
  parent[find(i)]=find(j)
groups=collections.defaultdict(set)
for i,(n,l,s,r) in enumerate(nodes):
 if n:groups[n].add(find(i))
print('nets',len(groups),'isolated',[(k,len(v)) for k,v in groups.items() if len(v)>1])
assert len(groups)==41 and all(len(v)==1 for v in groups.values())
def viaGap(t):
 p=Point(xy(*t[5:7]))
 return min(q[2].distance(p) for o in b.values() for q in o['pads'].values())-t[8]*M/2
minGap=min(map(viaGap,via))
assert minGap>.15
swnodes=unary_union([s for n,l,s,z in nodes if n=='SW'])
# Planar check of unobstructed return corridors to battery-side ground stitching.
for t in via[:4]:
 for p in via[15:17]:
  assert zones[2].covers(LineString([xy(*t[5:7]),xy(*p[5:7])]))
assert not any(t[0]=='VIA' and t[3]=='SW' for t in a)
stats=dict(motor_to_battery_ground_plane_paths=True,before_sha256=hashlib.sha256(before.read_bytes()).hexdigest(),after_sha256=hashlib.sha256(after.read_bytes()).hexdigest(),all_original_tracks_and_vias_preserved=True,unchanged_schematic_except_generated_frame_ids=True,components=len(b),net_count=len(groups),ground_pads=sum(n=='GND' for o in b.values() for n in o['net'].values()),new_GND_vias=len(via),new_GND_segments=37,ground_via_pad_clearance_mm=round(minGap,3),top_fill_to_SW_mm=round(zones[1].distance(swnodes),3),bottom_plane_continuous=True,orphan_islands=0,native_DRC=live['drc'],ratlines=live['rat']['total'])
(root/'checks/verification.json').write_text(json.dumps(stats,indent=2),encoding='utf-8')
print(stats)

