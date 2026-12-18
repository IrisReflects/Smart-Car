// JLCEDA Pro 4.1.123, invoke --code-file. Run only in a new empty schematic with four blank pages.
// args = { project, pages:[uuid0,uuid1,uuid2,uuid3], action:"place"|"wire"|"notes"|"audit" }
const args=__CLI__.args;
const p=eda.dmt_Project,d=eda.dmt_Schematic,e=eda.dmt_EditorControl,c=eda.sch_PrimitiveComponent,s=eda.sch_Document,l=eda.lib_Device,w=eda.sch_PrimitiveWire;async function openPage(pg){if(!pg||!await e.openDocument(pg)||!await e.waitForDocumentReady(pg))throw Error('page '+pg)};async function guard(id){if((await p.getCurrentProjectInfo())?.uuid!==id)throw Error('wrong project')};
if(!args?.project||args.pages?.length!==4||new Set(args.pages).size!==4)throw Error("project / pages");
await guard(args.project);
const pages=args.pages;
const parts=[[],[],[],[]];
let page=0;
function add(r,id,n,x,y,nets,rot=0){parts[page].push([r,'C'+id,n,x,y,rot,nets.split(' ')])}
function cap(i,x,y,net='3V3',v='100n',bot='GND'){let [id,rating]={'100n':[14663,50],'10u':[15850,25],'22u':[12891,25],'4.7u':[19666,16],'1u':[15849,50],'30p':[22397,50]}[v];add('C'+i,id,v+' '+rating+'V',x,y,net+' '+bot)}
function res(i,x,y,nets,v='10k'){add('R'+i,{'10k':25804,'4.7k':23162,'2k':22975,'1k':21190}[v],v,x,y,nets)}
function header(i,id,n,x,y,nets){add('J'+i,id,n,x,y,nets)}
header(4,124379,'SWD / VTref',210,590,'3V3 SWDIO SWCLK NRST GND')
header(5,49257,'UART1 / TTL',590,590,'GND UART_TX UART_RX')
header(6,124378,'I2C1',940,590,'3V3 I2C_SCL I2C_SDA GND')
res(3,820,430,'3V3 I2C_SCL','4.7k');res(4,1020,430,'3V3 I2C_SDA','4.7k')
header(7,124380,'GPIO',210,300,'3V3 PA4 PA5 PB0 PB1 GND')
header(8,124378,'ENC A',590,300,'3V3 EA_A EA_B GND')
header(9,124378,'ENC B',950,300,'3V3 EB_A EB_B GND')
page=1
header(1,2908600,'BAT 2S',150,610,'VBAT GND')
add('F1',122964,'2A 32V',340,610,'VBAT FUSED')
add('Q1',15127,'AO3401A',540,610,'GATE VM FUSED')
res(1,720,610,'GATE GND')
add('C1',176665,'100u 50V',900,610,'VM GND')
cap(2,1040,610,'VM')
add('U1',780769,'AP63203WU-7',350,350,'3V3 VM VM GND SW BST')
cap(3,140,350,'VM','10u');cap(4,520,430,'BST','100n','SW')
add('L1',19947652,'3.9uH',660,350,'SW 3V3')
cap(5,810,420,'3V3','22u');cap(6,810,280,'3V3','22u')
res(2,990,420,'3V3 PWR_A','1k')
add('D1',125094,'PWR',960,300,'GND PWR_A')
;['VBAT','VM','3V3','GND'].forEach((n,i)=>add('TP'+(i+1),21890164,n,150+i*90,140,n))
page=2
add('U2',8734,'STM32F103C8T6',300,470,
'3V3 LED_K - - HSE_IN HSE_OUT NRST GND 3V3 EA_A EA_B EB_A EB_B PA4 PA5 PWMA PWMB PB0 PB1 BOOT1 STBY - GND 3V3 AIN1 AIN2 BIN1 BIN2 - UART_TX UART_RX - - SWDIO GND 3V3 SWCLK - - - - I2C_SCL I2C_SDA BOOT0 - - GND 3V3')
;['100n','100n','100n','4.7u','100n','1u','100n'].forEach((v,i)=>cap(i+7,120+i*155,710,'3V3',v))
add('Y1',12674,'8MHz CL20p',640,540,'HSE_IN HSE_OUT')
cap(14,550,410,'HSE_IN','30p');cap(15,730,410,'HSE_OUT','30p')
add('SW1',318884,'RESET',900,440,'NRST NRST GND GND')
res(5,870,540,'3V3 NRST');cap(16,1050,540,'NRST')
res(6,560,260,'BOOT0 GND');res(7,740,260,'BOOT1 GND')
res(8,900,260,'3V3 LED_A','2k');add('D2',72038,'USER',1060,260,'LED_K LED_A')
page=3
add('U3',88224,'TB6612FNG',300,520,'AO1 AO1 GND GND AO2 AO2 BO2 BO2 GND GND BO1 BO1 VM VM PWMB BIN2 BIN1 GND STBY 3V3 AIN1 AIN2 PWMA VM')
header(2,2908600,'MOTOR A',740,565,'AO1 AO2')
header(3,2908600,'MOTOR B',1010,565,'BO1 BO2')
res(9,590,360,'STBY GND')
cap(17,170,310,'VM','10u');cap(18,350,310,'VM');cap(19,830,310,'3V3','10u');cap(20,1020,310)

