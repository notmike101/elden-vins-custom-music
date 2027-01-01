using SoulsFormats;
using SoulsFormats.Cryptography;
using System.Text.Json;
var root=Path.GetFullPath(args[0]);
var baseline=Path.Combine(root,"deck-baseline");
Oodle.SearchPaths.Add(Path.Combine(baseline,"game"));
if(args.Length>1 && args[1]=="--entity-refs"){
 var ids=File.ReadLines(args[2]).Select(x=>x.Trim()).Where(x=>x.Length>0).Select(uint.Parse).ToHashSet();var mapRows=new List<object>();
 foreach(var file in Directory.GetFiles(Path.Combine(baseline,"vanilla-event"),"*.emevd.dcx")){
  var name=Path.GetFileName(file);var path=Path.Combine(baseline,"vins","event",name);if(!File.Exists(path))path=file;
  var doc=EMEVD.Read(path);
  foreach(var ev in doc.Events){
   var hits=new HashSet<uint>();foreach(var i in ev.Instructions)for(int j=0;j+4<=i.ArgData.Length;j+=4){var u=BitConverter.ToUInt32(i.ArgData,j);if(ids.Contains(u))hits.Add(u);}
   if(hits.Count==0)continue;
   mapRows.Add(new{map=name,eventId=ev.ID,rest=ev.RestBehavior.ToString(),entities=hits,instructions=ev.Instructions.Select((i,index)=>new{index,bank=i.Bank,id=i.ID,args=Convert.ToHexString(i.ArgData),param=ev.Parameters.Where(p=>p.InstructionIndex==index).Select(p=>new{target=p.TargetStartByte,source=p.SourceStartByte,length=p.ByteCount}).ToArray()}).ToArray()});
  }
 }
 File.WriteAllText(Path.Combine(baseline,"target-entity-events.json"),JsonSerializer.Serialize(mapRows));Console.WriteLine($"entity refs {mapRows.Count}");return;
}
if(args.Length>1 && args[1]=="--dump-msb"){
 var allMaps=new List<object>();
 foreach(var path in Directory.GetFiles(Path.Combine(baseline,"maps"),"*.msb.dcx").Concat(Directory.GetFiles(Path.Combine(baseline,"vins-maps"),"*.msb.dcx")).GroupBy(Path.GetFileName,StringComparer.OrdinalIgnoreCase).Select(g=>g.Last())){
  try{var doc=MSBE.Read(path);allMaps.Add(new{map=Path.GetFileName(path),parts=doc.Parts.Enemies.Select(e=>new{e.Name,e.ModelName,e.EntityID,e.NPCParamID,e.ThinkParamID,e.CharaInitID,e.EntityGroupIDs,pos=new{e.Position.X,e.Position.Y,e.Position.Z}}).ToArray()});}
  catch(Exception e){Console.WriteLine(Path.GetFileName(path)+": "+e.Message);}
 }
 File.WriteAllText(Path.Combine(baseline,"effective-map-enemies.json"),JsonSerializer.Serialize(allMaps));Console.WriteLine($"MSB maps {allMaps.Count}");return;
}
if(args.Length>1 && args[1]=="--dump-map"){
 var names=args.Skip(2).ToArray();var maps=new List<object>();
 foreach(var name in names){
  if(Path.GetFileName(name)!=name||!name.EndsWith(".emevd.dcx"))throw new Exception("bad map");
  var path=Path.Combine(baseline,"vins","event",name);if(!File.Exists(path))path=Path.Combine(baseline,"vanilla-event",name);
  if(!File.Exists(path))continue;var doc=EMEVD.Read(path);
  maps.Add(new{map=name,events=doc.Events.Select(ev=>new{eventId=ev.ID,rest=ev.RestBehavior.ToString(),instructions=ev.Instructions.Select((i,index)=>new{index,bank=i.Bank,id=i.ID,args=Convert.ToHexString(i.ArgData),param=ev.Parameters.Where(p=>p.InstructionIndex==index).Select(p=>new{target=p.TargetStartByte,source=p.SourceStartByte,length=p.ByteCount}).ToArray()}).ToArray()}).ToArray()});
 }
 File.WriteAllText(Path.Combine(baseline,"targeted-event-dump.json"),JsonSerializer.Serialize(maps));Console.WriteLine($"maps {maps.Count}");return;
}
var paramdef=PARAMDEF.XmlDeserialize(Path.Combine(root,"tools","WwiseValueToStrConvertParamFormat.xml"));
var map=new Dictionary<string,object>();
foreach(var type in new[]{"game","vins"}) {
    var binder=RegulationDecryptor.DecryptERRegulation(Path.Combine(baseline,type,"regulation.bin"));
    var file=binder.Files.Single(x=>x.Name.EndsWith("WwiseValueToStrParam_BgmBossChrIdConv.param",StringComparison.OrdinalIgnoreCase));
    var param=PARAM.Read(file.Bytes);
    param.ApplyParamdef(paramdef);
    map[type]=param.Rows.Select(x=>new {id=x.ID,name=x.Name,state=x["ParamStr"].Value}).ToArray();
}
var npcText=new Dictionary<int,string>();
var msgDir=Path.Combine(baseline,"game","msg","engus");
var msgs=Directory.GetFiles(msgDir,"item*.msgbnd.dcx").Order().ToList();
msgs.Add(Path.Combine(baseline,"vins","msg","item_dlc02.msgbnd.dcx"));
foreach(var path in msgs) {
    var binder=BND4.Read(path);
    foreach(var file in binder.Files.Where(x=>x.Name.Contains("NpcName",StringComparison.OrdinalIgnoreCase))) {
        var fmg=FMG.Read(file.Bytes);
        foreach(var entry in fmg.Entries.Where(e=>!string.IsNullOrWhiteSpace(e.Text)))npcText[entry.ID]=entry.Text;
    }
}
Console.WriteLine($"NpcName {npcText.Count}");
var rows=new List<object>();
int filecount=0;
var vanilla=Path.Combine(baseline,"vanilla-event");
var vins=Path.Combine(baseline,"vins","event");
foreach(var path in Directory.GetFiles(vanilla,"*.emevd.dcx").Order()) {
    var name=Path.GetFileName(path);
    var alternate=Path.Combine(vins,name);
    var effective=File.Exists(alternate)?alternate:path;
    var doc=EMEVD.Read(effective);
    filecount++;
    foreach(var ev in doc.Events) {
        if(!ev.Instructions.Any(i=>(i.Bank==2003 && i.ID==11)||(i.Bank==2010 && (i.ID==10||i.ID==12))||(i.Bank==2000&&(i.ID==0||i.ID==6)&&i.ArgData.Length>=8&&new long[]{9005822,9005823,9005824,90005872,90005885}.Contains(BitConverter.ToUInt32(i.ArgData,4)))))continue;
        rows.Add(new {map=name,source=effective==alternate?"vins":"game",eventId=ev.ID,rest=ev.RestBehavior.ToString(),
            instructions=ev.Instructions.Select((i,index)=>new {index,bank=i.Bank,id=i.ID,args=Convert.ToHexString(i.ArgData),
                param=ev.Parameters.Where(p=>p.InstructionIndex==index).Select(p=>new{target=p.TargetStartByte,source=p.SourceStartByte,length=p.ByteCount}).ToArray()}).ToArray()});
    }
}
var result=new{filecount,paramsBySource=map,npcText,events=rows};
File.WriteAllText(Path.Combine(baseline,"effective-bgm-events.json"),JsonSerializer.Serialize(result,new JsonSerializerOptions{WriteIndented=true}));
Console.WriteLine($"files={filecount} events={rows.Count}");




