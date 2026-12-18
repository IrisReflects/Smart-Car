"""Validate native archive against CLI readback, emit CSV and report. Python 3.10+."""
import csv,json,zipfile,hashlib
from pathlib import Path
from collections import Counter
base=Path(__file__).resolve().parents[1]
out=base/'checks'
a=json.loads((out/'readback.json').read_text(encoding='utf8'))
z=zipfile.ZipFile(base/'MiniCar-R2.epro')
assert not z.testzip() and a['strict'] and not a['issues'] and not a['drc']
sch=json.loads(z.read('project.json'))['boards']['MiniCar']['schematic']
def records(path):
 return [json.loads(line) for line in z.read(path).splitlines() if line.strip()]
refs={};labels=Counter()
for i,(_,name,nw,nt) in enumerate(a['pagesRead'],1):
 sheets=[f for f in z.namelist() if f.endswith('.esch')]
 assert len(sheets)==1 and len(a['pagesRead'])==1
 rows=records(sheets[0])
 assert sum(r[0]=='RECT' for r in rows)==14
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
assert len(nets)==188 and sum(map(bool,nets.values()))==176
spec=json.loads((out/'spec.json').read_text(encoding='utf8'))
assert nets=={(r,k):v for r,b in spec.items() for k,v in b['pins'].items()}
assert all(devices[r]['props']['Supplier Part']==b['code'] for r,b in spec.items())
def ordered(r):
 return [nets[r,str(i+1)] for i in range(len(devices[r]['pinInfoMap']))]
assert ordered('U1')==['3V3','VM','VM','GND','SW','BST']
assert ordered('J4')==['3V3','SWDIO','SWCLK','GND']
assert ordered('Q1')==['GATE','VM','FUSED']
assert all(nets['U2',str(k)]=='3V3' for k in [1,9,24,36,48])
assert all(nets['U2',str(k)]=='GND' for k in [8,23,35,47])
assert all(nets['U3',str(k)]=='VM' for k in [13,14,24])
assert all(nets['U3',str(k)]=='GND' for k in [3,4,9,10,18])
assert nets['U3','20']=='3V3'
assert ordered('R9')==['STBY','GND']
def write(path,rows):
 with path.open('w',encoding='utf-8-sig',newline='') as f:csv.writer(f).writerows(rows)
rows=list(csv.reader((out/'BOM-native.csv').read_text(encoding='utf16').splitlines(),delimiter='\t'))
assert {r for row in rows[1:] for r in row[3].split(',')}==set(refs)
assert sum(int(row[1]) for row in rows[1:])==len(refs)
for row in rows[1:]:
 for r in row[3].split(','):
  assert row[8]==spec[r]['code'],r
write(base/'BOM.csv',[rows[0]+['装配说明']]+[row+['只留焊盘，不装顶针' if row[3].startswith('TP') else '可选装' if row[3] in ('J8','J9') else '安装'] for row in rows[1:]])
alt={1:'后备域接逻辑电源',2:'低电平点亮',5:'HSE 输入',6:'HSE 输出',7:'低有效复位',10:'TIM2_CH1 / J8.2',11:'TIM2_CH2 / J8.3',14:'ADC1_IN4 / J7.2',15:'ADC1_IN5 / J7.3',18:'ADC1_IN8 / J7.4',19:'ADC1_IN9 / J7.5',16:'TIM3_CH1',17:'TIM3_CH2',20:'下拉',21:'高电平使能',30:'USART1_TX',31:'USART1_RX',34:'SWDIO',37:'SWCLK',42:'TIM4_CH1 / J9.2',43:'TIM4_CH2 / J9.3',45:'I2C1_SCL 重映射 / J6.2',46:'I2C1_SDA 重映射 / J6.3',44:'下拉'}
write(base/'MCU.csv',[['脚号','名称','网络','功能']]+[[k,n,nets[r,k] or 'NC',alt.get(int(k),'未连接' if flag else '电源' if n.startswith('V') else 'GPIO')] for r,k,n,flag in sorted(a['pinsRead'],key=lambda t:int(t[1])) if r=='U2'])
write(out/'pins.csv',[['位号','脚号','引脚名','网络']]+[[r,k,n,nets[r,k] or 'NC'] for r,k,n,_ in a['pinsRead']])
report=dict(client='JLCEDA Pro 4.1.123.e61f456f',project=a['project'],api='eda.sch_Drc.check(true,false,true)',violations=a['drc'],strictPassed=a['strict'],parts=len(refs),wireGroups=sum(labels.values()),nets=len(labels),checkedPins=a['checked'],notConnected=a['nc'],mismatches=a['issues'],footprintPadNumbersMatched=len(devices),sha256=hashlib.sha256((base/'MiniCar-R2.epro').read_bytes()).hexdigest())
(out/'ERC.json').write_text(json.dumps(report,indent=2),encoding='utf8')
print({k:v for k,v in report.items() if k!='notConnected'})


