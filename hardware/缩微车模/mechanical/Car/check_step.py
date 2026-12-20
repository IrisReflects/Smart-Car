"""Read STEP independently. Validate envelopes, axes and mounting interfaces in mm."""
import sys
from pathlib import Path
from math import sqrt
import cadquery as cq
from OCP.BRepAdaptor import BRepAdaptor_Surface

root=Path(sys.argv[1] if len(sys.argv)>1 else "MiniCar")
P={s.split()[0]:float(s.split()[1]) for s in Path("params.tsv").read_text(encoding="utf8").splitlines()[1:] if s.strip()}
assembly=cq.importers.importStep(str(root/"MC_Car.step"))
bodies=assembly.solids().vals()
def close(a,b):
    return abs(a-b)<.0005
def dims(b):
    bb=b.BoundingBox()
    return bb.xlen,bb.ylen,bb.zlen
def check(got,ref):
    assert len(got)==len(ref) and all(close(a,b) for a,b in zip(got,ref)), (got,ref)
def cylinders(body,axis):
    for face in body.Faces():
        if face.geomType()!="CYLINDER": continue
        c=BRepAdaptor_Surface(face.wrapped).Cylinder()
        if abs(c.Axis().Direction().Coord()[axis])>.99999:
            x,y,z=c.Location().Coord()
            yield (x,y,z)[(axis+1)%3],(x,y,z)[(axis+2)%3],2*c.Radius()
def hole(body,axis,x,y,d):
    assert any(close(x,u) and close(y,v) and close(d,w) for u,v,w in cylinders(body,axis)),(x,y,d)
print("CadQuery",cq.__version__,"solids",len(bodies))
assert len(bodies)==50 and all(b.isValid() and b.Volume()>0 for b in bodies)
env=dims(cq.Compound.makeCompound(bodies))
print("XYZ span mm",env)
boardTop=P["DeckT"]+P["PostH"]+P["BoardT"]+P["WasherH"]
check(env,(P['Track'],P['RailL'],boardTop+(P["RailH"]+P["WheelD"])/2))
deck,=[b for b in bodies if close(dims(b)[0],P["DeckW"])]
board,=[b for b in bodies if close(dims(b)[0],P["BoardW"])]
check(dims(deck),[P["DeckW"],P["DeckL"],P["DeckT"]])
check(dims(board),[P["BoardW"],P["BoardL"],P["BoardT"]])
print("Deck",dims(deck),"PCB",dims(board),"PCB underside",board.BoundingBox().zmin)
assert close(board.BoundingBox().zmin-deck.BoundingBox().zmax,P['PostH'])
hole(deck,2,0,P['VentY'],P['Vent'])
r=P['PCD']/sqrt(8)
for i in (-1,1):
    hole(deck,2,i*P['Outer']/2,P['OuterY'],P['OuterD'])
    hole(deck,2,i*P['PostSpan']/2,P['PostY'],P['PostHole'])
    for j in (-1,1):
        hole(deck,2,i*r,P['VentY']+j*r,P['VentHole'])
        hole(board,2,i*P['PostSpan']/2,P['PostY' if j>0 else 'BackY'],P['BoardHole'])
    for n in range(1,9):
        y=P['RowTop'] if n<=5 else P['Rear2Y'] if n==7 else P['Rear1Y']
        hole(deck,2,i*P[f"S{n}"]/2,y,P["SlotWide"])
print("Vent, PCD, mounting pattern, 8 annotated slot spans OK")
tires=[b for b in bodies if close(dims(b)[1],P['WheelD'])]
assert len(tires)==4
for tire in tires:
    x,y,z=tire.Center().toTuple()
    check([abs(x),abs(y),z],[(P['Track']+P['Inside'])/4,P['Base']/2,-P['RailH']/2])
    check(dims(tire),[(P['Track']-P['Inside'])/2,P['WheelD'],P['WheelD']])
    print("tyre center",tuple(round(q,5) for q in (x,y,z)))
rails=[b for b in bodies if close(dims(b)[1],P['RailL'])]
assert len(rails)==2
for b in rails:
    bb=b.BoundingBox()
    assert close(min(abs(bb.xmin),abs(bb.xmax)),P['Clear']/2)
    for i in (-1,1):
        hole(b,0,i*P['Base']/2,-P['RailH']/2,P['Axle'])
    hole(b,0,0,-P['RailH']/2,P['MotorShaft'])
print("PASS")
