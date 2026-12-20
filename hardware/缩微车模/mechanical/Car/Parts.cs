using System;
using SolidWorks.Interop.sldworks;
partial class Car {
 static double tire {get{return (V("Track")-V("Inside"))/2;}}
 static double railT {get{return V("Outer")-V("Clear");}}
 static double gearX {get{return V("Inside")/2-V("GearGap")-V("GearT");}}
 static void Parts(){
    double w=V("WheelD"),hub=V("HubD"),ax=V("Axle"),ms=V("MotorShaft"),g=V("GearT"),motor=V("MotorD");
    Part("Tyre",0x242933,w,w,tire,delegate{Ring(w,hub,tire); Shoulder(w,V("TyreEdge"));});
    Part("Hub",0xD7DFE6,hub,hub,tire,delegate{
       Ring(hub,ax,tire);
       Start(true);
       for(int i=0;i<6;i++)Circle(Math.Cos(pi*i/3)*V("SpokePCD")/2,Math.Sin(pi*i/3)*V("SpokePCD")/2,V("SpokeD"));
       Form("SpokeWindows",tire,true,true);
    });
    Part("Pinion",0xE2A451,0,0,g,delegate{Gear((int)V("Zp"),ms,g);});
    Part("WheelGear",0x486276,0,0,g,delegate{Gear((int)V("Zg"),ax,g);});
    Part("Motor",0x3C84B6,motor,motor,V("MotorL"),delegate{Ring(motor,0,V("MotorL"));
       FaceHoles(2,V("MotorL"),V("MotorBoltD"),V("MotorDepth"),
          new[]{0.0,V("MotorBoltR"),V("MotorL")},new[]{0.0,-V("MotorBoltR"),V("MotorL")});});
    double shaft=gearX+g-V("Clear")/2;
    Part("Rotor",0xC6D3DF,ms,ms,shaft,delegate{Ring(ms,0,shaft);});
    double len=(V("Track")-V("Clear"))/2;
    Part("Axle",0xA5B4C4,V("AxleHead"),V("AxleHead"),len+V("AxleCap"),delegate{
       Ring(ax,0,len);Start();Circle(0,0,V("AxleHead"));Form("Retainer",V("AxleCap"),false,false,false,true);
    });
    double gap=gearX-V("Clear")/2-railT-V("Play");
    Part("Spacer",0xB19764,V("AxleHead"),V("AxleHead"),gap,delegate{Ring(V("AxleHead"),ax,gap);});
    Part("RailScrew",0xC4D4DB,V("RailHead"),V("RailHead"),V("DeckT")+V("RailCap")+V("RailDepth"),delegate{
       Bolt(V("RailBolt"),V("DeckT")+V("RailDepth"),V("RailHead"),V("RailCap"));
    });
    Part("Post",0xC69349,V("PostD"),V("PostD"),V("PostH"),delegate{Ring(V("PostD"),V("Bolt"),V("PostH"));});
    double h=V("RailH"), baseY=V("Base")/2, off=(V("RailL")-V("DeckL"))/2;
    foreach(int side in signs)Part(side>0?"RightRail":"LeftRail",0x516375,V("RailL"),h,railT,delegate{
       Block(V("RailL"),h,railT);
       Start(true);Circle(side*off,0,ms);
       foreach(int j in signs)Circle(side*(j*baseY+off),0,ax);
       Form("ShaftSeats",railT,true,true);
       Start(true);foreach(int j in signs)Circle(side*off,j*V("MotorBoltR"),V("MotorClear"));
       Form("MotorMount",railT,true,true);
       Start(true);double u=side*(V("SideSlotY")+off),v=V("SideSlotLen")/2;
       foreach(int j in new[]{0,1})Slot(u-v,u+v,-j*V("SidePitch"),V("SideSlot"));
       Form("TailSlots",railT,true,true);
       FaceHoles(1,h/2,V("RailBolt"),V("RailDepth"),new[]{side*(V("OuterY")+off),h/2,railT/2},new[]{side*(V("BackY")+off),h/2,railT/2});
    });
    double md=V("HeadD"),mh=V("HeadT"),ml=railT+V("MotorDepth");
    Part("MotorScrew",0xD4C099,md,md,ml+mh,delegate{Bolt(V("MotorBoltD"),ml,md,mh);});
    double hd=V("WasherD"),ht=V("WasherH"),stack=V("DeckT")+V("BoardT")+V("PostH");
    Part("BoardScrew",0xC2CAD2,hd,hd,stack+2*ht,delegate{Bolt(V("Bolt"),stack+ht,hd,ht);});
    Part("BoardNut",0xD8B163,hd,hd,ht,delegate{Ring(hd,V("Bolt"),ht);});
    double deck=V("DeckT"),span=V("PostSpan")/2;
    Part("Board",0x197C5C,V("BoardW"),V("BoardL"),V("BoardT"),delegate{
       Block(V("BoardW"),V("BoardL"),V("BoardT"),V("Corner"));
       Start();
       foreach(int i in signs)foreach(int j in signs)Circle(i*span,j*(V("PostY")-V("BackY"))/2,V("BoardHole"));
       Form("Mounts",V("BoardT"),true);
    });
    Part("Deck",0x748FA2,V("DeckW"),V("DeckL"),deck,delegate{
       Block(V("DeckW"),V("DeckL"),deck,V("Corner"));
       double y=V("VentY"),r=V("PCD")/Math.Sqrt(8);
       Start();Circle(0,y,V("Vent"));
       foreach(int i in signs)foreach(int j in signs)Circle(i*r,y+j*r,V("VentHole"));
       Form("CentralPort",deck,true);
       Start(true);
       foreach(int i in signs){
          Circle(i*V("Outer")/2,V("OuterY"),V("OuterD"));
          Circle(i*span,V("PostY"),V("PostHole"));
          Circle(i*V("AuxX"),V("AuxY"),V("PostHole"));
       }
       Form("MountHoles",deck,true,true);
       double sw=V("SlotW"),wide=V("SlotWide");
       Start(true);
       Twin(V("S2")/2,V("S1")/2,V("RowTop"),wide);
       Twin(V("S4")/2,V("S3")/2,V("RowTop"),wide);
       Slot(-V("S5")/2,V("S5")/2,V("RowTop"),wide);
       Twin(V("Slot1A"),V("Slot1B"),V("Slot1Y"),sw);Twin(V("Slot2A"),V("Slot2B"),V("Slot2Y"),sw);
       Twin(V("Slot3A"),V("Slot3B"),V("Slot3Y"),sw);Twin(V("Slot4A"),V("Slot4B"),V("Slot4Y"),sw);
       Twin(V("Slot5A"),V("Slot5B"),V("Slot5Y"),sw);Twin(V("Slot6A"),V("Slot6B"),V("Slot6Y"),sw);
       Twin(V("Slot7A"),V("Slot7B"),V("Slot7Y"),sw);Twin(V("Slot8A"),V("Slot8B"),V("Slot8Y"),sw);
       Form("CoolingSlots",deck,true,true);
       Start(true);
       Twin(V("S8")/2,V("S6")/2,V("Rear1Y"),wide);
       Twin(V("S7")/2,V("S6")/2,V("Rear2Y"),wide);
       Twin(V("TailX"),V("Outer")/2,V("BackY"),wide);
       Form("RearSlots",deck,true,true);
    });
 }
}
