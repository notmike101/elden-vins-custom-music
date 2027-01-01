using SoulsFormats;
using SoulsFormats.Cryptography;
using System.Text.Json;
var root=Path.GetFullPath(args[0]);
var baseline=Path.Combine(root,"deck-baseline");
if(args.Length>1&&args[1]=="--self-test-field"){
 var ev=new EMEVD.Event(1,EMEVD.Event.RestBehaviorType.Restart);
 foreach(byte group in new byte[]{1,2,2}){
  var idx=ev.Instructions.Count;
  ev.Instructions.Add(new EMEVD.Instruction(3,33,new byte[]{group,0,0,0,0,0,0,0,1,0,0,0}));
  ev.Parameters.Add(new EMEVD.Parameter(idx,4,8,4));
 }
 ev.Instructions.Add(new EMEVD.Instruction(4,0,new byte[]{0,0,0,0}));
 var unrelated=ev.Instructions[3];
 FixFieldFeedback(ev);
 for(int i=0;i<3;i++){
  var ins=ev.Instructions[i];var prm=ev.Parameters[i];
  if(ins.Bank!=3||ins.ID!=3||BitConverter.ToUInt32(ins.ArgData,4)!=10000||
    BitConverter.ToSingle(ins.ArgData,12)!=(i==0?120f:160f)||prm.TargetStartByte!=8||
    prm.SourceStartByte!=0||prm.ByteCount!=4||prm.InstructionIndex!=i)
   throw new Exception("Synthetic field feedback test failed");
 }
 if(!ReferenceEquals(unrelated,ev.Instructions[3])||ev.Instructions.Count!=4)
  throw new Exception("Unrelated instruction changed");
 try{FixFieldFeedback(ev);throw new Exception("Expected stale clone to fail");}
 catch(InvalidDataException){}

 EMEVD.Instruction Reset(int parameter,int state)=>new EMEVD.Instruction(2010,10,BitConverter.GetBytes(parameter).Concat(BitConverter.GetBytes(state)).ToArray());
 var fieldStop=new EMEVD.Event(2,EMEVD.Event.RestBehaviorType.Restart);
 fieldStop.Instructions.AddRange(new[]{Reset(123,0),Reset(123,-2),Reset(456,-2),Reset(123,-2)});
 FixFieldReset(fieldStop,123,false);
 if(!fieldStop.Instructions.Select(ins=>BitConverter.ToInt32(ins.ArgData,4)).SequenceEqual(new[]{0,-1,-2,-1}))
  throw new Exception("Synthetic field reset failed");
 var aiStop=new EMEVD.Event(3,EMEVD.Event.RestBehaviorType.Restart);
 aiStop.Instructions.AddRange(new[]{Reset(123,0),Reset(123,-1),new EMEVD.Instruction(1001,0,new byte[4]),Reset(123,-2),new EMEVD.Instruction(1000,4,new byte[4])});
 var wait=aiStop.Instructions[2];var restart=aiStop.Instructions[4];
 FixFieldReset(aiStop,123,true);
 if(aiStop.Instructions.Count!=4||BitConverter.ToInt32(aiStop.Instructions[1].ArgData,4)!=-1||
   !ReferenceEquals(wait,aiStop.Instructions[2])||!ReferenceEquals(restart,aiStop.Instructions[3]))
  throw new Exception("Synthetic AI reset failed");
 try{FixFieldReset(aiStop,123,true);throw new Exception("Expected stale AI stop shape to fail");}
 catch(InvalidDataException){}
 Console.WriteLine("Synthetic field feedback, native reset, AI exit, retained instructions and stale-shape refusal verified.");
 return;
}
if(args.Length>1&&args[1]=="--field-fix"){
 var src=Path.Combine(root,"custom-full-candidate","package","event");
 var dst=Path.Combine(root,"field-fixed-events");
 if(Directory.Exists(dst))throw new IOException("Field patch destination already exists");
 Oodle.SearchPaths.Add(Path.Combine(baseline,"game"));
 using var fieldPlan=JsonDocument.Parse(File.ReadAllText(Path.Combine(baseline,"custom-full-plan.json")));
 var entries=fieldPlan.RootElement.GetProperty("plan").EnumerateArray().ToArray();
 var fields=entries.Where(a=>a.TryGetProperty("field_patches",out _))
  .SelectMany(a=>a.GetProperty("field_patches").EnumerateArray().Select(p=>new{
   map=p.GetProperty("map").GetString()!,local=p.GetProperty("local_event").GetInt64(),param=a.GetProperty("new_param").GetInt32(),ai=false})).ToArray();
 var ais=entries.Where(a=>a.TryGetProperty("ai_patches",out _))
  .SelectMany(a=>a.GetProperty("ai_patches").EnumerateArray().Select(p=>new{
   map=p.GetProperty("map").GetString()!,local=p.GetProperty("local_event").GetInt64(),param=a.GetProperty("new_param").GetInt32(),ai=true})).ToArray();
 if(fields.Length==0)throw new InvalidDataException("No field event clones found");
 Directory.CreateDirectory(dst);
 foreach(var group in fields.Concat(ais).GroupBy(x=>x.map)){
  if(Path.GetFileName(group.Key)!=group.Key||!group.Key.EndsWith(".emevd.dcx"))
   throw new InvalidDataException("Invalid map name");
  var doc=EMEVD.Read(Path.Combine(src,group.Key));
  foreach(var item in group){
   var ev=doc.Events.Single(x=>x.ID==item.local);
   if(!item.ai)FixFieldFeedback(ev);
   FixFieldReset(ev,item.param,item.ai);
  }
  var outputPath=Path.Combine(dst,group.Key);var fingerprint=EventFingerprint(doc);
  doc.Write(outputPath);
  if(EventFingerprint(EMEVD.Read(outputPath))!=fingerprint)throw new Exception("Field reread mismatch "+group.Key);
 }
 Console.WriteLine($"Verified {fields.Length*3} corrected feedback conditions, {fields.Length*2} native reset operands and {ais.Length} removed deliberate-silence instructions in {fields.Length+ais.Length} event clones across {fields.Concat(ais).Select(x=>x.map).Distinct().Count()} maps.");
 return;
}
// Native Field Battle BGM Active goes false once custom music starts. A cloned
// event that checks this state tears down its own music shortly after starting.
// Preserve the original AI/combat/death/rest/retry lifecycle; replace only the
// three circular feedback conditions with proximity to the exact actor.
void FixFieldFeedback(EMEVD.Event clone){
 var affected=new List<(int index, EMEVD.Instruction old, EMEVD.Parameter parameter)>();
 for(int i=0;i<clone.Instructions.Count;i++){
  var old=clone.Instructions[i];
  if(old.Bank!=3||old.ID!=33)continue;
  var prm=clone.Parameters.Single(x=>x.InstructionIndex==i);
  if(prm.TargetStartByte!=4||prm.SourceStartByte!=8||prm.ByteCount!=4||
    old.ArgData.Length!=12||old.ArgData[8]!=1)
   throw new InvalidDataException("Unexpected native field condition");
  affected.Add((i,old,prm));
 }
 if(affected.Count!=3)throw new InvalidDataException($"Expected 3 field conditions in {clone.ID}, found {affected.Count}");
 foreach(var (index,old,prm) in affected){
  byte groupId=old.ArgData[0];
  float radius=groupId==1?120f:160f;
  uint[] words={(uint)groupId|0x100u,10000,0,BitConverter.SingleToUInt32Bits(radius),1};
  clone.Instructions[index]=new EMEVD.Instruction(3,3,words.SelectMany(BitConverter.GetBytes).ToArray()){Layer=old.Layer};
  prm.TargetStartByte=8;prm.SourceStartByte=0;
 }
}

