"""Validate native archive against CLI readback, emit CSV and report. Python 3.10+."""
import csv,json,zipfile,hashlib
from pathlib import Path
from collections import Counter
base=Path(__file__).resolve().parents[1]
out=base/'checks'
a=json.loads((out/'readback.json').read_text(encoding='utf8'))
z=zipfile.ZipFile(base/'MiniCar.epro')
assert not z.testzip() and a['strict'] and not a['issues'] and not a['drc']
sch=json.loads(z.read('project.json'))['boards']['MiniCar']['schematic']
def records(path):
 return [json.loads(line) for line in z.read(path).splitlines() if line.strip()]
refs={};labels=Counter()
for i,(_,name,nw,nt) in enumerate(a['pagesRead'],1):
 rows=records(f'SHEET/{sch}/{i}.esch')
 at={(r[2],r[3]):r[4] for r in rows if r[0]=='ATTR'}
 wires=[r for r in rows if r[0]=='WIRE']
 assert len(wires)==nw and sum(r[0]=='TEXT' for r in rows)==nt
 for wire in wires:
  lab=at[wire[1],'NET']
  assert lab
  labels[lab]+=1
 for (obj,key),v in at.items():
  if key=='Designator' and v:
   assert v not in refs
   refs[v]=at[obj,'Footprint'] or json.loads(z.read('project.json'))['devices'][at[obj,'Device']]['attributes']['Footprint']
devices={v['props']['Designator']:v for v in a['net']['components'].values()}
assert set(refs)==set(devices) and len(refs)==52
for r,name,code,fp in a['parts']:
 b=devices[r];p=b['props']
 assert refs[r]==p['Footprint'] and p['Supplier Part']==code and fp,(r,refs[r],p['Footprint'],p['Supplier Part'],code,fp)
 pads=records('FOOTPRINT/'+refs[r]+'.efoo')
 assert {i[5] for i in pads if i[0]=='PAD'}==set(b['pinInfoMap']),r
nets={(r,k):v['net'] for r,b in devices.items() for k,v in b['pinInfoMap'].items()}
assert set(nets.values())- {''}==set(labels)
for r,k,n,flag in a['pinsRead']:
 assert bool(flag)==(not nets[r,k]),(r,k)
assert len(nets)==189 and sum(map(bool,nets.values()))==177
def write(path,rows):
 with path.open('w',encoding='utf-8-sig',newline='') as f:csv.writer(f).writerows(rows)
rows=list(csv.reader((out/'BOM-native.csv').read_text(encoding='utf16').splitlines(),delimiter='\t'))
assert {r for row in rows[1:] for r in row[3].split(',')}==set(refs)
assert sum(int(row[1]) for row in rows[1:])==len(refs)
write(base/'BOM.csv',[rows[0]+['装配说明']]+[row+['只留焊盘，不装顶针' if row[3].startswith('TP') else '可选装' if row[3] in ('J8','J9') else '安装'] for row in rows[1:]])
alt={1:'后备域接逻辑电源',2:'低电平点亮',5:'HSE 输入',6:'HSE 输出',7:'低有效复位',10:'TIM2_CH1',11:'TIM2_CH2',12:'EXTI2',13:'EXTI3',16:'TIM3_CH1',17:'TIM3_CH2',20:'下拉',21:'高电平使能',30:'USART1_TX',31:'USART1_RX',34:'SWDIO',37:'SWCLK',42:'I2C1_SCL',43:'I2C1_SDA',44:'下拉'}
write(base/'MCU.csv',[['脚号','名称','网络','功能']]+[[k,n,nets[r,k] or 'NC',alt.get(int(k),'未连接' if flag else '电源' if n.startswith('V') else 'GPIO')] for r,k,n,flag in sorted(a['pinsRead'],key=lambda t:int(t[1])) if r=='U2'])
write(out/'pins.csv',[['位号','脚号','引脚名','网络']]+[[r,k,n,nets[r,k] or 'NC'] for r,k,n,_ in a['pinsRead']])
report=dict(client='JLCEDA Pro 4.1.123.e61f456f',project=a['project'],api='eda.sch_Drc.check(true,false,true)',violations=a['drc'],strictPassed=a['strict'],parts=len(refs),wireGroups=sum(labels.values()),nets=len(labels),checkedPins=a['checked'],notConnected=a['nc'],mismatches=a['issues'],footprintPadNumbersMatched=len(devices),sha256=hashlib.sha256((base/'MiniCar.epro').read_bytes()).hexdigest())
(out/'ERC.json').write_text(json.dumps(report,indent=2),encoding='utf8')
print({k:v for k,v in report.items() if k!='notConnected'})


