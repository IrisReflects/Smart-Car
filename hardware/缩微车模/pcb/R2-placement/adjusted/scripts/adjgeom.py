from geometry import *
from shapely.geometry import MultiPoint
def shape(o,r):
 geom(r,o)
 # reconstruct the oriented body from the footprint or nominal package
 x,y,deg=o['pos']
 if r in sizes or r.startswith('TP'):
  w,h=sizes.get(r,sizes['TP'])
  body=rotate(box(x-w/2,y-h/2,x+w/2,y+h/2),-deg,origin=(x,y))
 elif deg%90:
  pp=[q for i in o['fp'] if i[0]=='POLY' and i[4]==48 for q in pathpoints(i[6])]
  assert pp
  body=rotate(MultiPoint([(x+u*M,y+v*M) for u,v in pp]).convex_hull,-deg,origin=(x,y))
 else:body=o['body']
 o['body']=body
 o['area']=unary_union([body]+[q[2] for q in o['pads'].values()]).convex_hull
 o['outer']=unary_union([o['area']]+[LineString(p).buffer(w/2) for p,w in o['silk']]).convex_hull
def label(o,r):
 l=o['label'];x,y,h=l[5]*M,-l[6]*M,l[12]*M
 w=len(r)*h*.40
 return rotate(box(x-w,y-.6*h,x+w,y+.6*h),-l[17])
def state(b,pos,tags):
 for r,o in b.items():
  if r in pos:o['pos']=pos[r]
  if r in tags:
   x,y,*s=tags[r];l=o['label'];l[5],l[6],l[12],l[17]=x/M,-y/M,(s or [30])[0],0
  shape(o,r)
 return b
if __name__=='__main__':
 root=Path(__file__).resolve().parents[1]
 b,a=load(root/'MiniCar-R2.epro')
 u=b['U2']
 pts={n:o['pads'][i][:2] for r,o in b.items() if r in ('J6','J7','J8','J9') for i,n in o['net'].items() if n not in ('3V3','GND')}
 results={}
 for deg in range(0,360,45):
  u['pos']=[*u['pos'][:2],deg]
  shape(u,'U2')
  lines={n:LineString([u['pads'][i][:2],pts[n]]) for i,n in u['net'].items() if n in pts}
  results[deg]={'direct_mm':round(sum(t.length for t in lines.values()),2),'crossings':[pair for pair in itertools.combinations(lines,2) if lines[pair[0]].crosses(lines[pair[1]])]}
 print(results[45])
 (root/'checks/angles.json').write_text(json.dumps(results,indent=2))

