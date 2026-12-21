using System;
using System.Linq;
using SolidWorks.Interop.sldworks;

partial class Car {
 // Display offsets in mm only. Axis indices 0 and 2 denote assembly X and Z.
 static void ExplosionPlan(Action<string,int,double,string[]> move){
    move("PCB 螺母",2,77,new[]{"BoardNut"});
    move("PCB",2,53,new[]{"Board"});
    move("支柱",2,24,new[]{"Post"});
    move("底板螺钉",2,14,new[]{"RailScrew"});
    move("PCB 螺栓",2,-56,new[]{"BoardScrew"});
    foreach(int side in signs){
       string label=side<0?"左":"右";
       move(label+"轮胎",0,side*77,new[]{"Tyre"});
       move(label+"轮毂",0,side*44,new[]{"Hub"});
       move(label+"从动齿轮",0,side*26,new[]{"WheelGear"});
       move(label+"主动齿轮",0,side*11,new[]{"Pinion"});
    }
    move("电机与输出轴",2,-34,new[]{"Motor","Rotor"});
 }
 static void ExplodedView(bool create){
    OpenChecked("Car",50);
    var cfg=(Configuration)doc.ConfigurationManager.ActiveConfiguration;
    int count=assy.GetExplodedViewCount2(cfg.Name);
    bool add=create && count==0;
    Must(!doc.IsExploded(),"expected collapsed assembly on open");
    if(add)Must(assy.CreateExplodedView(),"create exploded view");
    Must(assy.GetExplodedViewCount2(cfg.Name)==1,"expected one view");
    string name=((string[])assy.GetExplodedViewNames2(cfg.Name))[0];
    Log(cfg.Name+" / "+name+" create="+add);
    if(!doc.IsExploded())Must(assy.ShowExploded2(true,name),"show exploded view");

    // SW 2026 can seed a new view with an automatic chain. Never edit an existing view.
    int seed=add?cfg.GetNumberOfExplodeSteps():0;
    int index=0;
    var expected=items.ToDictionary(a=>a.id,a=>(double[])a.transform.Clone());
    ExplosionPlan((label,axis,mm,parts)=>{
       var group=items.Where(a=>parts.Contains(a.part)&&(axis!=0||a.transform[9]*mm>0)).ToList();
       Must(group.Count>0,label);
       foreach(var a in group)expected[a.id][9+axis]+=M(mm);
       if(add){
          doc.ClearSelection2(true);
          var sel=((SelectionMgr)doc.SelectionManager).CreateSelectData();
          sel.Mark=1;
          for(int i=0;i<group.Count;i++)Must(group[i].c.Select4(i!=0,sel,false),"select "+group[i].id);
          int error;
          var step=(ExplodeStep)cfg.AddExplodeStep2(M(Math.Abs(mm)),axis,mm<0,0,0,false,false,false,out error);
          Must(error==0 && step!=null,label+" step err="+error);
          step.Name=label;
       }
       var saved=(ExplodeStep)cfg.GetExplodeStep(seed+index++);
       Must(saved!=null && saved.Name==label && saved.GetNumOfComponents()==group.Count,"group "+label);
       Log(label+" n="+group.Count+" axis="+axis+" mm="+mm);
    });
    for(int i=0;i<seed;i++){
       var automatic=(ExplodeStep)cfg.GetExplodeStep(0);
       Must(automatic.AutoSpaceComponentsOnDrag && cfg.DeleteExplodeStep(automatic.Name),"automatic chain");
    }
    if(add)Must(assy.ShowExploded2(false,name)&&assy.ShowExploded2(true,name),"refresh exploded view");
    Must(doc.IsExploded() && cfg.GetNumberOfExplodeSteps()==index,"step count");
    foreach(var a in items){
       var pos=(double[])a.c.GetTotalTransform(true).ArrayData;
       for(int k=9;k<12;k++)Near(1000*pos[k],1000*expected[a.id][k],a.id+" exploded "+k);
    }
    Log("expanded positions verified="+items.Count+" steps="+index);
    if(!add)Snap("Exploded",1,-.82,-.42,1.5);
    Must(assy.ShowExploded2(false,name)&&!doc.IsExploded(),"collapse");
    Audit(50);
    Must(doc.Extension.NeedsRebuild2==0,"rebuild after collapse");
    if(add){
       int e=0,w=0;
       bool saved=doc.Save3(1,ref e,ref w);
       Log("save="+saved+" e="+e+" w="+w);
       Must(saved && e==0,"save view");
    }
    Close();
    if(add)ExplodedView(false);
 }
}
