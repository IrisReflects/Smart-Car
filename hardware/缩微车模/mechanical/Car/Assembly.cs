using System;
using System.IO;
using System.Linq;
using System.Collections.Generic;
using SolidWorks.Interop.sldworks;
partial class Car {
 static AssemblyDoc assy{get{return (AssemblyDoc)doc;}}
 class Item {
    public string id,part;
    public double[] transform;
    public Component2 c;
 }
 static List<Item> items=new List<Item>();
 static Component2 C(string id){return items.First(v=>v.id==id).c;}
 static void Place(string key,string part,double x,double y,double z,int side=0,double phase=0){
    double co=Math.Cos(phase),si=Math.Sin(phase);
    double[] tr=side==0?new double[]{1,0,0,0,1,0,0,0,1,M(x),M(y),M(z),1,0,0,0}:
       new double[]{0,side*co,si,0,-side*si,co,side,0,0,M(x),M(y),M(z),1,0,0,0};
    items.Add(new Item{id=key,part=part,transform=tr});
 }
 static void Layout(){
    double inner=V("Clear")/2,off=(V("RailL")-V("DeckL"))/2,z=-V("RailH")/2;
    Near(V("Base"),(V("Zg")+V("Zp"))*V("Module"),"pitch");
    Place("deck","Deck",0,0,0);
    foreach(int i in signs){
       string s=i<0?"L":"R";
       Place(s,i<0?"LeftRail":"RightRail",i*inner,-off,z,i);
       Place(s+"motor","Motor",i*(inner-V("MotorL")),0,z,i);
       Place(s+"rotor","Rotor",i*inner,0,z,i);
       foreach(int k in signs)Place(s+"fast"+k,"MotorScrew",i*(inner+railT+V("HeadT")),0,z+k*V("MotorBoltR"),-i);
       Place(s+"pin","Pinion",i*gearX,0,z,i);
       foreach(int j in signs){
          string a=s+j;
          double y=j*V("Base")/2;
          Place(a+"axle","Axle",i*inner,y,z,i);
          Place(a+"spacer","Spacer",i*(inner+railT+V("Play")),y,z,i);
          Place(a+"cap","RailScrew",i*V("Outer")/2,j>0?V("OuterY"):V("BackY"),V("DeckT")+V("RailCap"));
          // This screw points down into the top edge of the side plate.
          var down=items.Last().transform;down[4]=-1;down[8]=-1;
          Place(a+"gear","WheelGear",i*gearX,y,z,i,i*j==1?0:pi/V("Zg"));
          Place(a+"hub","Hub",i*V("Inside")/2,y,z,i);
          Place(a+"tyre","Tyre",i*V("Inside")/2,y,z,i);
       }
    }
    foreach(int i in signs)foreach(int j in signs)
       Place("post"+i+j,"Post",i*V("PostSpan")/2,j==1?V("PostY"):V("BackY"),V("DeckT"));
    foreach(int i in signs)foreach(int j in signs){
       double x=i*V("PostSpan")/2,y=j==1?V("PostY"):V("BackY");
       Place("bolt"+i+j,"BoardScrew",x,y,-V("WasherH"));
       Place("nut"+i+j,"BoardNut",x,y,V("DeckT")+V("PostH")+V("BoardT"));
    }
    Place("board","Board",0,(V("PostY")+V("BackY"))/2,V("DeckT")+V("PostH"));
 }
 static void Insert(int start,int count){
    var batch=items.Skip(start).Take(count).ToArray();
    var paths=batch.Select(k=>FileOf(k.part)).ToArray();
    var positions=batch.SelectMany(k=>k.transform).ToArray();
    var cs=batch.Select(k=>"").ToArray();
    var added=(object[])assy.AddComponents3(paths,positions,cs);
    Must(added!=null&&added.Length==count,"add components");
    for(int i=0;i<count;i++){
       var c=(Component2)added[i];Item a=batch[i]; a.c=c;
       Must(String.Equals(c.GetPathName(),paths[i],StringComparison.OrdinalIgnoreCase),"order "+a.id+" "+c.GetPathName());
       Log(a.id+" "+c.Name2+" fixed="+c.IsFixed());
       if(c.IsFixed()!=(a.id=="deck")){
          Must(c.Select4(false,null,false),"select component");
          if(a.id=="deck")assy.FixComponent();else assy.UnfixComponent();
          doc.ClearSelection2(true);
       }
    }
    doc.EditRebuild3();
    foreach(var a in batch)Position(a);
 }
 static void Position(Item a){
    double[] r=(double[])a.c.Transform2.ArrayData;
    for(int n=9;n<12;n++)Near(r[n]*1000,a.transform[n]*1000,a.id+" position "+n);
    for(int n=6;n<9;n++)Near(r[n],a.transform[n],a.id+" axis "+n);
 }
 static Entity Face(string id,double dia=-1,double localX=0,double localY=0,double planeZ=0){
    Component2 c=C(id);
    foreach(Face2 f in (object[])Solid((ModelDoc2)c.GetModelDoc2()).GetFaces()){
       Surface surf=(Surface)f.GetSurface();
       bool match=false;
       if(dia<0 && surf.IsPlane()){
          var p=(double[])surf.PlaneParams;
          match=Math.Abs(p[2])>.99999 && Math.Abs(p[5]-M(planeZ))<1e-7;
       } else if(dia>0 && surf.IsCylinder()){
          var p=(double[])surf.CylinderParams;
          match=Math.Abs(p[6]*2000-dia)<.0001&&Math.Abs(p[0]*1000-localX)<.0001&&Math.Abs(p[1]*1000-localY)<.0001;
       }
       if(match)return (Entity)c.GetCorrespondingEntity(f);
    }
    throw new Exception("face "+id+" "+dia);
 }
 static void Mate(int type,string a,string b,Entity one=null,Entity two=null,bool lockSpin=false){
    doc.ClearSelection2(true);
    var data=((SelectionMgr)doc.SelectionManager).CreateSelectData();data.Mark=1;
    bool p=one==null?C(a).Select4(false,data,false):one.Select4(false,data);
    bool q=two==null?C(b).Select4(true,data,false):two.Select4(true,data);
    Must(p&&q,"select "+a+b);
    int err=0;
    Mate2 m=assy.AddMate5(type,2,false,0,0,0,V("Zp"),V("Zg"),0,0,0,false,lockSpin,0,out err);
    Log("mate "+a+" ~ "+b+" type="+type+" status="+err);
    Must(m!=null&&err==1,"mate "+type);
    doc.ClearSelection2(true);
 }
 static void Shaft(string rail,string shaft,double d,double x){
    Mate(1,rail,shaft,Face(rail,d,x),Face(shaft,d));
    Mate(0,rail,shaft,Face(rail),Face(shaft));
 }
 static void Drive(){
    double off=(V("RailL")-V("DeckL"))/2;
    foreach(int i in signs){
       string s=i<0?"L":"R";
       Mate(16,"deck",s);Mate(16,s,s+"motor");
       foreach(int k in signs){
          string screw=s+"fast"+k;
          Mate(1,s,screw,Face(s,V("MotorClear"),i*off,k*V("MotorBoltR")),Face(screw,V("MotorBoltD")),true);
          Mate(0,s,screw,Face(s,planeZ:railT),Face(screw,planeZ:V("HeadT")));
       }
       Shaft(s,s+"rotor",V("MotorShaft"),i*off);
       Mate(16,s+"rotor",s+"pin");
       foreach(int j in signs){
          string a=s+j;
          Shaft(s,a+"axle",V("Axle"),i*(j*V("Base")/2+off));
          Mate(16,s,a+"cap");Mate(16,a+"axle",a+"spacer");
          Mate(16,a+"axle",a+"gear");Mate(16,a+"axle",a+"hub");Mate(16,a+"hub",a+"tyre");
          Mate(10,s+"rotor",a+"axle",Face(s+"rotor",V("MotorShaft")),Face(a+"axle",V("Axle")));
       }
    }
 }
 static double Phase(string id){
    double[] r=(double[])C(id).Transform2.ArrayData;
    return Math.Atan2(r[2],r[1]*r[6]);
 }
 static void OpenChecked(string name,int count){
    Open(FileOf(name,"SLDASM"),2);
    assy.ResolveAllLightWeightComponents(false);
    Log("NeedsRebuild before="+doc.Extension.NeedsRebuild2);
    doc.ForceRebuild3(false);doc.EditRebuild3();
    Log("NeedsRebuild after="+doc.Extension.NeedsRebuild2);
    Must(doc.Extension.NeedsRebuild2==0,"rebuild incomplete");
    var comps=((object[])assy.GetComponents(true)).Cast<Component2>().ToList();
    var checkedParts=new HashSet<string>();
    foreach(var a in items.Take(count)){
       a.c=comps.First(c=>{
          if(!String.Equals(c.GetPathName(),FileOf(a.part),StringComparison.OrdinalIgnoreCase))return false;
          var pos=(double[])c.Transform2.ArrayData;
          return Enumerable.Range(9,3).All(i=>Math.Abs(pos[i]-a.transform[i])<1e-7);
       });
       Must(!a.c.IsSuppressed() && a.c.GetModelDoc2()!=null,"resolved "+a.id);
       if(checkedParts.Add(a.part))Tree((ModelDoc2)a.c.GetModelDoc2());
       comps.Remove(a.c);
    }
    Audit(count);
 }
 static void CheckSaved(string name,int count){
    OpenChecked(name,count);
    if(count==37){
       sw.CommandInProgress=false;
       Log("enable="+assy.EnableAssemblyRebuild+" active="+((ModelDoc2)sw.ActiveDoc).GetTitle());
       assy.EnableAssemblyRebuild=false;doc.ForceRebuild3(false);
       foreach(string side in new[]{"L","R"}){
          Component2 motor=C(side+"rotor");

          double start=Phase(side+"rotor"),aa=Phase(side+"1axle"),bb=Phase(side+"-1axle");
          doc.ClearSelection2(true);
          foreach(string id in new[]{side,side+"rotor"}){
             int n=0;
             for(Feature f=C(id).FirstFeature();f!=null;f=(Feature)f.GetNextFeature()){
                if(f.GetTypeName2()=="RefPlane"&&++n==2){
                   Must(f.Select2(id!=side,1),"plane");break;
                }
             }
          }
          int err;
          Mate2 test=assy.AddMate5(6,0,false,0,0,0,0,0,.22,.22,.22,false,false,0,out err);
          Log("angle mate "+err);bool moved=test!=null;
          doc.ClearSelection2(true);
          assy.ForceRebuild2(false);doc.ForceRebuild3(false);
          foreach(var a in items.Take(count).Where(x=>x.id.StartsWith(side)))Log(a.id+" "+a.c.GetConstrainedStatus()+" "+Phase(a.id));
          Must(err==1&&moved,"angle mate");
          double rot=Phase(side+"rotor")-start;
          Near(Math.Abs(rot),.22,"angular input");
          Near(Phase(side+"1axle")-aa,-rot*V("Zp")/V("Zg"),"front rotation");
          Near(Phase(side+"-1axle")-bb,-rot*V("Zp")/V("Zg"),"rear rotation");
          foreach(int j in signs)Near(Phase(side+j+"tyre"),-rot*V("Zp")/V("Zg"),"tyre follows");
          Log("pin "+Phase(side+"pin")+" hub "+Phase(side+"1hub")+" gear "+Phase(side+"1gear")); Log("motion "+side+" ok="+moved+" input="+(Phase(side+"rotor")-start)+" output1="+(Phase(side+"1axle")-aa)+" output2="+(Phase(side+"-1axle")-bb));
       }
       Audit(count);
    }
    Close();
 }
 static void Audit(int count){
    doc.ForceRebuild3(false);
    Must(assy.GetComponentCount(true)==count,"component count");
    foreach(var a in items.Take(count))Position(a);
    int mates=0;
    for(Feature f=(Feature)doc.FirstFeature();f!=null;f=(Feature)f.GetNextFeature()){
       if(f.GetTypeName2()!="MateGroup")continue;
       for(Feature m=(Feature)f.GetFirstSubFeature();m!=null;m=(Feature)m.GetNextSubFeature()){
          Healthy(m);if(count==37){var obj=m.GetSpecificFeature2() as Mate2;if(obj!=null)Log(m.Name+" "+string.Join("/",Enumerable.Range(0,obj.GetMateEntityCount()).Select(i=>obj.MateEntity(i).ReferenceComponent.Name2)));}if(m.GetTypeName2().Contains("Gear")){var gd=(GearMateFeatureData)m.GetDefinition(); Log("gear: "+m.Name+" "+gd.GearRatioNumerator+" "+gd.GearRatioDenominator+" reverse="+gd.Reverse+" suppressed="+m.IsSuppressed());} if(m.GetTypeName2().StartsWith("Mate"))mates++;
       }
    }
    Log("components="+count+" mates="+mates);
    var im=assy.InterferenceDetectionManager;
    int n=0;
    try{
       im.TreatCoincidenceAsInterference=false;
       var clashes=im.GetInterferences() as object[];
       n=clashes==null?0:clashes.Length;Log("interferences="+n);
       if(n>0)foreach(Interference clash in clashes)
         Log("clash "+string.Join(" / ",((object[])clash.Components).Cast<Component2>().Select(t=>t.Name2))+" mm3="+clash.Volume*1e9);
    }finally{im.Done();}
    Must(n==0,"interference");
 }
 static void Assembly(){
    Layout();string path=FileOf("Car","SLDASM");
    if(mode=="rebuild"){
       foreach(string key in new[]{"Drive","Car"}){
          Open(FileOf(key,"SLDASM"),2);
          assy.ResolveAllLightWeightComponents(false);
          doc.ForceRebuild3(false);doc.EditRebuild3();
          int e=0,w=0;
          bool saved=doc.Save3(1,ref e,ref w);
          Log("Rebuilt "+key+" saved="+saved+" e="+e+" w="+w);
          Must(saved && e==0,"rebuild/save");
          Close();
       }
       return;
    }
    if(mode=="check"){CheckSaved("Car",50);CheckSaved("Drive",37);return;}
    Must(!File.Exists(path)&&!File.Exists(FileOf("Drive","SLDASM")),"choose a new directory");
    foreach(var item in items)Must(sw.GetOpenDocumentByName(FileOf(item.part))==null,"close open MC parts before assembly");
    doc=(ModelDoc2)sw.NewDocument(Path.Combine(templates,"gb_assembly.asmdot"),0,0,0);
    Must(doc!=null,"assembly template");Draft(true);
    Insert(0,37);Drive();Audit(37);
    Snap("Plan",1); Snap("Below",2,-.71,.45); Snap("Drive",1,-.78,-.42);
    Save(FileOf("Drive","SLDASM"));
    Draft(true);
    Insert(37,13);
    foreach(int i in signs)foreach(int j in signs)Mate(16,"deck","post"+i+j);
    Mate(16,"post11","board");
    foreach(int i in signs)foreach(int j in signs){
       string post="post"+i+j,bolt="bolt"+i+j,nut="nut"+i+j;
       Mate(1,post,bolt,Face(post,V("Bolt")),Face(bolt,V("Bolt")),true);
       Mate(0,"deck",bolt,Face("deck"),Face(bolt,planeZ:V("WasherH")));
       Mate(1,post,nut,Face(post,V("Bolt")),Face(nut,V("Bolt")),true);
       Mate(0,"board",nut,Face("board",planeZ:V("BoardT")),Face(nut));
    }
    Audit(50);
    Snap("Car",1,-.94,-.38);
    Save(path);Save(FileOf("Car","step"),true);
    Close();
    ExplodedView(true);
 }
}
