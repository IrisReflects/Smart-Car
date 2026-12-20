from geometry import *
import re
from shapely.geometry import MultiPoint, Polygon
from PIL import Image,ImageDraw,ImageFont
def data(f,suffix):
 if Path(f).is_dir():return next(Path(f).glob('*.'+suffix)).read_text()
 z=zipfile.ZipFile(f)
 return z.read(next(i for i in z.namelist() if i.endswith('.'+suffix))).decode()
def gerber(f,ext):
 codes={};text=False;solid=False;ink=[];land=[];other=[];p=None;seq=[]
 def finish():
  if len(seq)>1:
   (ink if text else other).append(LineString(seq).buffer(radius))
  seq.clear()
 for t in data(f,ext).splitlines():
  if t.startswith('%ADD'):
   n,typ,par=re.match(r'%ADD(\d+)(\w+),([^*]+)',t).groups()
   codes[int(n)]=(typ,list(map(float,par.split('X'))))
  if t.startswith('G04 Text'):finish();text='Start' in t
  if t.startswith('G54'):
   finish();typ,par=codes[int(t[4:-1])];radius=par[0]/2
  if t=='G36*':finish();solid=True
  if t=='G37*':
   other.append(Polygon(seq).buffer(0));seq=[];solid=False
  if t[:3] not in ('G01','G02','G03'):continue
  x,y,i,j,d=re.match(r'G0[123]X(-?\d+)Y(-?\d+)(?:I(-?\d+)J(-?\d+))?D0([123])',t).groups()
  x,y=int(x)/1e5,-int(y)/1e5
  if d=='3':
   if typ=='C':g=Point(x,y).buffer(radius)
   elif typ=='O':
    u,v=par;dx=max(0,(u-v)/2);dy=max(0,(v-u)/2)
    g=LineString([(x-dx,y-dy),(x+dx,y+dy)]).buffer(min(u,v)/2)
   elif typ=='RoundRect' or typ=='Oval':
    _,u,v,h,k=par
    g=MultiPoint([(x+u,y-v),(x+h,y-k),(x-u,y+v),(x-h,y+k)]).convex_hull.buffer(radius)
   else:raise ValueError(typ)
   land.append(g)
  if d=='2':
   finish();seq=[(x,y)]
  if d=='1':
   if i is not None:
    u,v=seq[-1];h=u+int(i)/1e5;k=v-int(j)/1e5;r=math.hypot(u-h,v-k);a=math.atan2(v-k,u-h)
    da=(math.atan2(y-k,x-h)-a)%(2*math.pi)
    if t[:3]=='G03':da-=2*math.pi
    for z in range(1,25):seq.append((h+r*math.cos(a+da*z/25),k+r*math.sin(a+da*z/25)))
   seq.append((x,y))
 finish()
 return ink,other,land
def render(side,objs,mask,txt,to):
 P=54;canvas=Image.new('RGB',(98*P,55*P),'#F2F5F6');d=ImageDraw.Draw(canvas)
 def xy(x,y):return (round(((92-x if side==4 else x)+3)*P),round((y+5.5)*P))
 def poly(s,c):
  for g in getattr(s,'geoms',[s]):
   if g.area<=0:continue
   d.polygon([xy(x,y) for x,y in g.exterior.coords],fill=c)
   for h in g.interiors:d.polygon([xy(x,y) for x,y in h.coords],fill=bg)
 def hole(x,y,r,c):
  u,v=xy(x,y);d.ellipse((u-r*P,v-r*P,u+r*P,v+r*P),fill=c)
 def heading(x,y,s,h,col,anchor='lm'):
  d.text((x*P,y*P),s,font=ImageFont.truetype('C:/Windows/Fonts/msyhbd.ttc',round(h*P)),fill=col,anchor=anchor)
 bg='#0A4950'
 heading(3,2.7,'MiniCar R2    /    '+('正面丝印' if side==3 else '背面丝印'),1.55,'#143344')
 heading(95,2.8,('元件面俯视' if side==3 else '左右翻板后，从焊接面看')+'    ·    92 × 47 mm',1.02,'#23605B','rm')
 d.rounded_rectangle((3*P,5.5*P,95*P,52.5*P),radius=2*P,fill=bg)
 for g in objs:poly(g,'#D6EFEB')
 for g in mask:poly(g,'#F5C97F')
 for r,o in B.items():
  for x,y,s,h in o['pads'].values():
   if h:hole(x,y,h/2,'#091D27')
 for t in A:
  if t[0]=='VIA':hole(t[5]*M,-t[6]*M,t[7]*M/2,'#092F38')
  if t[0]=='PAD':hole(t[6]*M,-t[7]*M,1.2,'#F2F5F6')

 for g in txt:poly(g,'white')
 canvas.resize((2940,1650),Image.Resampling.LANCZOS).save(to)