async function place(ref,code,name,x,y,rot=0){
let a=(await c.getAll()).find(i=>i.getState_Designator()==ref);
if(!a){if(!cache[code])cache[code]=(await l.search(code,undefined,undefined,undefined,50,1)).find(i=>i.supplierId==code);
if(!cache[code])throw Error(code);
a=await c.create(cache[code],x,y,undefined,rot,false,true,true);
if(!a)throw Error('create '+ref);
a=await c.modify(a.getState_PrimitiveId(),{designator:ref,name})}
if(a.getState_Designator()!=ref||a.getState_SupplierId()!=code||!a.getState_Footprint()?.uuid)throw Error('bad '+ref);
return (await c.getAllPinsByPrimitiveId(a.getState_PrimitiveId())).map(i=>[i.getState_PinNumber(),i.getState_PinName(),i.getState_X(),i.getState_Y(),i.getState_Rotation()])}
let cache={};
async function wirePage(k){
await openPage(pages[k]);if((await d.getCurrentSchematicPageInfo()).uuid!==pages[k])throw Error('target');
const devices=await c.getAll(),wired=await w.getAll(),done=new Set(),pt={},pins={};
for(let [ref,id,name,x,y,rot,nets] of parts[k]){
let a=devices.find(i=>i.getState_Designator()==ref);if(!a||a.getState_SupplierId()!=id)throw Error(ref);
for(let pin of await a.getAllPins()){
let num=pin.getState_PinNumber(),key=ref+'.'+num,net=nets[+num-1];
if(!net)throw Error(key);
if(net=='-'){if(!pin.getState_NoConnected()&&!(await eda.sch_PrimitivePin.modify(pin.getState_PrimitiveId(),{noConnected:true,x:pin.getState_X(),y:pin.getState_Y()}))?.getState_NoConnected())throw Error(key);continue}
pt[key]=[pin.getState_X(),pin.getState_Y()];pins[key]=[net,pin.getState_Rotation()];
}}
let count=0;
async function line(key,arr,net){
const [x,y]=pt[key];
if(wired.some(a=>a.getState_Net()==net&&a.getState_Line().flat().some((v,i,b)=>i%2==0&&v===x&&b[i+1]===y)))return;
let b=await w.create([x,y,...arr],net);if(!b)throw Error('wire '+key);count++}
async function join(a,b,...path){
if(pins[a][0]!=pins[b][0])throw Error(a);
await line(a,[...path,...pt[b]],pins[a][0]);done.add(a);done.add(b)}
if(k==1){
await join('U1.5','L1.1');
await join('U1.6','C4.1',450,360,450,430);
await join('J1.1','F1.1',80,615,80,685,270,685,270,610);


}
if(k==3){
for(const n of [1,3,5,7,9,11,13]){
const a='U3.'+n,b='U3.'+(n+1),x=n==13?400:200;

await join(a,b,x,pt[a][1],x,pt[b][1])}}
for(const [key,[net,r]] of Object.entries(pins)){
if(done.has(key))continue;
let [x,y]=pt[key],len=key.startsWith('TP')?40:key.startsWith('U2')?75:key.startsWith('J')?70:key.startsWith('U3')?55:key.startsWith('U1')?50:key.startsWith('SW')?50:50;
if(key=='C3.1')len=45;
if(key=='C3.2')len=45;
if(key=='R8.2'||key=='D2.1')len=50;
if(key=='R5.2'||key=='C16.1')len=55;
if(key=='C2.2'||key=='D2.2')len=45;
const dir={0:[len,0],180:[-len,0],90:[0,len],270:[0,-len]}[r];if(!dir)throw Error(key+r);
await line(key,[x+dir[0],y+dir[1]],net)}
return [k,count,await s.save(),(await s.waitForAllDocsConsistent()).ok]}

