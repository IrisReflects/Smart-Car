using System;
using System.IO;
using System.Linq;
using System.Globalization;
using System.Runtime.InteropServices;
using SolidWorks.Interop.sldworks;

class Plate {
    static SldWorks app;
    static ModelDoc2 doc;
    static string root;
    static double L,W,T,D,E,R; // mm, COM geometry uses m
    static string PathFor(string ext){return Path.Combine(root,"TestPlate."+ext);}
    static void Log(string s){Console.WriteLine(DateTime.Now.ToString("T")+" "+s);}
    static void Check(bool ok,string s){if(!ok)throw new Exception(s);}
    static void ReadParameters(){
        string line=File.ReadLines("plate.txt").First(x=>x.Trim().Length>0 && !x.StartsWith("#"));
        var a=line.Split(new[]{' ','\t'},StringSplitOptions.RemoveEmptyEntries).Select(double.Parse).ToArray();
        L=a[0]; W=a[1]; T=a[2]; D=a[3]; E=a[4]; R=a[5];
        Check(a.Length==6 && a.All(v=>v>0) && E>=R && E>D/2 && Math.Min(L,W)>2*E+D,"invalid dimensions");
        Log("mm L W T D E R = "+line);
    }
    static Body2 Solid(){
        var bodies=(object[])((PartDoc)doc).GetBodies2(0,false);
        Check(bodies!=null && bodies.Length==1,"expected one solid");
        return (Body2)bodies[0];
    }
    static void Start(Feature plane){
        doc.ClearSelection2(true);
        Check(plane.Select2(false,0),"plane");
        doc.SketchManager.InsertSketch(true);
        Check(doc.SketchManager.ActiveSketch!=null,"sketch");
    }
    static void Finish(string name){
        var sm=doc.SketchManager;
        doc.ClearSelection2(true);
        Feature origin=(Feature)doc.FirstFeature();
        while(origin!=null && origin.GetTypeName2()!="OriginProfileFeature")origin=(Feature)origin.GetNextFeature();
        var datum=((object[])((Sketch)origin.GetSpecificFeature2()).GetSketchPoints2())[0];
        int rc=sm.FullyDefineSketch(true,true,7,true,1,datum,1,datum,1,1);
        var sketch=sm.ActiveSketch;
        Log(name+" fullyDefine rc="+rc+" constraint="+sketch.GetConstrainedStatus());
        Feature f=(Feature)sketch;
        sm.InsertSketch(true);
        f.Name=name;
        doc.ClearSelection2(true);
        Check(f.Select2(false,0),"select sketch");
    }
    static void Build(string template){
        doc=(ModelDoc2)app.NewDocument(template,0,0,0);
        Check(doc!=null,"new document");
        Log("New part "+doc.GetTitle());
        Feature plane=(Feature)doc.FirstFeature();
        while(plane!=null && plane.GetTypeName2()!="RefPlane")plane=(Feature)plane.GetNextFeature();
        Check(plane!=null,"front plane");
        var sm=doc.SketchManager;
        var fm=doc.FeatureManager;
        Start(plane);
        sm.CreateCenterRectangle(0,0,0,L/2000,W/2000,0);
        Finish("Outline");
        Feature boss=fm.FeatureExtrusion2(true,false,false,0,0,T/1000,0,false,false,false,false,
            0,0,false,false,false,false,true,true,true,0,0,false);
        Check(boss!=null,"extrude"); boss.Name="Base";
        Log("Extruded");
        doc.ClearSelection2(true);
        int count=0;
        foreach(Edge edge in (object[])Solid().GetEdges()){
            double[] a=(double[])((Vertex)edge.GetStartVertex()).GetPoint();
            double[] b=(double[])((Vertex)edge.GetEndVertex()).GetPoint();
            if(Math.Abs(a[2]-b[2])>T/2000){
                Check(((Entity)edge).Select4(true,null),"select vertical edge"); count++;
            }
        }
        Check(count==4,"vertical edges");
        Feature fil=(Feature)fm.FeatureFillet3(2,R/1000,0,0,0,0,0,null,null,null,null,null,null,null);
        Check(fil!=null,"fillet"); fil.Name="Corners";
        Log("Filleted");
        Start(plane);
        foreach(int i in new[]{-1,1})foreach(int j in new[]{-1,1}){
            Check(sm.CreateCircleByRadius(i*(L/2-E)/1000,j*(W/2-E)/1000,0,D/2000)!=null,"circle");
        }
        Finish("HoleLayout");
        // Sketch is on z=0. Reverse the default cut so it crosses the boss.
        Feature cut=fm.FeatureCut4(true,false,true,1,0,T/1000,0,false,false,false,false,
            0,0,false,false,false,false,false,true,true,false,false,false,0,0,false,false);
        Check(cut!=null,"cut"); cut.Name="ThroughHoles";
        Log("Cut");
        doc.ClearSelection2(true);
        doc.ForceRebuild3(false);
        View();
    }
    static void View(){
        doc.ShowNamedView2("",7);
        doc.ViewZoomtofit2();
        doc.GraphicsRedraw2();
    }
    static void Save(string ext){
        int e=0,w=0;
        doc.ClearSelection2(true);
        bool ok=doc.Extension.SaveAs(PathFor(ext),0,ext=="SLDPRT"?1:3,null,ref e,ref w);
        Log("Save "+ext+" ok="+ok+" errors="+e+" warnings="+w);
        Check(ok && e==0 && new FileInfo(PathFor(ext)).Length>0,"save "+ext);
    }
    static void Close(){
        if(doc==null)return;
        string title=doc.GetTitle();
        app.CloseDoc(title); doc=null; Log("Closed "+title);
    }
    static bool Near(double a,double b){return Math.Abs(a-b)<0.0001;}
    static void Verify(bool native){
        int sketches=0,fully=0,features=0;
        for(Feature f=(Feature)doc.FirstFeature();f!=null;f=(Feature)f.GetNextFeature()){
            string type=f.GetTypeName2();
            if(type=="ProfileFeature" || new[]{"Base","Corners","ThroughHoles"}.Contains(f.Name) || !native){
                bool warning; int err=f.GetErrorCode2(out warning);
                Log("Tree "+f.Name+" ["+type+"] err="+err+" warning="+warning);
                if(native)Check(err==0,"feature "+f.Name);
                if(type=="ProfileFeature"){
                    int s=((Sketch)f.GetSpecificFeature2()).GetConstrainedStatus();
                    Log("  sketch constraint status="+s);
                    sketches++; if(s==3)fully++;
                }else features++;
                for(DisplayDimension dd=(DisplayDimension)f.GetFirstDisplayDimension();dd!=null;dd=(DisplayDimension)f.GetNextDisplayDimension(dd)){
                    Dimension dim=(Dimension)dd.GetDimension2(0);
                    Log("  "+dim.FullName+" = "+dim.SystemValue*1000+" mm");
                }
            }
        }
        if(native)Check(sketches==2 && features==3,"feature count");
        Body2 b=Solid();
        var extremes=new double[6];
        for(int k=0;k<6;k++){
            var dir=new double[3]; dir[k/2]=k%2==0?-1:1;
            double x,y,z;
            Check(b.GetExtremePoint(dir[0],dir[1],dir[2],out x,out y,out z),"extreme");
            extremes[k]=new[]{x,y,z}[k/2]*1000;
        }
        double[] bounds={-L/2,L/2,-W/2,W/2,0,T};
        Log("Xmin/max Ymin/max Zmin/max (mm) "+string.Join(" ",extremes));
        for(int k=0;k<6;k++)Check(Near(extremes[k],bounds[k]),"bounds");
        double v=((double[])b.GetMassProperties(1))[3]*1e9;
        double expected=(L*W-(4-Math.PI)*R*R-Math.PI*D*D)*T;
        Log("volume mm^3 "+v+" analytical "+expected);
        Check(Near(v,expected),"volume");
        double[] holes=new double[4],corners=new double[4];
        foreach(Face2 face in (object[])b.GetFaces()){
            Surface surf=(Surface)face.GetSurface();
            if(!surf.IsCylinder())continue;
            double[] p=(double[])surf.CylinderParams;
            double x=p[0]*1000,y=p[1]*1000,r=p[6]*1000;
            int bit=(x>0?1:0)+(y>0?2:0);
            double area=face.GetArea()*1e6;
            Log("cyl x="+x+" y="+y+" R="+r+" area="+area);
            Check(Near(Math.Abs(p[5]),1),"axis");
            if(Near(r,D/2) && Near(Math.Abs(x),L/2-E) && Near(Math.Abs(y),W/2-E)){
                holes[bit]+=area;
            }else{
                Check(Near(r,R)&&Near(Math.Abs(x),L/2-R)&&Near(Math.Abs(y),W/2-R),"corner"); corners[bit]+=area;
            }
        }
        Check(holes.All(a=>Near(a,Math.PI*D*T)) && corners.All(a=>Near(a,Math.PI*R*T/2)),"four holes + four fillets");
    }
    [STAThread] static int Main(string[] args){
        try{
            System.Threading.Thread.CurrentThread.CurrentCulture=CultureInfo.InvariantCulture;
            root=args[0]; string mode=args[2]; Log(root+" "+mode);
            ReadParameters();
            try{app=(SldWorks)Marshal.GetActiveObject("SldWorks.Application");}
            catch(COMException){app=new SldWorks();}
            app.Visible=true; app.UserControl=true;
            Log("SW "+app.RevisionNumber()+" open docs "+app.GetDocumentCount());
            bool busy=app.CommandInProgress;
            try{
                app.CommandInProgress=true;
                if(mode=="build"){
                    foreach(string ext in new[]{"SLDPRT","step","stl"})Check(!File.Exists(PathFor(ext)),"use new output folder");
                    Build(args[1]); Verify(true);
                    Save("SLDPRT"); Save("step"); Save("stl"); Close();
                }
                if(mode=="build" || mode=="check"){
                    int e=0,w=0;
                    Check(app.GetOpenDocumentByName(PathFor("SLDPRT"))==null,"already open");
                    doc=app.OpenDoc6(PathFor("SLDPRT"),1,1,"",ref e,ref w);
                    Log("OpenDoc6 errors="+e+" warnings="+w);
                    Check(doc!=null && e==0,"reopen");
                    doc.ForceRebuild3(false); Verify(true); View();
                    Log("SaveBMP="+doc.SaveBMP(PathFor("bmp"),1400,1000)); Close();
                } else if(mode=="step" || mode=="stl" || mode=="cq"){
                    int e=0;
                    string file=mode=="cq"?Path.Combine(root,"Comparison.step"):PathFor(mode);
                    Check(app.GetOpenDocumentByName(file)==null,"already open");
                    Log("3D Interconnect="+app.GetUserPreferenceToggle(691)+" template="+app.GetUserPreferenceStringValue(8));
                    Log("LoadFile4 "+file);
                    doc=app.LoadFile4(file,"",null,ref e);
                    if(doc==null && mode!="stl"){
                        Log("LoadFile4 error="+e+"; use explicit template + InsertImportedFeature");
                        doc=(ModelDoc2)app.NewDocument(args[1],0,0,0);
                        object imported=((PartDoc)doc).InsertImportedFeature(file,out e);
                        Log("InsertImportedFeature status="+e+" returned "+(imported!=null));
                    }
                    Check(doc!=null && e==0,"import error "+e);
                    Log("imported "+doc.GetTitle()+" error="+e);
                    if(mode!="stl")Verify(false);
                    Close();
                } else throw new Exception("unknown mode");
                Log("PASS");
            }finally{try{Close();}finally{app.CommandInProgress=busy;}}
            return 0;
        }catch(Exception ex){Console.WriteLine(ex);return 1;}
    }
}