if(args.Length>1&&args[1]=="--phase-fix"){
 var src=Path.Combine(root,"custom-full-candidate","package","event");var dst=Path.Combine(root,"phase-fixed-events");if(Directory.Exists(dst))throw new IOException("phase patch destination already exists");Directory.CreateDirectory(dst);Oodle.SearchPaths.Add(Path.Combine(baseline,"game"));
 EMEVD.Instruction Raw(int bank,int id,params uint[] words)=>new EMEVD.Instruction(bank,id,words.SelectMany(BitConverter.GetBytes).ToArray());
 EMEVD.Instruction Music(int param,int state)=>Raw(2010,10,(uint)param,unchecked((uint)state));
 void Insert(EMEVD.Event ev,int index,params EMEVD.Instruction[] ins){foreach(var prm in ev.Parameters.Where(z=>z.InstructionIndex>=index))prm.InstructionIndex+=ins.Length;ev.Instructions.InsertRange(index,ins);}
 void Rewrite(string map,Action<EMEVD> action){var d=EMEVD.Read(Path.Combine(src,map));action(d);var fingerprint=EventFingerprint(d);var output=Path.Combine(dst,map);d.Write(output);if(EventFingerprint(EMEVD.Read(output))!=fingerprint)throw new Exception("phase reread mismatch "+map);Console.WriteLine(map);}
 Rewrite("m13_00_00_00.emevd.dcx",d=>{foreach(var (id,state) in new[]{(13002844,0),(13002845,1)}){var ev=d.Events.Single(z=>z.ID==id);var inst=ev.Instructions[1];if(inst.Bank!=2010||inst.ID!=10||!inst.ArgData.SequenceEqual(Music(512000,state).ArgData)||ev.Parameters.Any(z=>z.InstructionIndex==1))throw new InvalidDataException("Placidusax phase signal mismatch");ev.Instructions[1]=Music(830023,2);}});
 Rewrite("m31_22_00_00.emevd.dcx",d=>{var e2=d.Events.Single(z=>z.ID==31222811);var e3=d.Events.Single(z=>z.ID==31222812);if(e2.Instructions[11].Bank!=2003||e2.Instructions[11].ID!=11||e2.Instructions[11].ArgData[0]!=1||BitConverter.ToUInt32(e2.Instructions[11].ArgData,4)!=31220802||e3.Instructions[12].Bank!=2003||e3.Instructions[12].ID!=11||e3.Instructions[12].ArgData[0]!=1||BitConverter.ToUInt32(e3.Instructions[12].ArgData,4)!=31220800)throw new Exception("Spiritcaller phase check");Insert(e2,12,Music(830096,1));Insert(e3,13,Music(830096,2));});
 Rewrite("m28_00_00_00.emevd.dcx",d=>{var e=d.Events.Single(z=>z.ID==28002830);if(e.Instructions[12].Bank!=1001||e.Instructions[12].ID!=1||e.Instructions[13].Bank!=1003||e.Instructions[13].ID!=1||!e.Parameters.Any(z=>z.InstructionIndex==13&&z.SourceStartByte==20))throw new InvalidDataException("Midra phase check");Insert(e,13,Raw(1003,1,0x101,28002802),Music(830100,0));});
 Rewrite("m60_42_55_00.emevd.dcx",d=>{const uint id=90830150,actor=1042550800;if(d.Events.Any(x=>x.ID==id))throw new Exception("phase monitor collision");var e=new EMEVD.Event(id,EMEVD.Event.RestBehaviorType.Restart);uint F(float f)=>BitConverter.SingleToUInt32Bits(f);e.Instructions.AddRange(new[]{Raw(2000,2,0),Raw(4,9,1,actor,3,F(1)),Raw(4,7,1,actor,1,F(1)),Raw(4,0,1,actor,0,F(1)),Raw(4,2,1,actor,5,F(.55f),0,F(1)),Raw(3,3,0x101,10000,actor,F(150),1),Raw(4,0,1,10000,0,F(1)),Raw(0,0,0x00010100),Raw(1001,0,F(1.2f)),Music(830150,1),Raw(4,9,2,actor,3,F(1)),Raw(4,7,2,actor,1,F(1)),Raw(3,3,0x102,10000,actor,F(150),1),Raw(0,0,0x000200ff),Raw(4,0,0xff,actor,1,F(1)),Raw(4,0,0xff,10000,1,F(1)),Raw(0,0,0x00ff0100),Raw(1000,4,1)});var init=d.Events.Single(z=>z.ID==0);Insert(init,0,Raw(2000,0,0,id,0));d.Events.Add(e);});
 return;
}
// Native instruction -1 releases a custom boss route to ordinary outdoor BGM.
// -2 requests deliberate silence and must remain intact for non-generated cases.
void FixFieldReset(EMEVD.Event ev,int parameter,bool ai){
 var stops=ev.Instructions.Select((ins,index)=>(ins,index)).Where(x=>
  x.ins.Bank==2010&&x.ins.ID==10&&x.ins.ArgData.Length==8&&
  BitConverter.ToInt32(x.ins.ArgData,0)==parameter&&BitConverter.ToInt32(x.ins.ArgData,4)==-2).ToArray();
 if(stops.Length!=(ai?1:2))throw new InvalidDataException("Unexpected generated field/AI stop count "+ev.ID);
 if(ai){
  var stop=stops[0];
  if(ev.Parameters.Count!=0||stop.index<2)throw new InvalidDataException("AI lifecycle shape mismatch "+ev.ID);
  var prior=ev.Instructions[stop.index-2];
  if(prior.Bank!=2010||prior.ID!=10||prior.ArgData.Length!=8||
    BitConverter.ToInt32(prior.ArgData,0)!=parameter||BitConverter.ToInt32(prior.ArgData,4)!=-1)
   throw new InvalidDataException("AI lifecycle reset mismatch "+ev.ID);
  ev.Instructions.RemoveAt(stop.index);
 }else{
  if(stops.Any(x=>ev.Parameters.Any(p=>p.InstructionIndex==x.index)))
   throw new InvalidDataException("Field stop parameter mismatch "+ev.ID);
  foreach(var stop in stops)BitConverter.GetBytes(-1).CopyTo(stop.ins.ArgData,4);
 }
}
var output=Path.Combine(root,args.Length>1?args[1]:"custom-common-candidate","package");
if(Directory.Exists(output))throw new IOException("candidate path already exists");
Directory.CreateDirectory(output);Directory.CreateDirectory(Path.Combine(output,"event"));
Oodle.SearchPaths.Add(Path.Combine(baseline,"game"));
var plan=JsonDocument.Parse(File.ReadAllText(Path.Combine(baseline,args.Length>2?args[2]:"custom-common-plan.json"))).RootElement.GetProperty("plan").EnumerateArray().ToArray();
var def=PARAMDEF.XmlDeserialize(Path.Combine(root,"tools","WwiseValueToStrConvertParamFormat.xml"));
const string paramName="WwiseValueToStrParam_BgmBossChrIdConv.param";
var originalPath=Path.Combine(baseline,"vins","regulation.bin");
var binder=RegulationDecryptor.DecryptERRegulation(originalPath);
var otherFiles=binder.Files.Where(x=>!x.Name.EndsWith(paramName,StringComparison.OrdinalIgnoreCase)).ToDictionary(x=>x.Name,x=>Convert.ToHexString(System.Security.Cryptography.SHA256.HashData(x.Bytes)));
var bfile=binder.Files.Single(x=>x.Name.EndsWith(paramName,StringComparison.OrdinalIgnoreCase));
var p=PARAM.Read(bfile.Bytes);p.ApplyParamdef(def);
string Fingerprint(PARAM.Row row)=>JsonSerializer.Serialize(new{row.ID,row.Name,cells=row.Cells.Select(x=>x.Value).ToArray()});
var originalRows=p.Rows.ToDictionary(x=>x.ID,Fingerprint);
foreach(var a in plan){
 var newId=a.GetProperty("new_param").GetInt32();var newState=a.GetProperty("new_state").GetString()!;
 var oldId=a.TryGetProperty("base_param",out var bpid)?bpid.GetInt32():a.GetProperty("patches")[0].GetProperty("old_param").GetInt32();
 if(p.Rows.Any(x=>x.ID==newId)||newId>=1000000||newState.Length>31)throw new InvalidDataException("new row collision or size");
 var row=new PARAM.Row(p.Rows.Single(x=>x.ID==oldId)){ID=newId,Name="Custom soundtrack "+newState};
 row["ParamStr"].Value=newState;p.Rows.Add(row);
}
p.Rows=p.Rows.OrderBy(x=>x.ID).ToList();
bfile.Bytes=p.Write();
var outReg=Path.Combine(output,"regulation.bin");
RegulationDecryptor.EncryptERRegulation(outReg,binder);
var verify=RegulationDecryptor.DecryptERRegulation(outReg);
if(verify.Files.Count!=binder.Files.Count)throw new Exception("regulation file count");
foreach(var f in verify.Files.Where(x=>!x.Name.EndsWith(paramName,StringComparison.OrdinalIgnoreCase))){
 if(otherFiles[f.Name]!=Convert.ToHexString(System.Security.Cryptography.SHA256.HashData(f.Bytes)))throw new Exception("non-BGM binder file changed");
}
var q=PARAM.Read(verify.Files.Single(x=>x.Name.EndsWith(paramName,StringComparison.OrdinalIgnoreCase)).Bytes);q.ApplyParamdef(def);
if(q.Rows.Count!=originalRows.Count+plan.Length)throw new Exception("row count");
foreach(var row in q.Rows.Where(x=>originalRows.ContainsKey(x.ID)))if(originalRows[row.ID]!=Fingerprint(row))throw new Exception("existing row changed");
foreach(var a in plan)if((string)q.Rows.Single(x=>x.ID==a.GetProperty("new_param").GetInt32())["ParamStr"].Value!=a.GetProperty("new_state").GetString())throw new Exception("new row mismatch");
string EventFingerprint(EMEVD e)=>JsonSerializer.Serialize(new{e.Format,e.LinkedFileOffsets,e.StringData,events=e.Events.Select(ev=>new{ev.ID,ev.RestBehavior,parameters=ev.Parameters.Select(x=>new{x.InstructionIndex,x.TargetStartByte,x.SourceStartByte,x.ByteCount,x.UnkID}).ToArray(),instructions=ev.Instructions.Select(x=>new{x.Bank,x.ID,x.ArgData,x.Layer}).ToArray()}).ToArray()});
var all=plan.SelectMany(a=>a.GetProperty("patches").EnumerateArray().Select(x=>new{patch=x,newId=a.GetProperty("new_param").GetInt32(),entity=x.TryGetProperty("entity",out var pe)?pe.GetUInt32():a.GetProperty("entity").GetUInt32()})).ToArray();
var fieldAll=plan.Where(a=>a.TryGetProperty("field_patches",out _)).SelectMany(a=>a.GetProperty("field_patches").EnumerateArray().Select(x=>new{patch=x,newId=a.GetProperty("new_param").GetInt32()})).ToArray();
var common=EMEVD.Read(Path.Combine(baseline,"vins","event","common_func.emevd.dcx"));
var aiAll=plan.Where(a=>a.TryGetProperty("ai_patches",out _)).SelectMany(a=>a.GetProperty("ai_patches").EnumerateArray().Select(x=>new{patch=x,newId=a.GetProperty("new_param").GetInt32()})).ToArray();
var patchedMaps=all.Select(x=>x.patch.GetProperty("map").GetString()!).Concat(fieldAll.Select(x=>x.patch.GetProperty("map").GetString()!)).Concat(aiAll.Select(x=>x.patch.GetProperty("map").GetString()!)).Distinct();
foreach(var map in patchedMaps){
 if(Path.GetFileName(map)!=map||!map.EndsWith(".emevd.dcx"))throw new Exception("invalid map");
 var path=Path.Combine(baseline,"vins","event",map);if(!File.Exists(path))path=Path.Combine(baseline,"vanilla-event",map);
 var doc=EMEVD.Read(path);
 foreach(var x in all.Where(x=>x.patch.GetProperty("map").GetString()==map)){
  var evt=doc.Events.Single(z=>z.ID==x.patch.GetProperty("event").GetInt64());
  int i=x.patch.GetProperty("instruction").GetInt32(),offset=x.patch.GetProperty("offset").GetInt32();
  var inst=evt.Instructions[i];var data=inst.ArgData;
  if(inst.Bank!=2000||inst.ID!=(x.patch.TryGetProperty("init_id",out var pid)?pid.GetInt32():6)||BitConverter.ToUInt32(data,4)!=x.patch.GetProperty("template").GetUInt32()||BitConverter.ToUInt32(data,8)!=x.entity||BitConverter.ToInt32(data,offset)!=x.patch.GetProperty("old_param").GetInt32()||evt.Parameters.Any(z=>z.InstructionIndex==i&&z.TargetStartByte<offset+4&&z.TargetStartByte+z.ByteCount>offset))throw new InvalidDataException("unexpected callsite "+map);
  BitConverter.GetBytes(x.newId).CopyTo(data,offset);
 }
 foreach(var x in fieldAll.Where(x=>x.patch.GetProperty("map").GetString()==map)){
  var patch=x.patch;var evt=doc.Events.Single(z=>z.ID==patch.GetProperty("event").GetInt64());
  var idx=patch.GetProperty("instruction").GetInt32();var inst=evt.Instructions[idx];var original=patch.GetProperty("args").EnumerateArray().SelectMany(v=>BitConverter.GetBytes(v.GetUInt32())).ToArray();
  if(inst.Bank!=2000||inst.ID!=6||!inst.ArgData.SequenceEqual(original)||evt.Parameters.Any(z=>z.InstructionIndex==idx))throw new InvalidDataException("unexpected field callsite "+map);
  var local=patch.GetProperty("local_event").GetInt64();if(doc.Events.Any(z=>z.ID==local))throw new Exception("local event collision "+map);
  var templateId=patch.TryGetProperty("template",out var templateProperty)?templateProperty.GetInt64():90005870;var fieldTemplate=common.Events.Single(x=>x.ID==templateId);var points=templateId==90005871?new[]{12,30,41,59}:new[]{12,28,37,53};var clone=new EMEVD.Event(local,fieldTemplate.RestBehavior);var mapIndex=new Dictionary<int,int>();
  for(int i=0;i<fieldTemplate.Instructions.Count;i++){
   var source=fieldTemplate.Instructions[i];mapIndex[i]=clone.Instructions.Count;
   clone.Instructions.Add(new EMEVD.Instruction(source.Bank,source.ID,source.ArgData.ToArray()){Layer=source.Layer});
   if(points.Contains(i)){
    if(source.Bank!=2003||source.ID!=11||source.ArgData[0]!=(i==points[0]||i==points[2]?1:0))throw new Exception("field template shape changed");
    byte[] bgmArgs=BitConverter.GetBytes(x.newId).Concat(BitConverter.GetBytes(i==points[0]||i==points[2]?0:-2)).ToArray();
    clone.Instructions.Add(new EMEVD.Instruction(2010,10,bgmArgs));
   }
  }
  foreach(var prm in fieldTemplate.Parameters)clone.Parameters.Add(new EMEVD.Parameter(mapIndex[(int)prm.InstructionIndex],prm.TargetStartByte,prm.SourceStartByte,prm.ByteCount){UnkID=prm.UnkID});
  FixFieldFeedback(clone);
  FixFieldReset(clone,x.newId,false);
  // Existing skip instructions never jump across an insertion except to the display instruction itself. Verify all actual skip distances remain equivalent.
  foreach(int i in (templateId==90005871?new[]{13,25,27,28,31,42,54,56,57,60}:new[]{13,23,25,26,29,38,48,50,51,54})){
   var source=fieldTemplate.Instructions[i];int target=i+1+source.ArgData[0];if(target>=fieldTemplate.Instructions.Count||mapIndex[target]-mapIndex[i]!=target-i)throw new Exception("field skip distance changed "+i);
  }
  inst.ID=0;BitConverter.GetBytes((uint)local).CopyTo(inst.ArgData,4);doc.Events.Add(clone);
 }
 foreach(var x in aiAll.Where(x=>x.patch.GetProperty("map").GetString()==map)){
  var patch=x.patch;var init=doc.Events.Single(z=>z.ID==patch.GetProperty("event").GetInt64());var actors=patch.GetProperty("actors").EnumerateArray().Select(z=>z.GetUInt32()).ToArray();var radius=patch.GetProperty("radius").GetSingle();var thresholds=patch.GetProperty("thresholds").EnumerateArray().Select(z=>z.GetSingle()).ToArray();var local=patch.GetProperty("local_event").GetInt64();
  if(doc.Events.Any(z=>z.ID==local)||actors.Length is <1 or >4||thresholds.Length>2||(thresholds.Length>0&&actors.Length!=1)||radius<=0)throw new InvalidDataException("invalid AI encounter "+map);
  // Music-only event: exact enemy in combat and close to the living local player. Never changes flags, AI, HP, or gameplay.
  var ev=new EMEVD.Event(local,EMEVD.Event.RestBehaviorType.Restart);
  EMEVD.Instruction Ins(int bank,int id,params uint[] words)=>new EMEVD.Instruction(bank,id,words.SelectMany(BitConverter.GetBytes).ToArray());
  uint B(int i)=>(byte)i; uint F(float v)=>BitConverter.SingleToUInt32Bits(v);
  void Add(int bank,int id,params uint[] words)=>ev.Instructions.Add(Ins(bank,id,words));
  void Cond(int output,bool desired,int group)=>Add(0,0,B(output)|(desired?0x100u:0u)|(B(group)<<16));
  void Ai(int group,uint actor)=>Add(4,9,B(group),actor,3,F(1));
  void Backread(int group,uint actor)=>Add(4,7,B(group),actor,1,F(1));
  void Life(int group,uint actor,bool dead)=>Add(4,0,B(group),actor,dead?1u:0u,F(1));
  void Near(int group,uint actor)=>Add(3,3,B(group)|0x100u,10000,actor,F(radius),1);
  void Engage(int start,int orGroup){for(int j=0;j<actors.Length;j++){int g=start+j;Ai(g,actors[j]);Backread(g,actors[j]);Life(g,actors[j],false);Life(g,10000,false);Near(g,actors[j]);Cond(orGroup,true,g);}}
  void Sound(int state)=>Add(2010,10,(uint)x.newId,unchecked((uint)state));
  void Wait(float secs)=>Add(1001,0,F(secs));
  Add(2000,2,0);Engage(1,-1);Cond(0,true,-1);Sound(0);Wait(.3f);
  // Each stage gets independent condition groups. Stop on death, distance, unload or leaving combat; HP thresholds only where no game-native phase event exists.
  for(int stage=0;stage<=thresholds.Length;stage++){
   int baseGroup=5+stage*(actors.Length+1),combatOr=-2-stage*3,stopOr=combatOr-1,waitOr=combatOr-2;
   Engage(baseGroup,combatOr);Cond(stopOr,false,combatOr);Life(stopOr,10000,true);
   if(stage<thresholds.Length){int hp=baseGroup+actors.Length;Add(4,2,B(hp),actors[0],5,F(thresholds[stage]),0,F(1));Cond(waitOr,true,stopOr);Cond(waitOr,true,hp);Cond(0,true,waitOr);Add(1000,107,0x100u|(B(stopOr)<<16));Sound(stage+1);Wait(.3f);}
   else Cond(0,true,stopOr);
  }
  // Label 0 is an ordinary EMEVD jump target; both phase-abort and normal stop use it.
  Add(1014,0);Sound(-1);Wait(.3f);Sound(-2);Wait(.5f);Add(1000,4,1);
  FixFieldReset(ev,x.newId,true);
  var initInst=Ins(2000,0,0,(uint)local,0);init.Instructions.Insert(0,initInst);foreach(var prm in init.Parameters)prm.InstructionIndex++;
  doc.Events.Add(ev);
 }
 var expected=EventFingerprint(doc);
 var op=Path.Combine(output,"event",map);doc.Write(op);
 if(EventFingerprint(EMEVD.Read(op))!=expected)throw new Exception("event readback mismatch "+map);
}
Console.WriteLine($"rows {plan.Length}; non-BGM binder files unchanged {otherFiles.Count}; event maps {patchedMaps.Count()}; exact callsites {all.Length}; field callsites {fieldAll.Length}; AI encounter events {aiAll.Length}");
