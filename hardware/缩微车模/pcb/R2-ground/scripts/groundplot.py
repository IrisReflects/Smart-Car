"""Copper plots from the deposited POURED paths, not a manufacturing export."""
from groundverify import *
from PIL import Image, ImageDraw, ImageFont
P=48
def p(x,y):return (round((x+3)*P),round((y+6)*P))
def pathp(coords):return [p(*q) for q in coords]
def text(x,y,s,h,c='#193546',font=0,anchor='lm',stroke=0):
 ft=ImageFont.truetype('C:/Windows/Fonts/'+['msyh.ttc','msyhbd.ttc','consolab.ttf'][font],round(P*h))
 d.text(p(x,y),s,font=ft,fill=c,anchor=anchor,stroke_width=round(stroke*P),stroke_fill='#0A202D')
def fill(s,c):
 for q in getattr(s,'geoms',[s]):
  d.polygon(pathp(q.exterior.coords),fill=c)
  for hole in q.interiors:d.polygon(pathp(hole.coords),fill=dark)
def dot(x,y,r,c):d.ellipse([p(x-r,y-r),p(x+r,y+r)],fill=c)
def color(n):
 if n=='GND':return '#5FEACC'
 if n in ('VBAT','FUSED','VM','AO1','AO2','BO1','BO2'):return '#F08F62'
 if n=='3V3':return '#E4B551'
 if n in ('SW','BST'):return '#FF6175'
 return '#76ADF0'
dark='#0A202D';paper='#F4F7FA';base='#14695F'
for side in [1,2]:
 img=Image.new('RGB',(98*P,59*P),paper)
 d=ImageDraw.Draw(img)
 text(0,-4.6,'MINICAR   /   R2     +     GND',1,'#147264',2)
 text(0,-2.25,('顶层' if side==1 else '底层')+'地铜与回流过孔',1.65,font=1)
 text(92,-4.6,('TOP' if side==1 else 'BOTTOM')+'    /    '+str(side)+' OF 2',1,'#147264',2,'rm')
 text(92,-2.25,'92 × 47 mm    ·    统一顶视方向    ·    28 个接地过孔',1.08,font=1,anchor='rm')
 d.rounded_rectangle([p(0,0),p(92,47)],radius=P*2,fill=dark)
 fill(zones[side],base)
 for n,l,w,g in tr:
  if l==side:fill(g.buffer(w*.5),color(n))
 for r,o in b.items():
  for j,(x,y,s,h) in o['pads'].items():
   if h or side==1:
    fill(s,'#98F5D5' if o['net'][j]=='GND' else '#F7DBA4')
    if h:dot(x,y,h/2,dark)
  if side==1:
   for pts,width in o['silk']:d.line(pathp(pts),fill='#CDDFE1',width=max(2,round(width*P*.6)))
 for t in a:
  if t[0]=='PAD':dot(*xy(*t[6:8]),1.2,paper)
  if t[0]=='VIA':
   x,y=xy(*t[5:7])
   if t[3]=='GND':dot(x,y,.43,'#053939')
   dot(x,y,t[8]*M/2,'#ECFF67' if t[3]=='GND' else '#B2CCF1');dot(x,y,t[7]*M/2,dark)
 if side==1:
  for r,o in b.items():
   lab=o['label']
   text(lab[5]*M,-lab[6]*M,r,max(.77,lab[12]*M*1.18),'white',2,'mm',.065)
 else:
  for i,t in enumerate(via):
   x,y=xy(*t[5:7])
   text(x,y-.86 if i not in (16,22,23,25) else y+.91,str(i+1),.79,'#F4FF9D',2,'mm',.06)
 for x,c,s in [(0,base,'GND 铜面'),(14,'#ECFF67','接地过孔'),(27,color('VM'),'动力与电机'),(43,color('3V3'),'3V3'),(53,color('SW'),'SW / BST'),(67,color('EN'),'控制与信号'),(83,'#F7DBA4','焊盘')]:
  dot(x+.45,49.1,.46,dark);dot(x+.45,49.1,.37,c);text(x+1.5,49.07,s,1.03,font=1)
 text(0,51.46,'按保存后的 PCB 铜面绘制。'+('位号仅供定位。' if side==1 else '数字对应接地过孔表，底层未镜像。')+'颜色用于区分网络。',.94,'#486377')
 text(92,51.46,'DRC   0     /     未连接   0',.99,'#12665B',1,'rm')
 img.resize((2548,1534),Image.Resampling.LANCZOS).save(root/('top.png' if side==1 else 'bottom.png'))

