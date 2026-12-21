using System;
using System.IO;
using System.Linq;
using System.Collections.Generic;
using System.Globalization;
using System.Runtime.InteropServices;
using SolidWorks.Interop.sldworks;

partial class Car {
 static SldWorks sw;
 static ModelDoc2 doc;
 static string dest,templates,mode,only;
 static Dictionary<string,double> P;
 static double V(string k){return P[k];}
 static double M(double x){return x*.001;}
 const double pi=Math.PI;
 static int[] signs={-1,1};
 static void Log(string s){Console.WriteLine(DateTime.Now.ToString("T")+" "+s);}
 static void Must(bool ok,string msg){if(!ok)throw new Exception(msg);}
 static void Near(double x,double y,string key,double tol=.0002){Must(Math.Abs(x-y)<tol,key+" got="+x+" expected="+y);}
 static string FileOf(string key,string ext="SLDPRT"){return Path.Combine(dest,"MC_"+key+"."+ext);}
 static void Close(){
    if(doc==null)return;
    string name=doc.GetTitle();
    sw.CloseDoc(name); doc=null;
 }
 static ModelView View {get{return (ModelView)doc.ActiveView;}}
 static void Draft(bool flag){
    View.EnableGraphicsUpdate=!flag;
    doc.FeatureManager.EnableFeatureTree=!flag;
 }
 static void Show(int angle=7){
    doc.ClearSelection2(true); Draft(false);
    doc.ShowNamedView2("",angle); doc.ViewZoomtofit2();doc.GraphicsRedraw2();
 }
 static void Snap(string name,int angle,double x=0,double y=0,double scale=1){
    Show(angle);
    if(x!=0||y!=0)View.RotateAboutCenter(x,y);
    doc.ViewZoomtofit2();
    if(scale!=1)View.Scale2*=scale;
    doc.GraphicsRedraw2();
    string bmp=Path.Combine(Path.GetTempPath(),"IrisCarNative",name+".bmp");
    Must(doc.SaveBMP(bmp,0,0),"SaveBMP");
    using(var image=System.Drawing.Image.FromFile(bmp))
       image.Save(FileOf(name,"png"),System.Drawing.Imaging.ImageFormat.Png);
 }
 static void Save(string path,bool copy=false){
    doc.ClearSelection2(true); int e=0,w=0;
    bool ok=doc.Extension.SaveAs(path,0,copy?3:1,null,ref e,ref w);
    Log("Save "+Path.GetFileName(path)+" ok="+ok+" err="+e+" warn="+w);
    Must(ok&&e==0&&File.Exists(path),"save");
 }
 static Body2 Solid(ModelDoc2 model){
    object[] bodies=(object[])((PartDoc)model).GetBodies2(0,false);
    Must(bodies!=null && bodies.Length==1,model.GetTitle()+" single solid");return (Body2)bodies[0];
 }
 static double[] Bounds(Body2 b){
    double[] a=new double[6];
    for(int i=0;i<6;i++){
       double[] d=new double[3]; d[i/2]=i%2==0?-1:1;
       double x,y,z; Must(b.GetExtremePoint(d[0],d[1],d[2],out x,out y,out z),"bounds");
       a[i]=1000*new[]{x,y,z}[i/2];
    }
    return a;
 }
 static void Healthy(Feature f){
    bool warning;int err=f.GetErrorCode2(out warning);
    Must(err==0,f.Name+" code "+err+" warning="+warning);
 }
 static void Tree(ModelDoc2 model){
    int n=0,u=0;
    for(Feature f=(Feature)model.FirstFeature();f!=null;f=(Feature)f.GetNextFeature()){
       string t=f.GetTypeName2();
       if(t=="ProfileFeature"){
          int status=((Sketch)f.GetSpecificFeature2()).GetConstrainedStatus();
          n++;if(status!=3){Log("constraint "+f.Name+" "+status);u++;}
          Must(status==3,"invalid sketch "+status);
       }
       if(t=="ProfileFeature"||t=="Extrusion"||t=="ICE"||t=="Fillet"||t=="Cut")Healthy(f);
    }
    Log(model.GetTitle()+" sketches="+n+" underdefined="+u);
 }
 static void Open(string path,int type){
    int e=0,w=0;
    Must(sw.GetOpenDocumentByName(path)==null,"Already open "+path);
    doc=sw.OpenDoc6(path,type,type==2?65:1,"",ref e,ref w);
    Log("Open "+Path.GetFileName(path)+" err="+e+" warn="+w);
    Must(doc!=null&&e==0&&String.Equals(path,doc.GetPathName(),StringComparison.OrdinalIgnoreCase),"open");
 }
 [STAThread] static int Main(string[] a){
    try{
       System.Threading.Thread.CurrentThread.CurrentCulture=CultureInfo.InvariantCulture;
       dest=a[0];templates=a[1];mode=a[2];only=a[3];
       P=File.ReadLines("params.tsv").Skip(1).Where(s=>s.Trim()!="").Select(s=>s.Split('\t')).ToDictionary(s=>s[0],s=>double.Parse(s[1]));
       Log(dest+" "+mode+" "+only);
       foreach(var kv in P)Console.Write(kv.Key+"="+kv.Value+" ");Console.WriteLine();
       try{sw=(SldWorks)Marshal.GetActiveObject("SldWorks.Application");}
       catch(COMException){sw=new SldWorks();}
       sw.Visible=true;sw.UserControl=true;
       Log("SW "+sw.RevisionNumber()+" existing docs "+sw.GetDocumentCount());
       bool old=sw.CommandInProgress;
       try{
          sw.CommandInProgress=true;
          if(mode=="parts"||mode=="all"||mode=="verify")Parts();
          if(mode=="rebuild"||mode=="asm"||mode=="all"||mode=="check")Assembly();
          if(mode=="explode"||mode=="check-explode"){Layout();ExplodedView(mode=="explode");}
          Must(new[]{"parts","all","verify","asm","check","rebuild","explode","check-explode"}.Contains(mode),"mode");
          Log("PASS");
       }finally{try{Close();}finally{sw.CommandInProgress=old;}}
       return 0;
    }catch(Exception ex){Console.WriteLine(ex);return 1;}
 }
}
