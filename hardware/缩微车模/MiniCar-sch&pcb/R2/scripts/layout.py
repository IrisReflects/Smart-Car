from pathlib import Path
import json
def layout(source):
 a=json.loads(Path(source).read_text(encoding="utf8"))
 before={v['props']['Designator']:{p:t['net'] for p,t in v['pinInfoMap'].items()} for v in a['net']['components'].values()}
 assert len(before)==52 and before['U2']['12']=='EB_A'
 data={r:dict(ref=r,name=n,code=code,pins=before[r]) for r,n,code,fp in a['parts']}
 data['J4'].update(code='C124378',name='SWD',pins={'1':'3V3','2':'SWDIO','3':'SWCLK','4':'GND'})
 data['U2']['pins'].update({'12':'','13':'','42':'EB_A','43':'EB_B','45':'I2C_SCL','46':'I2C_SDA'})
 for r in ('C14','C15'):data[r].update(code='C1648',name='20p')
 for r,o in data.items():
  if r.startswith('C'):o['name']=o['name'].split()[0].replace('u','µ')+'F'
 def put(r,x,y,rot=0,name=None):
  data[r].update(x=x,y=y,rot=rot)
  if name:data[r]['name']=name
 put('J1',95,735,0,'BAT 2S')
 put('F1',160,740,0,'2A')
 put('Q1',230,730,270)
 put('R1',230,665,90)
 put('C1',315,700,0,'100µF')
 put('C2',370,700,90)
 put('U1',555,705,0,'AP63203')
 put('C3',450,680,90)
 put('C4',640,755)
 put('L1',720,705)
 put('C5',770,675,90)
 put('C6',825,675,90)
 put('R2',925,740,90)
 put('D1',925,675,270)
 put('R8',995,740,90)
 put('D2',995,675,270,'PC13')
 for j in range(4):put('TP'+str(j+1),1110,760-j*35)
 put('U2',160,430)
 put('R6',95,260)
 put('R7',220,260)
 put('Y1',410,550,0,'8MHz')
 put('C14',465,515,90)
 put('C15',350,515,90)
 put('R5',350,425,90)
 put('C16',400,370,90)
 put('SW1',470,380,0,'RST')
 for i in range(7):put('C'+str(i+7),50+i*55,115,90)
 put('J4',395,265,0,'SWD')
 put('J5',495,265,0,'UART')
 put('U3',695,465)
 put('J2',570,515,0,'MOTOR A')
 put('J3',570,455,180,'MOTOR B')
 put('R9',810,395,90)
 for i in range(4):put('C'+str(17+i),560+i*70,270,90)
 put('J8',980,540,0,'TIM2')
 put('J9',1110,540,0,'TIM4')
 put('J6',1100,385,0,'I2C1')
 put('R3',910,425,90)
 put('R4',975,425,90)
 put('J7',1100,265,0,'ADC / IO')
 assert all('x' in i for i in data.values())
 return data
if __name__=='__main__':
 import sys
 Path("spec.json").write_text(json.dumps(layout(sys.argv[1]),ensure_ascii=False,indent=2),encoding='utf8')


