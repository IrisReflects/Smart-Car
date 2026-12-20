"""Generate two top-view plots from the saved project and EasyEDA ratlines."""
from geometry import *
from PIL import Image,ImageDraw,ImageFont,ImageColor
from functools import lru_cache
root=Path(__file__).resolve().parents[1]
b,rows=load(root/'MiniCar-R2.epro')
import adjgeom
adjgeom.state(b,{}, {})
rats=json.loads((root/'checks/actual.json').read_text(encoding='utf8'))['rat']['items']
P=60
def xy(x,y):return round((x+4)*P),round((y+7.7)*P)
def bounds(x,y,w,h):return xy(x,y)+xy(x+w,y+h)
def points(p):return [xy(*i) for i in p]
@lru_cache(None)
def font(s,t):
 return ImageFont.truetype('C:/Windows/Fonts/'+['msyh.ttc','msyhbd.ttc','consolab.ttf'][t],round(s*P))
def txt(x,y,val,sz,col='#172D40',t=0,a='lm',halo=0):
 d.text(xy(x,y),val,font=font(sz,t),fill=col,anchor=a,stroke_width=round(halo*P),stroke_fill=board)
def path(p,c,w):d.line(points(p),fill=c,width=max(1,round(w*P)),joint='curve')
def dot(x,y,r,c):d.ellipse(bounds(x-r,y-r,r*2,r*2),fill=c)
def group(r):
 if r in 'J1 F1 Q1 R1 C1 C2 TP1 TP2 TP4'.split():return 0
 if r in 'U1 C3 C4 C5 C6 L1 D1 R2 TP3'.split():return 1
 if r in 'U3 J2 J3 C17 C18 C19 C20 R9'.split():return 2
 if r in ['J4','J5']:return 4
 if r in ['J8','J9']:return 5
 if r in ['J6','J7','R3','R4']:return 6
 return 3
zones=[('#B84B21','电池与保护','J1   F1   Q1'),('#975B00','3.3 V 降压','U1   L1   C3–C6'),('#B4335C','电机驱动','U3   J3 / B   J2 / A'),('#1666AA','主控与时钟','U2   Y1   SW1'),('#713DB1','下载与串口','J4 / SWD   J5 / UART'),('#087C6E','编码器','J9 / B   J8 / A'),('#567615','外设与采样','J6 / I²C   J7 / ADC')]
colors=['#9BB6C2','#FFB450','#51E1F6','#FF7275']
def cat(n):
 if n=='GND':return 0
 if n in ['VM','VBAT','3V3','FUSED','BST','SW']:return 1
 if n in ('AO1','AO2','BO1','BO2'):return 3
 return 2
for z in (False,True):
 paper='#F5F7F9';board='#E6ECF0' if z else '#112D39'
 pic=Image.new('RGB',(100*P,62*P),paper)
 d=ImageDraw.Draw(pic,'RGBA')
 txt(0,-5.5,'MINICAR  /  R2    +    02',1.02,'#166778',2)
 txt(0,-3.45,'功能分区与接口' if z else '顶层布局与飞线',1.76,t=1)
 txt(92,-5.4,'02   /   02' if z else '01   /   02',1.02,'#166778',2,'rm')
 txt(92,-3.35,'92 × 47 mm     ·     圆角 R2     ·     4 × Ø2.4 mm     ·     顶视图',1.06,t=1,a='rm')
 for r,title in [('J1','电池'),('J3','电机 B'),('J2','电机 A'),('J4','SWD'),('J5','UART'),('J9','编码器 B'),('J6','I²C'),('J8','编码器 A'),('J7','ADC')]:
  x,y,_=b[r]['pos']
  if r=='J7':txt(94,22.5,title,.9,t=2,a='mm')
  else:txt(x,48.2 if y>10 else -1.05,title,.94,zones[group(r)][0] if z else '#365367',1,'mm')
 d.rounded_rectangle(bounds(0,0,92,47),2*P,fill=board,outline='#79919E',width=round(.07*P))
 if z:
  for i,(c,title,sub) in enumerate(zones):
   g=unary_union([o['outer'].buffer(1.7) for r,o in b.items() if group(r)==i]).buffer(-1.08)
   for poly in getattr(g,'geoms',[g]):
    p=points(poly.exterior.coords)
    d.polygon(p,fill=c+'24');d.line(p,c,width=round(.057*P))
 for h in rows:
  if h[0]=='PAD':
   x,y=h[6]*M,-h[7]*M
   for a in range(0,360,20):d.arc(bounds(x-2.3,y-2.3,4.6,4.6),a,a+11,fill='#869EAB',width=4)
   dot(x,y,1.27,'#8199A5');dot(x,y,1.2,paper)
 for r,o in b.items():
  c=zones[group(r)][0]
  d.polygon(points(o['body'].exterior.coords),fill=c if z else '#071B25')
  for line,width in o['silk']:path(line,c if z else '#A6C5CA',min(width,.095))
  for n,(x,y,shape,hole) in o['pads'].items():
   d.polygon(points(shape.exterior.coords),fill=('#FFFFFF' if z else '#F1C780'),outline=c if z else '#FFD793',width=2)
   if hole:dot(x,y,hole/2,c if z else '#04151D')
   if n=='1' and r.startswith('J'):dot(x,y,.171,'#FFFFFF' if z else '#FFDA88')
 if not z:
  for rat in sorted(rats,key=lambda k:cat(k['net'])):
   i=cat(rat['net'])
   path([(rat[q]['x']*M,-rat[q]['y']*M) for q in ('start','end')],colors[i]+['AB','D8','DF','FF'][i],[.041,.052,.046,.072][i])
 for r,o in b.items():
  a=o['label'];cx,cy=xy(a[5]*M,-a[6]*M)
  chip=Image.new('RGBA',(P*6,P*6)); pen=ImageDraw.Draw(chip)
  pen.text((P*3,P*3),r,font=font(a[12]*M*(1.06 if r in ['C14','C15','F1','C11'] else 1.24),2),fill=zones[group(r)][0] if z else '#FFFFFF',anchor='mm',stroke_width=round(.05*P),stroke_fill=board)
  chip=chip.rotate(a[17],resample=Image.Resampling.BICUBIC)
  pic.paste(chip,(cx-P*3,cy-P*3),chip)
 path([(0,49.32),(92,49.32)],'#C4D1DA',.042)
 if z:
  for i,(col,title,sub) in enumerate(zones):
   x=[0,13.6,26.5,41.1,54.3,68.9,80.5][i]
   dot(x+.35,50.92,.32,col)
   txt(x+1.08,50.9,title,1.04,col,1)
   txt(x,52.54,sub,.89,t=2)
 else:
  for i,(x,title) in enumerate(zip([0,10,25,36],['地线','电源与开关','信号','电机输出'])):
   d.rounded_rectangle(bounds(x,50.32,3.5,1.33),16,board)
   path([(x+.45,51),(x+3.05,51)],colors[i],.11)
   txt(x+4,50.94,title,.96,t=1)
  txt(92,50.95,f'{len(b)} 个顶层器件     /     {len(rats)} 条飞线     /     未布线',1.04,t=1,a='rm')
  txt(0,52.72,'飞线表示待连接的焊盘。接口孔内的金点标识 1 脚，安装孔虚线表示 Ø4.6 mm 紧固件范围。',.91,'#436373')
 pic.resize((3000,1860),Image.Resampling.LANCZOS).save(root/('zones.png' if z else 'placement.png'))



