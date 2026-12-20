// EasyEDA Pro CLI eval body. Open PCB1 in R2 and read it without edits.
const id='2cf1edc23aa6432580a8f0e8880d8221',p=eda.dmt_Project,e=eda.dmt_EditorControl,d=eda.dmt_Schematic,c=eda.pcb_PrimitiveComponent,b=eda.pcb_Document;
const pcb='06e98ca721e8f8c3ec055ea48c4a331f',sch='69ab48a66a4ee809';
if((await p.getCurrentProjectInfo())?.uuid!==id)throw Error('project');
async function open(pg){let t=await e.openDocument(pg);
if(!t||!await e.waitForDocumentReady(pg,10000))throw Error('page');
return t}const mm=x=>Math.round(x/0.0254*1e4)/1e4,poly=eda.pcb_PrimitivePolyline, attr=eda.pcb_PrimitiveAttribute,pad=eda.pcb_PrimitivePad;
await open(pcb);
let parts=[],stack=await eda.pcb_Layer.getStackup();
for(let t of await c.getAll()){let r=t.getState_Designator();
parts.push([r,t.getState_SupplierId(),t.getState_Footprint(),t.getState_X(),t.getState_Y(),t.getState_Rotation(),(await t.getAllPins()).map(i=>[i.getState_PadNumber(),i.getState_Net(),i.getState_X(),i.getState_Y()]),t.getState_Layer(),(await attr.getAll(t.getState_PrimitiveId())).filter(i=>i.getState_ValueVisible())])}return {parts,rat:await b.getRatlines({limit:200}),outline:(await poly.getAll(undefined,11)).map(i=>i.getState_Polygon().getSource()),vias:(await eda.pcb_PrimitiveVia.getAll()).length,lines:(await eda.pcb_PrimitiveLine.getAll()).length,pours:(await eda.pcb_PrimitivePour.getAll()).length,holes:(await pad.getAll(12)).filter(i=>!i.getState_Metallization()),copper:stack.layers.filter(i=>i.kind=='copper').map(i=>i.layerName)}
