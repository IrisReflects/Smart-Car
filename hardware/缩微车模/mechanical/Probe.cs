using System;
using SolidWorks.Interop.sldworks;
using System.Runtime.InteropServices;
class Probe {
 [STAThread] static void Main(){
 SldWorks sw;
 try{sw=(SldWorks)Marshal.GetActiveObject("SldWorks.Application");Console.WriteLine("attached");}
 catch(COMException e){Console.WriteLine(e); sw=new SldWorks();}
 Console.WriteLine(sw.RevisionNumber()); sw.Visible=true;sw.UserControl=true;Console.WriteLine(sw.GetDocumentCount());}
}