def run(f,plan,output):
 refs,labels,pins=json.loads(Path(plan).read_text(encoding='utf-8-sig'))
 rows=[[r,*v,3] for r,v in refs.items()]+labels
 checks=[]
 for side,ext,maskext,fn in [(3,'GTO','GTS','top.png'),(4,'GBO','GBS','bottom.png')]:
  texts,graphics,_=gerber(f,ext)
  mask=gerber(f,maskext)[2]
  render(side,graphics,mask,texts,output/fn)
  objs=[r for r in rows if r[-1]==side]
  groups=[[] for r in objs]
  for g in texts:
   x,y=g.centroid.coords[0]
   idx=min(range(len(objs)),key=lambda j:math.hypot((x-objs[j][1])/max(1,len(objs[j][0])),y-objs[j][2]))
   groups[idx].append(g)
  missing=[r for r,g in zip(objs,groups) if not g]
  if missing:print('missing',missing)
  boxes=[unary_union(g).envelope for g in groups]
  target=unary_union(mask);art=unary_union(graphics)
  holes=unary_union([Point(t[5]*M,-t[6]*M).buffer(t[7]*M/2) for t in A if t[0]=='VIA'])
  limits=box(2,2,90,45).buffer(2)
  gap=dict(mask=100,graphic=100,text=100,hole=100,edge=100)
  for i,(row,s) in enumerate(zip(objs,boxes)):
   if s.is_empty:continue
   name,x,y,size,w,_=row
   first=min((s.distance(t),j) for j,t in enumerate(boxes) if i!=j and not t.is_empty)
   dist=[s.distance(target),s.distance(art) if graphics else 100,first[0],s.distance(holes),s.distance(limits.boundary)]
   for k,g in zip(gap,dist):gap[k]=round(min(gap[k],g),4)
   if min(dist[:3])<.15 or dist[3]<.045 or dist[4]<.35 or not limits.contains(s):
    print(name,x,y,[round(u,3) for u in dist],objs[first[1]][0],list(map(lambda t:round(t,3),s.bounds)))
  assert not missing and gap['mask']>.2 and gap['text']>.2 and gap['graphic']>.15 and gap['edge']>.4 and gap['hole']>.15
  if not graphics:gap['graphic']=None
  checks.append(dict(layer=side,count=len(objs),missing=missing,minimum_mm=gap))
  print(checks[-1])
 return checks

import csv
root=Path(__file__).resolve().parents[1]
B,A=load(root/'MiniCar-R2.epro')
old,t=load(root/'MiniCar-R2-before.epro')
def schematic(file):
 with zipfile.ZipFile(file) as z:
  rows=[json.loads(line) for line in z.read(next(i for i in z.namelist() if i.endswith('.esch'))).splitlines() if line]
  for r in rows:
   if r[:2]==['COMPONENT','e1']:r[2]='frame'
   if r[0]=='ATTR' and r[2]=='e1' and r[3] in ('Device','Symbol'):r[4]='frame'
  return rows
assert schematic(root/'MiniCar-R2.epro')==schematic(root/'MiniCar-R2-before.epro')
def protected(rows):
 return [r for r in rows if r[0]!='STRING' and not (r[0]=='ATTR' and r[7]=='Designator')]
assert protected(A)==protected(t)
assert len(B)==52 and set(B)==set(old)
for r,o in B.items():assert o['net']==old[r]['net'] and o['pos']==old[r]['pos'] and o['foot']==old[r]['foot']
plan=root/'checks/silkplan.json'
refs,labels,pins=json.loads(plan.read_text(encoding='utf-8-sig'))
for r,(x,y,h,w) in refs.items():
 q=B[r]['label']
 assert math.dist((x,y),(q[5]*M,-q[6]*M))<.001 and q[12:14]==[h,w] and q[17]%360==0 and q[10]==1
strings=[q for q in A if q[0]=='STRING']
assert len(labels)==len(strings)==87
for text,x,y,h,w,layer in labels:
 assert any(q[6]==text and q[3]==layer and math.dist((q[4]*M,-q[5]*M),(x,y))<.001 and q[8:10]==[h,w] for q in strings)
assert len(pins)==sum(len(o['pads']) for r,o in B.items() if r.startswith('J'))
for r,fn,no,n,title,x,y in pins:
 assert B[r]['net'][no]==n and math.dist((x,y),B[r]['pads'][no][:2])<.001
 for side in [3,4]:
  assert any(q[3]==side and q[6]==title and (abs(-q[5]*M-y)<.001 if r=='J7' else abs(q[4]*M-x)<.001) and math.dist((q[4]*M,-q[5]*M),(x,y))<6 for q in strings)
with (root/'pinout.csv').open('w',encoding='utf-8-sig',newline='') as f:
 w=csv.writer(f);w.writerow(['位号','功能','针脚','原网络','丝印','顶视X_mm','顶视Y_mm向下']);w.writerows(pins)
live=json.loads((root/'checks/native.json').read_text(encoding='utf-8-sig'))
assert live['drc']==[] and live['rat']['total']==0 and len(live['lines'])==423 and live['vias']==63 and live['pours']==2
results=run(root/'checks/layers',plan,root)
stats=dict(only_designator_attrs_and_strings_changed=True,refs=52,new_strings=len(strings),connector_pins=len(pins),DRC=live['drc'],unrouted=live['rat']['total'],geometry=results)
(root/'checks/verified.json').write_text(json.dumps(stats,indent=2),encoding='utf8')

