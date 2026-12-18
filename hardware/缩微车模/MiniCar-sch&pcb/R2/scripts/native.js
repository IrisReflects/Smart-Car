// JLCEDA Pro 4.1.123. Input via lceda-pro invoke --code-file ... --args ...
// {project,page,action,spec}. spec is the contents of checks/spec.json.
// Only use place/wire/format on a new blank consolidation page in a separate copy.
// audit is read-only and operates on the active schematic.
const {project:id,page:pg,action,spec}=__CLI__.args;
const p=eda.dmt_Project,d=eda.dmt_Schematic,e=eda.dmt_EditorControl,c=eda.sch_PrimitiveComponent,s=eda.sch_Document,l=eda.lib_Device,w=eda.sch_PrimitiveWire;
if(!id||!pg||(await p.getCurrentProjectInfo())?.uuid!==id||(await d.getCurrentSchematicPageInfo())?.uuid!==pg)throw Error("Check project and page");
if(action==="audit"){await s.waitForAllDocsConsistent();let net=JSON.parse(await eda.sch_Netlist.getNetlist('JLCEDA')),dev=Object.values(net.components),issues=[],nc=[],num=0;
for(let [r,item] of Object.entries(spec)){
 let b=dev.find(i=>i.props.Designator===r);if(!b||!b.props.Footprint){issues.push(r);continue}
 for(let [n,name] of Object.entries(item.pins)){
 let real=b.pinInfoMap[n]?.net;if(!name)nc.push([r,n,real]);else num++;
 if(real!==name)issues.push([r,n,name,real])
 }}
let drc=await eda.sch_Drc.check(true,false,true);let parts=[],pinsRead=[];
for(let b of await c.getAll()){
 let r=b.getState_Designator();if(!r)continue;
 parts.push([r,b.getState_Name(),b.getState_SupplierId(),b.getState_Footprint()?.name]);for(let pin of await b.getAllPins())pinsRead.push([r,pin.getState_PinNumber(),pin.getState_PinName(),pin.getState_NoConnected()])
}
let pagesRead=[[pg,(await d.getCurrentSchematicPageInfo()).name,(await w.getAll()).length,(await eda.sch_PrimitiveText.getAll()).length]];
return {project:net.projectId,pagesRead,parts,pinsRead,checked:num,issues,nc,drc,strict:await eda.sch_Drc.check(true,false,false),net}}
if(["152946bcf08c48dab46bd168d270330d","2cf1edc23aa6432580a8f0e8880d8221"].includes(id))throw Error('Use a separate working copy');
if(action==="place"){
if((await c.getAll()).some(x=>x.getState_Designator()))throw Error('Not blank');
await d.modifySchematicPageTitleBlock(false,{'Version':{value:'R2',showTitle:false,showValue:true}});
const cache={},placed={},out={};for(let i of await c.getAll())if(i.getState_Designator())placed[i.getState_Designator()]=i;
for(let {ref,code,name,x,y,rot} of Object.values(spec)){
 let b=placed[ref];
 if(!b){
 if(!cache[code])cache[code]=(await l.search(code,undefined,undefined,undefined,50,1)).find(i=>i.supplierId===code);
 if(!cache[code])throw Error('missing '+code)
 b=await c.create(cache[code],x,y,undefined,rot,ref==='J1'||ref==='J2',true,true);
 if(!b)throw Error('placement '+ref);
 b=await c.modify(b.getState_PrimitiveId(),{designator:ref,name})
 }
 if(b.getState_SupplierId()!==code||!b.getState_Footprint()?.uuid||b.getState_Designator()!=ref)throw Error(ref);
 out[ref]=(await b.getAllPins()).map(i=>[i.getState_PinNumber(),i.getState_X(),i.getState_Y(),i.getState_Rotation()])}
return [await s.save(),out]
}
let comps=await c.getAll(),byRef=Object.fromEntries(comps.filter(a=>a.getState_Designator()).map(a=>[a.getState_Designator(),a]));
if(Object.keys(byRef).length!==52)throw Error("component count");
const P={};
for(let [r,a] of Object.entries(byRef)){
 if(a.getState_SupplierId()!=spec[r].code||!a.getState_Footprint()?.uuid)throw Error(r);
 for(let pin of await a.getAllPins()){
 let n=pin.getState_PinNumber(),x=pin.getState_X(),y=pin.getState_Y();
 P[r+'.'+n]=[x,y];if(!spec[r].pins[n]&&!pin.getState_NoConnected()){
 if(!Object.hasOwn(spec[r].pins,n)||r!='U2')throw Error('pin '+r+n);
 if(!(await eda.sch_PrimitivePin.modify(pin.getState_PrimitiveId(),{noConnected:true,x,y}))?.getState_NoConnected())throw Error('nc '+n)
 }}}

