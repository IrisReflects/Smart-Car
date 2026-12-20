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
for n in ['VIA','POLY','PAD','POUR','FILL']:same(n)
for n in ['LAYER_PHYS','RULE']:same(n,1)
def read(f):return json.loads((root/'checks'/f).read_text(encoding='utf-8-sig'))
pre,live=read('before.json'),read('after.json')
assert [(x['name'],x['count']) for x in live['drc']]==[('Connection Error',44)]
assert [x['name'] for x in live['drc'][0]['list']]==['GND']
assert live['rat']['total']==42 and all(x['net']=='GND' for x in live['rat']['items'])
assert not live['pours'] and live['vias']==35 and len([i for i in live['stack']['layers'] if i['kind']=='copper'])==2
def xy(x,y):return x*M,-y*M
def trace(net,l,x,y,u,v,w):return (net,l,round(w*M,4),LineString([xy(x,y),xy(u,v)]))
tr=[trace(*i[3:10]) for i in a if i[0]=='LINE']
def key(g):return (*g[:3],*sorted(tuple(round(q,4) for q in p) for p in g[3].coords))
assert len(tr)==len(live['lines'])==386
for net,l,w,g in tr:
 assert any(net==t[1] and l==t[2] and abs(w-t[7]*M)<.00001 and g.hausdorff_distance(trace(*t[1:8])[3])<.00002 for t in live['lines'])
def copper(rows):
 out=collections.defaultdict(list)
 for n,l,w,g in rows: out[n,l,w].append(g.buffer(w/2,quad_segs=48))
 return {k:unary_union(v) for k,v in out.items()}
plan=copper([(n,l,w,LineString(p)) for _,n,l,w,p,_ in read('width-plan.json')])
actual=copper(tr)
assert set(plan)==set(actual)
for k,geom in plan.items():
 n,l,w=k
 fixed=unary_union([s for o in b.values() for p,(x,y,s,h) in o['pads'].items() if o['net'][p]==n and (h or l==1)])
 # Some same-net end caps lie inside the adjoining wider track.
 shared=unary_union([v.intersection(plan[key]) for key,v in actual.items() if key[:2]==(n,l) and key!=k])
 diff=geom.symmetric_difference(actual[k]).difference(fixed).difference(shared).area
 assert diff<.001,(k,diff)
def role(n,w):
 if n=='GND':return '地线保留'
 if n=='3V3':return '主干' if w==.8 else '支线'
 if n in ('VM','VBAT','FUSED'):return '动力电源'
 if n in ('AO1','AO2','BO1','BO2'):return '电机输出'
 if n=='SW':return '电感侧' if w==.8 else '自举侧'
 return '普通信号'
with (root/'widths.csv').open('w',encoding='utf-8-sig',newline='') as f:
 writer=csv.writer(f);writer.writerow(['网络','用途','层','线宽_mm','起点X_mm','向下Y_mm','终点X_mm','向下Y_mm','长度_mm'])
 for n,l,w,g in sorted(tr,key=key):
  if n in ('VM','VBAT','FUSED'):assert w==1.5
  elif n in ('AO1','AO2','BO1','BO2'):assert w==.8
  elif n=='3V3':assert w in (.3,.4,.8)
  elif n=='SW':assert w in (.35,.8) and l==1
  elif n=='GND':assert w==.254
  else:assert w==.25
  writer.writerow([n,role(n,w),'TOP' if l==1 else 'BOTTOM',w,*[round(v,4) for p in g.coords for v in p],round(g.length,4)])
# Independent planar connectivity check. Connect opposite layers only through plated holes.
nodes=[]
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
  assert n and n==net,(n,net,r,z)
  parent[find(i)]=find(j)
groups=collections.defaultdict(set)
for i,(n,l,s,r) in enumerate(nodes):
 if n:groups[n].add(find(i))
print('islands',[(k,len(v)) for k,v in groups.items() if len(v)>1])
assert all(len(v)==1 for k,v in groups.items() if k!='GND')
counts=collections.Counter((role(n,w),w) for n,l,w,g in tr)
mm={f'{k} {w} mm':[v,round(sum(g.length for n,l,w0,g in tr if w==w0 and role(n,w)==k),3)] for (k,w),v in counts.items()}
print(mm)
stats=dict(before_sha256=hashlib.sha256(before.read_bytes()).hexdigest(),after_sha256=hashlib.sha256(after.read_bytes()).hexdigest(),unchanged=['schematic_except_frame_IDs','components','pads','vias','outline','stack','rules'],segments=386,nets=len(groups),GND_islands=len(groups['GND']),other_disconnected=0,DRC={'GND':44,'other':0},segment_count_and_length_mm=mm)
(root/'checks/verified.json').write_text(json.dumps(stats,indent=2,ensure_ascii=False),encoding='utf8')