if(args.action==='audit'){let pagesRead=[],pinsRead=[],list=[];for(let pg of pages){await openPage(pg);let a=await c.getAll(),info=await d.getCurrentSchematicPageInfo();pagesRead.push([info.uuid,info.name,(await w.getAll()).length,(await eda.sch_PrimitiveText.getAll()).length]);for(let b of a){if(!b.getState_Designator())continue;list.push([b.getState_Designator(),b.getState_Name(),b.getState_SupplierId(),b.getState_Footprint()?.name]);for(let pin of await b.getAllPins())pinsRead.push([b.getState_Designator(),pin.getState_PinNumber(),pin.getState_PinName(),pin.getState_NoConnected()])}}
const settle=await s.waitForAllDocsConsistent();if(!settle.ok)throw Error('wait');let net=JSON.parse(await eda.sch_Netlist.getNetlist('JLCEDA')),dev=Object.values(net.components),issues=[],nc=[],n=0;
for(let [r,id,v,x,y,o,nets] of parts.flat()){
let b=dev.find(i=>i.props.Designator===r);if(!b||!b.props.Footprint){issues.push(r);continue}
nets.forEach((name,i)=>{let real=b.pinInfoMap[i+1]?.net;if(name=='-')nc.push([r,i+1,real]);else {n++;if(real!==name)issues.push([r,i+1,name,real])}})}
let drc=await eda.sch_Drc.check(true,false,true);
return {project:net.projectId,pagesRead,parts:list,pinsRead,checked:n,issues,nc,drc,strict:await eda.sch_Drc.check(true,false,false),net}}
if(args.project==='152946bcf08c48dab46bd168d270330d'||args.project==='6a5041393d3d4c2ebb1c5bee0073469a')throw Error('Read-only project');
for(let pg of pages){await openPage(pg);if((await d.getCurrentSchematicPageInfo()).uuid!==pg)throw Error(pg);
if(args.action==='place'&&(await c.getAll()).some(a=>a.getState_Designator()))throw Error('not blank');
if(args.action==='wire'&&(await w.getAll()).length)throw Error('already wired')}
if(args.action==='place'){let result=[];for(let k of [0,1,2,3]){await openPage(pages[k]);if((await d.getCurrentSchematicPageInfo()).uuid!==pages[k])throw Error('page');for(let [ref,id,name,x,y,rot,nets] of parts[k]){let pins=await place(ref,id,name,x,y,rot);if(pins.length!==nets.length)throw Error(ref+' '+pins.length);if(['J4','J6','Y1','C12','TP1','D2','J8'].includes(ref))result.push([ref,pins[0],pins.at(-1)])}result.push(await s.save())}return result}
if(args.action==='wire'){let r=[];for(let k of [0,1,2,3])r.push(await wirePage(k));return r}
if(args.action==='notes'){const notes=[
[[60,760,'00   /   调试与扩展接口',22],[60,710,'整板由 J1 电池供电   ·   信号电平 3.3 V   ·   所有接口共地',13],
[70,660,'SWD 下载',16],[70,510,'1 脚仅作 VTref，禁用下载器供电。'],[445,660,'USART1 串口',16],[445,510,'TX / RX 为主控视角，外接串口交叉接线。'],[795,660,'I²C1 总线',16],[795,510,'板载上拉至 3V3。'],
[70,385,'通用输入输出',16],[445,385,'编码器 A  /  预留',16],[800,385,'编码器 B  /  预留',16],[445,225,'PA0、PA1  ·  TIM2 CH1 / CH2'],[800,225,'PA2、PA3  ·  外部中断计数'],[65,140,'接口约定',15],[65,100,'编码器按 3.3 V 推挽输出设计。'],[65,70,'3V3 均为板载电源，外设不得反向供电。']],
[[60,765,'01   /   输入保护与 3.3 V 降压',22],[60,730,'设计假设    2S 锂电池，标称 7.4 V，满电 8.4 V    /    VM 同时供给电机和降压器',13],[70,530,'J1 先经 F1 再接 Q1 漏极。正常导通时允许电流回到电池。'],[690,530,'R1 下拉栅极，C1、C2 就近储能和滤波。'],
[60,460,'固定输出降压器',16],[705,480,'输出滤波',15],[945,480,'电源指示',15],[60,245,'EN 接 VM，FB 从输出电容正端取样。C4 跨接 BST 与 SW。'],[550,220,'L1   SRN6028C-3R9M   /   Irms 3.3 A   /   Isat 3.9 A'],[62,192,'测量点   /   只用通孔焊盘，TP1–TP4 不装顶针',12]],
[[60,772,'02   /   STM32 最小系统',22],[65,653,'C7–C9   /   VDD 24、36、48 脚各一颗',12],[500,653,'C10   /   总储能',12],[670,653,'C11、C12   /   VDDA',12],[965,653,'C13   /   VBAT',12],
[65,605,'U2   /   LQFP-48',14],[505,605,'8 MHz 外部时钟',15],[830,605,'低电平复位',15],[505,352,'CL = 20 pF，暂按杂散 5 pF。'],[830,352,'按下 SW1 将 NRST 拉低。'],[500,312,'启动配置',15],[855,312,'用户指示灯',15],[500,212,'BOOT0、BOOT1 均下拉，默认从 Flash 启动。'],[855,212,'PC13 输出低电平时点亮。'],[70,205,'时钟与调试',15],[70,158,'PA6、PA7 使用 TIM3 默认映射，分别输出两路 PWM。'],[70,120,'保留 PA13、PA14 用于 SWD。'],[70,82,'VBAT 脚接 3V3，不接电池输入。']],
[[60,765,'03   /   双路有刷直流电机驱动',22],[60,710,'TB6612FNG    /    VM 来自保护后的电池    /    VCC 与主控共用 3.3 V',13],[80,635,'双 H 桥',16],[635,635,'电机 A',16],[895,635,'电机 B',16],[635,485,'输出引脚成对并联，电机两端均接驱动输出。'],[635,450,'接线方向决定正转的机械方向。'],[65,390,'VM 去耦',15],[495,415,'上电待机',15],[735,390,'VCC 去耦',15],[480,245,'PB10 置高后使能。'],[730,245,'两组去耦均紧贴 U3 对应电源引脚。'],[65,193,'控制逻辑   /   STBY = 1',14],[65,150,'PWM 为高时，IN1 / IN2 取 10、01 可换向。'],[65,115,'11 为短路制动，00 为高阻滑行。'],[65,80,'先配置方向和 PWM，再拉高 STBY。']]
];
let saved=[];for(let k=0;k<4;k++){await openPage(pages[k]);if((await eda.sch_PrimitiveText.getAll()).length>=notes[k].length)continue;for(let [x,y,t,f=11] of notes[k])if(!await eda.sch_PrimitiveText.create(x,y,t,0,f>=14?'#14546B':'#364B60',null,f,f>=14,false,false,2))throw Error(t);saved.push(await s.save())}return saved}
throw Error('action')