var all=new List<object>();
foreach(var path in Directory.GetFiles(vanilla,"*.emevd.dcx").Order()){
 var name=Path.GetFileName(path);var alternate=Path.Combine(vins,name);var effective=File.Exists(alternate)?alternate:path;
 var doc=EMEVD.Read(effective);
 foreach(var ev in doc.Events) {
  var instr=ev.Instructions.Select((i,index)=>new {i,index}).Where(z=>(z.i.Bank==2000&&(z.i.ID==0||z.i.ID==6))||(z.i.Bank==2003&&z.i.ID==11)||(z.i.Bank==2010&&(z.i.ID==10||z.i.ID==12))).ToArray();
  if(instr.Length==0)continue;
  all.Add(new{map=name,source=effective==alternate?"vins":"game",eventId=ev.ID,rest=ev.RestBehavior.ToString(),instructions=instr.Select(z=>new{index=z.index,bank=z.i.Bank,id=z.i.ID,args=Convert.ToHexString(z.i.ArgData),param=ev.Parameters.Where(p=>p.InstructionIndex==z.index).Select(p=>new{target=p.TargetStartByte,source=p.SourceStartByte,length=p.ByteCount}).ToArray()}).ToArray()});
 }
}
File.WriteAllText(Path.Combine(baseline,"all-bgm-init-healthbars.json"),JsonSerializer.Serialize(all));
Console.WriteLine($"all relevant events={all.Count}");