if(action==='wire'){
if((await w.getAll()).length)throw Error('Already wired');
// Each path uses absolute native 10 mil coordinates or a reference.pin key.
// Only the first named path in each contiguous node carries a label.
const paths=[],flags=[];
const path=(name,...points)=>paths.push([name,points.flatMap(i=>typeof i==='string'?P[i]||(()=>{throw Error(i)})():i)]);
const link=(...a)=>path('',...a);
function rail(n,x,y,...a){flags.push([n,x,y]);if(a.length)link([x,y],...a)}
function bank(numbers,top,bottom,net){
 const list=numbers.map(i=>'C'+i);
 let xs=list.map(r=>P[r+'.1'][0]);
 for(let [i,x] of xs.entries()){
  link(list[i]+'.1',[x,top]);link(list[i]+'.2',[x,bottom]);
  if(i){link([xs[i-1],top],[x,top]);link([xs[i-1],bottom],[x,bottom])}
 }
 rail(net,xs[0],top);rail('GND',xs[0],bottom)
}
// Input, reverse protection, and filter
path('VBAT','J1.1','F1.1');path('FUSED','F1.2','Q1.3')
path('GATE','Q1.1','R1.1')
link('J1.2',[125,730],[125,645],[230,645]);link('R1.2',[315,645]);link([315,645],[370,645],'C2.2')
link('C1.2',[315,645]);rail('GND',230,630,'R1.2')
link('Q1.2',[315,740]);link([315,740],[370,740],'C2.1');link('C1.1',[315,740]);rail('VM',315,765,[315,740])
// Buck
rail('VM',450,725,'C3.1');link('C3.1',[485,700],[485,695],'U1.3');link('U1.2',[485,705],[485,700])
rail('GND',450,640,'C3.2')
link('U1.4',[610,695],[610,640],[770,640]);link([770,640],[825,640],'C6.2');link('C5.2',[770,640]);rail('GND',610,640)
path('BST','U1.6',[620,715],'C4.1')
path('SW','U1.5',[660,705]);link([660,705],'L1.1');link('C4.2',[660,705])
link('L1.2',[770,705]);link([770,705],[825,705],'C6.1');link('C5.1',[770,705])
link('U1.1',[495,715],[495,780],[770,780],[770,705]);rail('3V3',825,745,[825,705])
// Indicators and test pads
rail('3V3',925,770,'R2.1');link('R2.1','R8.1')
path('PWR_A','R2.2','D1.2');rail('GND',925,640,'D1.1')
path('LED_A','R8.2','D2.2');path('LED_K','D2.1',[995,635],[1020,635])
for(let i=1;i<=4;i++)path(spec['TP'+i].pins[1],'TP'+i+'.1',[1055,P['TP'+i+'.1'][1]])
// Microcontroller, oscillator and buttons
for(let [n,net] of Object.entries(spec.U2.pins))if(net){let k='U2.'+n,[x,y]=P[k];path(net,k,[x<160?30:290,y])}
bank([7,8,9,10,11,12,13],155,75,'3V3')
for(let [r,n] of [['R6','BOOT0'],['R7','BOOT1']]){let [x,y]=P[r+'.1'];path(n,[x-40,y],r+'.1')}
rail('GND',130,245,[130,260],'R6.2');rail('GND',255,245,[255,260],'R7.2')
path('HSE_OUT','Y1.2',[350,550]);link([350,550],'C15.1')
path('HSE_IN','Y1.1',[465,550]);link([465,550],'C14.1')
link('C15.2',[350,490],[410,490]);link([410,490],[465,490],'C14.2');rail('GND',410,490)
rail('3V3',350,445);link('R5.2',[350,390],'C16.1');path('NRST','C16.1','SW1.1')
link('SW1.1',[450,400],[490,400],'SW1.2')
link('SW1.3',[450,350],'C16.2');link('SW1.4',[490,350],[450,350]);rail('GND',400,350)
// Headers
function header(r,len){for(let [n,name] of Object.entries(spec[r].pins)){let k=r+'.'+n,[x,y]=P[k];path(name,[x-len,y],k)}}
header('J4',45);header('J5',50);header('J8',60);header('J9',60);header('J7',65)
rail('3V3',910,445);link('R3.1','R4.1');link('R4.1',[1035,445],[1035,400],'J6.1')
link('R3.2',[910,390],[1000,390]);path('I2C_SCL',[1000,390],'J6.2')
link('R4.2',[975,380],[1000,380]);path('I2C_SDA',[1000,380],'J6.3');rail('GND',1035,355,[1035,370],'J6.4')
// Motor outputs, paired pins and control
for(let [pin,name,j,mid] of [[1,'AO1','J2.1',520],[5,'AO2','J2.2',480],[7,'BO2','J3.2',460],[11,'BO1','J3.1',420]]){
 let k='U3.'+pin,t='U3.'+(pin+1);path(name,[635,mid],k);link([635,mid],[635,mid-10],t)
 if(P[j][1]==mid)link(j,[635,mid]);else link(j,[605,P[j][1]],[605,mid],[635,mid])
}
for(let n of [3,9]){let y=P['U3.'+n][1];path('GND',[620,y],'U3.'+n);link([620,y],[620,y-10],'U3.'+(n+1))}
for(let i=13;i<=24;i++){let k='U3.'+i,[x,y]=P[k];
 if(i==14){link(k,[775,y],[775,410]);continue}
 path(spec.U3.pins[i],k,[i==19?810:775,y])}
link([810,470],'R9.1');rail('GND',810,355,'R9.2')
bank([17,18],310,240,'VM');bank([19,20],310,240,'3V3')

const failed=[];let status=[];
const existing=await w.getAll(),same=(a,b)=>String(a)==String(b)||String(a)==String([...b].reverse().reduce((arr,v,i,t)=>{if(i%2)arr.push(v,t[i-1]);return arr},[]));
for(let [n,x,y] of flags){
 if(!comps.some(a=>a.getState_Net()===n&&a.getState_X()==x&&a.getState_Y()==y)){
 let flag=await c.createNetFlag(n=='GND'?'Ground':'Power',n,x,y);
 if(!flag)failed.push([n,x,y])}}
for(let [net,xy] of paths){
 if(existing.some(u=>same(xy,u.getState_Line())))continue;
 if(xy.length<4||xy.some((v,i)=>i>=2&&i%2==0&&xy[i]!=xy[i-2]&&xy[i+1]!=xy[i-1]))throw Error(JSON.stringify([net,xy]));
 let q=await w.create(xy,net||undefined);if(!q)failed.push([net,xy])
}return [failed,await s.save(),(await s.waitForAllDocsConsistent()).ok,(await w.getAll()).length]
}
if(action==='format'){
if((await eda.sch_PrimitiveRectangle.getAll()).length)throw Error('Existing rectangles');
let T=eda.sch_PrimitiveText,B=eda.sch_PrimitiveRectangle,A=eda.sch_PrimitiveAttribute;
async function box(x,y,x2,y2){if(!await B.create(x,y,x2-x,y-y2,0,0,'#000000','none',1))throw Error('rect')}
async function note(x,y,t,f=10,align=2,b=false){if(!await T.create(x,y,t,0,'#000000',null,f,b,false,false,align))throw Error(t)}
async function title(x,y,t){await note(x,y,t,14,2,true)}
for(let [r,params] of Object.entries({Q1:{Name:[247,714]},F1:{Designator:[150,755],Name:[150,728]},SW1:{Designator:[463,416],Name:false},TP1:{Name:false},TP2:{Name:false},TP3:{Name:false},TP4:{Name:false},D1:{Name:[940,654]},D2:{Name:[1007,654]}})){
 for(let a of await A.getAll(byRef[r].getState_PrimitiveId())){
  let v=params[a.getState_Key()];if(v===undefined)continue;
  await A.modify(a.getState_PrimitiveId(),v?{x:v[0],y:v[1]}:{valueVisible:false})
 }}
for(let g of comps.filter(a=>a.getState_Net()=='GND'))for(let t of await A.getAll(g.getState_PrimitiveId()))if(t.getState_Key()=='Name')await A.modify(t.getState_PrimitiveId(),{valueVisible:false})
for(let g of comps.filter(a=>a.getState_Net()=='3V3'&&a.getState_Y()==445))for(let t of await A.getAll(g.getState_PrimitiveId()))if(t.getState_Key()=='Name')await A.modify(t.getState_PrimitiveId(),{x:g.getState_X()-20,y:442})
for(let rect of [[25,800,400,605],[410,800,860,605],[870,800,1035,605],[1045,800,1145,605],
[20,595,310,200],[320,595,525,465],[320,455,525,325],[320,315,525,200],
[535,595,855,200],[865,595,1145,475],[865,465,1145,335],[865,325,1145,200],
[25,190,445,25],[455,190,1145,25]])await box(...rect)
for(let a of [[40,780,'电池输入与反接保护'],[425,780,'3.3 V 降压'],[960,618,'指示灯'],[1055,620,'测试点'],[40,575,'主控与启动配置'],[330,580,'外部时钟'],[385,435,'复位'],[330,300,'下载'],[430,300,'串口'],[550,575,'双路电机驱动'],[880,578,'正交编码器'],[1050,445,'I²C 传感器'],[880,305,'模拟输入与 GPIO'],[265,172,'主控电源去耦']])await title(...a)
for(let a of [[40,627,'2S   7.4 V / 8.4 V'],[685,620,'FB 接 3V3，EN 接 VM'],[40,217,'默认从 Flash 启动'],[330,217,'J4 的 3V3 仅作电压参考'],[550,352,'PB10 高电平使能'],[580,220,'VM 动力电源'],[725,220,'3V3 逻辑电源'],[880,493,'A   PA0 / PA1'],[1010,493,'B   PB6 / PB7'],[880,352,'PB8 / PB9   重映射'],[880,273,'PA4 / PA5    ADC 4 / 5'],[880,248,'PB0 / PB1    ADC 8 / 9'],[880,220,'输入范围 0–3.3 V'],[85,45,'C7–C9：VDD     C10：储能     C11、C12：VDDA     C13：VBAT']])await note(...a)
await note(480,156,'缩微智能车主控驱动一体板',22,2,true)
await note(1115,155,'R2    /    A4    /    1 of 1',14,8,true)
await note(480,117,'STM32F103C8T6    +    TB6612FNG',14,2,true)
await note(1115,117,'2026-12-18',12,8)
await note(480,82,'TIM2 编码器 A      TIM4 编码器 B      TIM3 电机 PWM      USART1 调试串口',12)
await note(480,49,'J1 电池供电     J2 / J3 电机     J4 SWD     J5 UART     J6 I²C     J7 ADC / IO     J8 / J9 编码器',11)
return [await s.save(),(await B.getAll()).length,(await T.getAll()).length]
}
throw Error('Invalid action');
