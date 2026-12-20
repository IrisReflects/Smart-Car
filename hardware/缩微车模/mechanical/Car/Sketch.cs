using System;
using System.IO;
using System.Linq;
using System.Collections.Generic;
using System.Runtime.InteropServices;
using SolidWorks.Interop.sldworks;
partial class Car {
 static Feature plane; static object datum;
 static SketchManager sm;
 static double area,net;
 static void Start(bool raw=false){
    doc.ClearSelection2(true);Must(plane.Select2(false,0),"select plane");
    sm.InsertSketch(true);sm.AddToDB=raw; area=0;
 }
 static void End(string name,bool raw=false){
    sm.AddToDB=false;doc.ClearSelection2(true);
    Sketch s=sm.ActiveSketch;
    if(raw){
       object[] seg=(object[])s.GetSketchSegments();
       var selected=seg.Select(x=>new DispatchWrapper(x)).ToArray();
       int n=doc.Extension.MultiSelect2(selected,false,null);
       Must(n==seg.Length,"fixed segments "+n+"/"+seg.Length);
       doc.SketchAddConstraints("sgFIXED");
    }else sm.FullyDefineSketch(true,true,7,true,1,datum,1,datum,1,1);
    doc.ClearSelection2(true);
    Log(name+" status="+s.GetConstrainedStatus()+" area="+area.ToString("F4"));
    Feature f=(Feature)s;sm.InsertSketch(true);f.Name=name;
    doc.ClearSelection2(true);Must(f.Select2(false,0),"select sketch");
 }
 static void Form(string name,double t,bool cut=false,bool raw=false,bool blind=false,bool reverse=false){
    End(name+"_Sketch",raw);
    Feature f;
    if(!cut) f=doc.FeatureManager.FeatureExtrusion2(true,false,reverse,0,0,M(t),0,false,false,false,false,0,0,false,false,false,false,true,true,true,0,0,false);
    else f=doc.FeatureManager.FeatureCut4(true,false,!blind,blind?0:1,0,M(t),0,false,false,false,false,0,0,false,false,false,false,false,true,true,false,false,false,0,0,false,false);
    Must(f!=null,name+" build"); f.Name=name;Healthy(f);
    net+=area*t*(cut?-1:1);
    doc.ClearSelection2(true);
 }
 static void Circle(double x,double y,double d,int sign=1){
    bool raw=sm.AddToDB;
    sm.AddToDB=true;
    var seg=sm.CreateCircleByRadius(M(x),M(y),0,M(d/2));
    Must(seg!=null,"circle");
    sm.AddToDB=raw;
    if(!raw){
       SketchPoint p=(SketchPoint)((SketchArc)seg).GetCenterPoint2();
       Must(p.Select4(false,null),"center");
       doc.SketchAddConstraints("sgFIXED");doc.ClearSelection2(true);
    }
    area+=sign*pi*d*d/4;
 }
 static void Ring(double diameter,double bore,double length){
    Start();Circle(0,0,diameter);Form("Barrel",length);
    if(bore>0){Start();Circle(0,0,bore);Form("Bore",length,true);}
 }
 // Use the real support face and convert model coordinates into its sketch plane.
 static void FaceHoles(int axis,double height,double diameter,double depth,params double[][] centres){
    doc.ClearSelection2(true);
    bool selected=false;
    foreach(Face2 face in (object[])Solid(doc).GetFaces()){
       Surface surf=(Surface)face.GetSurface();if(!surf.IsPlane())continue;
       var p=(double[])surf.PlaneParams;
       if(Math.Abs(p[axis])>.99999 && Math.Abs(p[3+axis]-M(height))<1e-7){
          selected=((Entity)face).Select4(false,null);break;
       }
    }
    Must(selected,"mounting face");
    sm.InsertSketch(true);area=0;
    var math=(MathUtility)sw.GetMathUtility();
    var tx=sm.ActiveSketch.ModelToSketchTransform;
    foreach(var pos in centres){
       var pt=(MathPoint)math.CreatePoint(pos.Select(M).ToArray());
       var q=(double[])((MathPoint)pt.MultiplyTransform(tx)).ArrayData;
       Near(q[2]*1000,0,"local Z");
       Circle(q[0]*1000,q[1]*1000,diameter);
    }
    Form("ThreadSeats",depth,true,false,true);
 }
 static void Bolt(double d,double length,double head,double ht){
    Ring(d,0,length+ht);
    Start();Circle(0,0,head);area-=pi*d*d/4;Form("Head",ht);
 }
 static void Shoulder(double d,double r){
    int n=0;
    foreach(Edge e in (object[])Solid(doc).GetEdges()){
       Curve curve=(Curve)e.GetCurve();
       if(curve.IsCircle()&&Math.Abs(((double[])curve.CircleParams)[6]*2000-d)<.001){
          Must(((Entity)e).Select4(true,null),"tyre edge");n++;
       }
    }
    Must(n==2,"two shoulders");
    Feature f=(Feature)doc.FeatureManager.FeatureFillet3(2,M(r),0,0,0,0,0,null,null,null,null,null,null,null);
    Must(f!=null,"shoulder fillet"); f.Name="Shoulders";Healthy(f);
    net-=4*pi*(d/2*r*r*(1-pi/4)-r*r*r*(.5-pi/4+1.0/3));
    doc.ClearSelection2(true);
 }
 static void Block(double x,double y,double t,double r=0){
    Draft(false);Start();sm.CreateCenterRectangle(0,0,0,M(x/2),M(y/2),0);area=x*y;
    Form("Blank",t);Draft(true);
    if(r==0)return;
    foreach(Edge e in (object[])Solid(doc).GetEdges()){
       var p=(double[])((Vertex)e.GetStartVertex()).GetPoint();
       var q=(double[])((Vertex)e.GetEndVertex()).GetPoint();
       if(Math.Abs(p[2]-q[2])>M(t/2))Must(((Entity)e).Select4(true,null),"edge");
    }
    Feature fil=(Feature)doc.FeatureManager.FeatureFillet3(2,M(r),0,0,0,0,0,null,null,null,null,null,null,null);
    Must(fil!=null,"fillet");fil.Name="Corner_Rounds";Healthy(fil);
    net-=(4-pi)*r*r*t;doc.ClearSelection2(true);
 }
 static void Line(double a,double b,double c,double d){
    Must(sm.CreateLine(M(a),M(b),0,M(c),M(d),0)!=null,"line");
 }
 static void Slot(double a,double b,double y,double w){
    double r=w/2; Must(b>a,"slot order");
    Line(a,y-r,b,y-r);
    Must(sm.CreateArc(M(b),M(y),0,M(b),M(y-r),0,M(b),M(y+r),0,1)!=null,"right arc");
    Line(b,y+r,a,y+r);
    Must(sm.CreateArc(M(a),M(y),0,M(a),M(y+r),0,M(a),M(y-r),0,1)!=null,"left arc");
    area+=(b-a)*w+pi*r*r;
 }
 static void Twin(double a,double b,double y,double width){
    Slot(a,b,y,width);Slot(-b,-a,y,width);
 }
 static void Gear(int z,double bore,double t){
    double rp=V("Module")*z/2,root=rp-V("GearDed")*V("Module"),tip=rp+V("GearAdd")*V("Module");
    double step=2*pi/z,h=V("GearHalfIn"),k=V("GearHalfOut");
    Start(true);
    for(int i=0;i<z;i++){
       double[] aa={i-h,i-k,i+k,i+h,i+1-h},rr={root,tip,tip,root,root};
       for(int j=0;j<4;j++){
          double a=aa[j]*step,b=aa[j+1]*step;
          Line(rr[j]*Math.Cos(a),rr[j]*Math.Sin(a),rr[j+1]*Math.Cos(b),rr[j+1]*Math.Sin(b));
          area+=rr[j]*rr[j+1]*Math.Sin(b-a)/2;
       }
    }
    Form("Teeth_"+z,t,false,true); Start();Circle(0,0,bore);Form("Bore",t,true);
 }
 static void Part(string key,int rgb,double dx,double dy,double dz,Action make){
    if(only!="*"&&!only.Split(',').Contains(key))return;
    string file=FileOf(key);
    Log("Part "+key);
    if(mode=="verify"){Open(file,1);}
    else{
       Must(!File.Exists(file),"choose new directory for "+file);
       doc=(ModelDoc2)sw.NewDocument(Path.Combine(templates,"gb_part.prtdot"),0,0,0);
       Must(doc!=null,"template");Draft(true);sm=doc.SketchManager;
       plane=null;datum=null;
       for(Feature f=(Feature)doc.FirstFeature();f!=null;f=(Feature)f.GetNextFeature()){
          if(f.GetTypeName2()=="RefPlane"&&plane==null)plane=f;
          if(f.GetTypeName2()=="OriginProfileFeature"){datum=((object[])((Sketch)f.GetSpecificFeature2()).GetSketchPoints2())[0];break;}
       }
       net=0;make();
       doc.MaterialPropertyValues=new double[]{(rgb>>16)/255.0,((rgb>>8)&255)/255.0,(rgb&255)/255.0,.32,.76,.32,.35,0,0};
    }
    doc.ForceRebuild3(false); Tree(doc);
    var body=Solid(doc);double[] bb=Bounds(body);
    double volume=((double[])body.GetMassProperties(1))[3]*1e9;
    Log("bounds "+string.Join(" ",bb)+" volume="+volume+" expected="+net);
    if(dx>0)Near(bb[1]-bb[0],dx,"X");
    if(dy>0)Near(bb[3]-bb[2],dy,"Y");
    Near(bb[5]-bb[4],dz,"Z");
    if(mode!="verify"){
       Near(volume,net,"volume",.002);Show();Save(file);
       if(key=="Deck")Snap("Deck",1);
    }
    Close();
 }
}
