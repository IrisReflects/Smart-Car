// Archive of the two placement operations. Inert until explicitly invoked.
// Requires a copy already synchronized with R2, with the same outline and holes.
// units: mm, +X right, +Y down, native rotation in degrees. No routing.
async function applyPositions(eda, positions) {
const c=eda.pcb_PrimitiveComponent,b=eda.pcb_Document,mm=x=>Math.round(x/0.0254*1e4)/1e4;

const list=await c.getAll();
const refs=Object.fromEntries(list.map(t=>[t.getState_Designator(),t]));
if(list.length!==52||Object.keys(positions).length!==52||Object.keys(positions).some(k=>!refs[k]))throw Error('ref set');
let done=[];
for(let [r,[x,y,rot]] of Object.entries(positions)){let i=refs[r];
if(i.getState_PrimitiveLock())throw Error('locked '+r);
if(Math.abs(i.getState_X()-mm(x))<0.01&&Math.abs(i.getState_Y()+mm(y))<0.01&&Math.abs((i.getState_Rotation()-rot)%360)<0.001)continue;
let u=await c.modify(i.getState_PrimitiveId(),{x:mm(x),y:-mm(y),rotation:rot});
if(!u||u.getState_Designator()!==r)throw Error(r);
done.push(r)}return [done.length,await b.save(),await b.zoomToBoardOutline()]}
async function applyDesignators(eda,tags) {
const c=eda.pcb_PrimitiveComponent,attr=eda.pcb_PrimitiveAttribute,b=eda.pcb_Document,mm=x=>Math.round(x/0.0254*1e4)/1e4;

const items=await c.getAll();
let count=0;
for(let i of items){let r=i.getState_Designator(),[x,y,size=30]=tags[r];
for(let a of await attr.getAll(i.getState_PrimitiveId())){let k=a.getState_Key();
if(k=='Designator'){let v=await attr.modify(a.getState_PrimitiveId(),{x:mm(x),y:-mm(y),rotation:0,alignMode:5,layer:3,fontSize:size,lineWidth:size<=27?4:5,keyVisible:false,valueVisible:true});
if(!v)throw Error(r);
count++}else if((k==='Name'||k==='Value')&&a.getState_ValueVisible())await attr.modify(a.getState_PrimitiveId(),{valueVisible:false})}}return [count,await b.save(),await b.zoomToBoardOutline()]}
const positions={"J1":[12,4.6,0],
"J2":[54.5,5.15,180],
"J3":[39.5,5.15,0],
"J4":[66.5,2.8,0],
"J5":[78.5,2.8,180],
"J6":[43,44.1,180],
"J7":[89.1,22.5,90],
"J8":[74,44.1,0],
"J9":[28.5,44.1,0],
"F1":[10.75,11.1,270],
"Q1":[15.2,13.3,0],
"R1":[16.3,16.95,270],
"C1":[25.2,11,180],
"C2":[21.5,17.1,0],
"TP1":[6.8,10.2,0],
"TP2":[21.1,20.6,0],
"TP3":[25,33,0],
"TP4":[6.8,17,0],
"U1":[17,27,90],
"C3":[17,24.05,180],
"C4":[15.8,29.85,0],
"L1":[10.15,26.25,180],
"C5":[10.15,32,0],
"C6":[10.15,35,0],
"R2":[20,34,270],
"D1":[20,38,90],
"U3":[47,14,180],
"C17":[40.1,17.5,180],
"C18":[53.55,17.5,0],
"C19":[44.05,20.3,180],
"C20":[48.45,20.3,0],
"R9":[46.65,23.55,0],
"U2":[58,27,0],
"C7":[64.45,24.45,270],
"C8":[55.55,20.55,0],
"C9":[51.55,29.65,90],
"C10":[48.7,30.6,90],
"C11":[59.55,33.4,180],
"C12":[63.35,33.4,0],
"C13":[54.25,33.4,0],
"C14":[53.15,35.55,0],
"C15":[61.9,35.55,180],
"Y1":[57.5,39.4,0],
"R3":[44.25,39.5,90],
"R4":[41.75,39.5,90],
"R5":[69.4,34.1,270],
"C16":[66.85,34.1,270],
"SW1":[75.8,34.1,0],
"R6":[48.2,26.9,180],
"R7":[67.4,27.1,0],
"D2":[43,31.5,180],
"R8":[43,34.4,0]};

// Designator locations in mm and font heights in mil from checks/actual.json.
const tags=
{"J8": [74.0, 41.15, 30],
"R4": [39.4, 39.5, 30],
"TP3": [25.0, 35.4, 30],
"TP4": [6.8, 19.4, 30],
"C3": [20.9, 24.05, 30],
"C5": [14.6, 32.0, 30],
"C8": [57.5, 18.65, 30],
"C9": [50.8, 32.1, 30],
"C11": [56.9, 33.4, 24],
"C13": [50.95, 33.4, 30],
"C16": [66.85, 31.55, 30],
"C10": [46.3, 30.6, 30],
"C12": [64.25, 31.3, 27],
"C14": [49.8, 35.55, 30],
"C15": [58.85, 35.55, 26],
"R6": [45.2, 26.9, 30],
"C17": [40.1, 15.45, 30],
"C19": [42.5, 22.75, 30],
"C18": [53.55, 15.45, 30],
"C20": [50.1, 22.75, 30],
"J9": [28.5, 41.15, 30],
"U3": [47.0, 8.0, 36],
"J7": [85.6, 22.5, 30],
"J6": [43.0, 41.75, 24],
"J2": [48.7, 4.8, 30],
"J3": [33.6, 4.8, 30],
"D1": [22.5, 38.0, 30],
"L1": [10.15, 21.65, 30],
"C2": [24.55, 17.1, 30],
"R1": [18.56, 17.55, 26],
"TP1": [6.8, 12.6, 30],
"TP2": [24.25, 20.6, 30],
"R3": [46.6, 39.5, 30],
"J5": [78.5, 5.65, 30],
"U1": [21.0, 27.0, 36],
"C6": [14.6, 35.0, 30],
"C4": [18.95, 29.85, 30],
"F1": [13.35, 10.6, 30],
"R5": [69.4, 31.55, 30],
"R7": [70.3, 27.1, 30],
"R8": [39.95, 34.4, 30],
"D2": [39.95, 31.5, 30],
"R9": [46.65, 25.05, 30],
"C1": [25.2, 5.4, 30],
"Q1": [15.7, 10.3, 30],
"R2": [22.5, 34.0, 30],
"U2": [60.5, 20.45, 36],
"SW1": [75.8, 29.8, 30],
"J4": [66.5, 5.65, 30],
"J1": [18.0, 4.6, 30],
"C7": [66.9, 23.8, 30],
"Y1": [57.5, 43.5, 30]};
