from pathlib import Path
import sys,zipfile,json,math,itertools,collections
from shapely.geometry import box,Point,LineString
from shapely.affinity import rotate
from shapely.ops import unary_union
M=.0254
def parse(path):
 z=zipfile.ZipFile(path);assert not z.testzip()
 def rows(k):return [json.loads(x) for x in z.read(k).splitlines() if x]
 a=rows(next(k for k in z.namelist() if k.endswith('.epcb')))
 at={(x[3],x[7]):x for x in a if x[0]=='ATTR'}
 board={}
 for k in (i for i in a if i[0]=='COMPONENT'):
  key=k[1];r=at[key,'Designator'][8];foot=at[key,'Footprint'][8]
  board[r]=dict(pos=(k[4]*M,-k[5]*M,k[6]),fp=rows('FOOTPRINT/'+foot+'.efoo'),foot=foot,layer=k[3],label=at[key,'Designator'],net={n[2]:n[3] for n in a if n[0]=='PAD_NET' and n[1]==key})
 return board,a
def pathpoints(a):
 if a[0]=='CIRCLE':return list(Point(a[1:3]).buffer(a[3]).exterior.coords)
 pts=[tuple(a[:2])];i=2
 while i<len(a):
  if a[i]=='L':i+=1
  if a[i]=='ARC':
   g=-math.radians(a[i+1]);x,y=pts[-1];u,v=a[i+2:i+4];i+=4
   k=0.5/math.tan(g/2);cx=(x+u)*.5-(v-y)*k;cy=(y+v)*.5+(u-x)*k
   for j in range(1,19):
    q=g*j/18;pts.append((cx+math.cos(q)*(x-cx)-math.sin(q)*(y-cy),cy+math.sin(q)*(x-cx)+math.cos(q)*(y-cy)))
  else:pts.append(tuple(a[i:i+2]));i+=2
 return pts
sizes={'U2':(7,7),'U1':(2.9,1.6),'U3':(8.2,5.6),'TP':(2,2),'J4':(10.16,2.54),'J5':(7.62,2.54),'J6':(10.16,2.54),'J7':(15.24,2.54),'J8':(10.16,2.54),'J9':(10.16,2.54)}
def geom(r,o):
 x,y,deg=o['pos'];co,si=math.cos(math.radians(deg)),math.sin(math.radians(deg))
 def xy(i,j):return x+M*(i*co+j*si),y+M*(j*co-i*si)
 pads={};silk=[];body=[]
 for t in o['fp']:
  if t[0]=='PAD':
   u,v=xy(t[6],-t[7]);kind,w,h=t[10][:3];w*=M;h*=M
   if kind in ('ELLIPSE','OVAL'):
    dx=max(w-h,0)/2;dy=max(h-w,0)/2
    shape=LineString([(u-dx,v-dy),(u+dx,v+dy)]).buffer(min(w,h)/2)
   else:shape=box(u-w/2,v-h/2,u+w/2,v+h/2)
   pads[t[5]]=(u,v,rotate(shape,-deg-t[8],origin=(u,v)),t[9][1]*M if t[4]==12 else 0)
  if t[0]=='POLY' and t[4] in (3,48):
   pts=[xy(*q) for q in pathpoints(t[6])]
   if t[4]==3:silk.append((pts,t[5]*M))
   else:body.extend(pts)
 if r in sizes or r.startswith('TP'):
  w,h=sizes.get(r,sizes['TP']);body.extend(rotate(box(x-w/2,y-h/2,x+w/2,y+h/2),-deg).exterior.coords)
 if not body:body=[p for pts,_ in silk for p in pts]
 if not body:raise ValueError(r)
 bb=LineString(body).envelope
 area=unary_union([bb]+[i[2] for i in pads.values()]).envelope
 outer=unary_union([area]+[LineString(p).buffer(w/2) for p,w in silk]).envelope
 o.update(pads=pads,area=area,outer=outer,body=bb,silk=silk)
def load(path):
 b,a=parse(path)
 for r,o in b.items():geom(r,o)
 return b,a
def clearance(b):
 def pairs(key):return sorted((round(b[r][key].distance(b[t][key]),3),r,t) for r,t in itertools.combinations(b,2))
 edge=box(2,2,90,45).buffer(2)
 holes=[Point(x,y).buffer(2.3) for x in (3.2,88.8) for y in (3.1,43.9)]
 return {'part':pairs('area')[:12],'outer':pairs('outer')[:12],'edge':sorted((round(q['area'].distance(edge.boundary),3),r) for r,q in b.items())[:5],'fastener':sorted((round(q['area'].distance(h),3),r) for h in holes for r,q in b.items())[:5]}
if __name__=='__main__':
 b,a=load(sys.argv[1]);print(clearance(b))
 for r in sorted(b):
  o=b[r];print(r,*[round(i,2) for i in o['outer'].bounds])

