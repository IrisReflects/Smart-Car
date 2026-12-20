from geometry import *
import csv,hashlib
root=Path(__file__).resolve().parents[1]
checks=root/'checks'
file=root/'MiniCar-R2.epro'
def read(n):return json.loads((checks/n).read_text(encoding='utf8'))
def digest(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def records(z,ext):
 paths=[p for p in z.namelist() if p.endswith(ext)]
 assert len(paths)==1
 return [json.loads(t) for t in z.read(paths[0]).splitlines() if t]
import adjgeom
b,a=load(file)
prev,pa=load(root/'R2-before-adjustment.epro')
adjgeom.state(b,{}, {})
pos,tags=json.loads((root/'scripts/testpos.json').read_text(encoding='utf-8-sig'))
assert set(prev)==set(b)
changed=[r for r,o in b.items() if o['pos']!=prev[r]['pos']]
assert set(changed)==set(pos)
assert all(math.dist(b[r]['pos'],v)<0.003 for r,v in pos.items())
assert all(o['label']==prev[r]['label'] for r,o in b.items() if r not in tags)
assert all(o['net']==prev[r]['net'] and o['foot']==prev[r]['foot'] for r,o in b.items())
assert [i for i in a if i[0] in ('POLY','PAD')]==[i for i in pa if i[0] in ('POLY','PAD')]
z=zipfile.ZipFile(file)
before=zipfile.ZipFile(root/'R2-before-adjustment.epro')
actual=read('actual.json')
src=read('sch.json')
sch={p['props']['Designator']:p for p in src['components'].values()}
assert set(b)==set(sch) and len(b)==52
# A new archive can re-key the generated A4 title-block object.
def normalized(z):
 rows=records(z,'.esch')
 for t in rows:
  if t[:2]==['COMPONENT','e1']:t[2]='<frame>'
  if t[0]=='ATTR' and t[2]=='e1' and t[3] in ['Symbol','Device']:t[4]='<frame>'
 return rows
assert normalized(z)==normalized(before)
assert len(a)>0 and not any(x[0] in ('VIA','LINE','ARC','POUR','FILL','REGION','TRACK') for x in a)
outline=[x for x in a if x[0]=='POLY']
assert len(outline)==1 and outline[0][4]==11
rec=outline[0][6]
assert rec[:3]==['R',0,0] and [round(t*M,3) for t in rec[3:]]==[92,47,0,2]
holes=[i for i in a if i[0]=='PAD']
points=sorted((round(i[6]*M,3),round(-i[7]*M,3)) for i in holes)
assert points==[(3.2,3.1),(3.2,43.9),(88.8,3.1),(88.8,43.9)]
assert all(i[3]=='' and i[4]==12 and i[15]==0 and i[9][0]=='ROUND' and round(i[9][1]*M,3)==2.4 for i in holes)
assert all(i[-1]==1 and all(round(d*M,4)==2.4 for d in i[9][1:]+i[10][1:]) for i in holes)
assert outline[0][-1]==1 and len(actual['holes'])==4 and all(h['primitiveLock'] and not h['metallization'] for h in actual['holes'])
assert len(actual['copper'])==2 and not any(actual[k] for k in ['vias','lines','pours'])
assert actual['rat']['total']==len(actual['rat']['items'])==135
nets=collections.Counter()
act={i[0]:i for i in actual['parts']}
labels={}
pads=[]
for r,o in b.items():
 v=sch[r];pp=v['props'];pmap={n:p['net'] for n,p in v['pinInfoMap'].items()}
 assert o['net']==pmap and set(o['pads'])==set(pmap),(r,o['net'],pmap)
 assert o['foot']==pp['Footprint']==act[r][2]['uuid'] and pp['Supplier Part']==act[r][1],r
 assert o['layer']==1 and act[r][7]==1
 assert len(act[r][6])==len(pmap) and set(q[0] for q in act[r][6])==set(pmap)
 assert math.dist(o['pos'][:2],(act[r][3]*M,-act[r][4]*M))<.003 and (act[r][5]-o['pos'][2])%360==0
 for n,net,x,y in act[r][6]:
  assert net==pmap[n] and math.dist(o['pads'][n][:2],(x*M,-y*M))<0.003,(r,n)
  if net:nets[net]+=1
  pads.append([r,n,net,round(x*M,4),round(-y*M,4)])
 label=o['label']
 assert label[4]==3 and label[10]==1 and label[16]==5
 x,y,h=label[5]*M,-label[6]*M,label[12]*M
 labels[r]=adjgeom.label(o,r)
assert sum(nets.values())==176 and len(nets)==41 and len(pads)==188
assert collections.Counter(r['net'] for r in actual['rat']['items'])=={k:n-1 for k,n in nets.items()}
for link in actual['rat']['items']:
 for end in ['start','end']:
  q=link[end]
  assert min(math.dist((q['x']*M,-q['y']*M),(x,y)) for r,n,net,x,y in pads if net==link['net'])<.003
drc=read('drc.json')
assert [(i['name'],i['count']) for i in drc]==[('Connection Error',176)]
assert all('disconnected' in k['explanation']['str'] for i in drc[0]['list'] for k in i['list'])
g=clearance(b)
assert g['part'][0][0]>0 and g['outer'][0][0]>0 and g['fastener'][0][0]>0
edge=box(2,2,90,45).buffer(2)
assert all(edge.contains(t['outer']) for t in b.values())
assert all(edge.contains(l) for l in labels.values())
contacts=[(r,t) for r,l in labels.items() for t,q in b.items() if l.intersects(q['outer'])]
# unchanged user labels can touch the estimated bounding box of legacy silk
assert not any(r in tags or t in pos for r,t in contacts),contacts
assert not any(labels[r].intersects(labels[t]) for r,t in itertools.combinations(labels,2))
def gap(r,n,t,m):
 a=b[r]['pads'][n];c=b[t]['pads'][m]
 return dict(center_mm=round(math.dist(a[:2],c[:2]),3),edge_mm=round(a[2].distance(c[2]),3))
distances={}
for pair in 'U1.3-C3.1 U1.4-C3.2 U1.6-C4.1 U1.5-C4.2 U1.5-L1.1 U3.24-C18.1 U3.13-C17.1 U3.20-C20.1 U2.24-C7.1 U2.36-C8.1 U2.48-C9.1 U2.9-C11.1 U2.1-C13.1 U2.8-C11.2 U2.9-C12.1 U2.8-C12.2 U2.7-C16.1 U3.18-C20.2 U3.20-C19.1 U2.23-C7.2 U2.35-C8.2 U2.47-C9.2'.split():
 distances[pair]=gap(*pair.replace('-','.').split('.'))
def csvfile(where,head,rows):
 with where.open('w',encoding='utf-8-sig',newline='') as f:
  w=csv.writer(f);w.writerow(head);w.writerows(rows)
csvfile(root/'placement.csv',['位号','器件','料号','封装','X_mm_向右','Y_mm_向下','旋转_deg','层'],[[r,sch[r]['props'].get('Manufacturer Part',''),act[r][1],act[r][2]['name'],*[round(i,4) for i in b[r]['pos']],'TOP'] for r in sorted(b)])
csvfile(checks/'pad-nets.csv',['位号','焊盘','网络','X_mm','Y_mm_向下'],sorted(pads))
def metrics(data):
 links=[(v['net'],LineString([(v[p]['x']*M,-v[p]['y']*M) for p in ('start','end')])) for v in data['rat']['items'] if v['net'] not in ['3V3','GND','VBAT','FUSED','VM','GATE','BST','SW']]
 return dict(signal_length_mm=round(sum(s.length for n,s in links),2),signal_crossings=sum(1 for (n,s),(k,t) in itertools.combinations(links,2) if n!=k and s.crosses(t)))
summary=dict(changed=sorted(changed),before=metrics(read('before.json')),after=metrics(actual),retained_silk_bbox_contacts=contacts,sha256=digest(file),original=digest(root/'R2-before-adjustment.epro'),schematic_equal_excluding_generated_frame_ids=True,top_components=len(b),footprint_types=len(set(o['foot'] for o in b.values())),nets=len(nets),pads=len(pads),matched_connected_pads=sum(nets.values()),not_connected=12,outline_mm=[92,47,2],NPTH_D2_4=points,ratlines=135,unrouted_pad_errors=176,other_DRC=0,tracks=0,vias=0,pours=0,clearances_mm=g,distances=distances)
(checks/'verification.json').write_text(json.dumps(summary,indent=2),encoding='utf8')
print('Verified',len(b),'refs,',len(pads),'pads. Closest:',g['part'][0],g['edge'][0],g['fastener'][0]);print(distances)



