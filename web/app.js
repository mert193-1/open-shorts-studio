"use strict";
const $=id=>document.getElementById(id);
const state={theme:"slate",source:null,subtitle:null,analysis:null,selected:null,scenes:[],renderId:null,assets:[],voiceover:null,music:null,voices:[],pendingAssets:0,busy:false,uploading:false,queue:[],batchId:null,publishId:null,project:null,tab:"create",lastEditor:"create",jobsActive:0,voiceAudition:null,captionDuration:0,captionRows:[],captionPage:0,neuralModels:[],clipDrafts:[]};
const els=(s)=>[...document.querySelectorAll(s)];
function show(el,yes=true){el.classList.toggle("hidden",!yes)}
function notify(id,msg,type="",progress=null){const box=$(id);box.className="notice "+type;box.textContent=tr(msg);if(progress!==null){const p=document.createElement("progress");p.max=100;p.value=progress;box.append(p)}}
function clear(id){show($(id),false)}
function switchTab(tab){state.tab=tab;if(tab!=="library")state.lastEditor=tab;els(".page").forEach(p=>p.classList.toggle("active",p.id===tab));els(".nav").forEach(n=>n.classList.toggle("active",n.dataset.tab===tab));$("crumb").textContent=tr({create:"Create Short",finder:"Clip Finder",library:"My Library"}[tab]);if(tab==="library"){history();loadProjects()}else scheduleSave();window.scrollTo({top:0,behavior:"instant"})}
els(".nav").forEach(n=>n.addEventListener("click",()=>switchTab(n.dataset.tab)));
async function api(path,data){const res=await fetch(path,data===undefined?{}:{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(data)});const payload=await res.json();if(!res.ok)throw Error(payload.error||"Request failed");return payload}
async function upload(file,kind){const res=await fetch("/api/upload?kind="+kind+"&name="+encodeURIComponent(file.name),{method:"POST",body:file});const result=await res.json();if(!res.ok)throw Error(result.error);return result}
const wait=ms=>new Promise(r=>setTimeout(r,ms));
async function job(path,data,status){
 state.jobsActive++;
 try{
 const {id}=await api(path,data);let cancelRequested=false;
 while(true){
   const j=await api("/api/jobs/"+id);const active=["running","queued","cancelling"].includes(j.status);
   notify(status,j.message,j.status==="error"?"error":j.status==="done"?"success":"",active?j.progress:null);
   if(active){const button=make("button","secondary cancel-job",j.status==="cancelling"||cancelRequested?"Cancelling…":"Cancel job");button.disabled=cancelRequested||j.status==="cancelling";button.addEventListener("click",async()=>{cancelRequested=true;button.disabled=true;button.textContent=tr("Cancelling…");try{await api("/api/jobs/"+id+"/cancel",{})}catch(e){cancelRequested=false;button.disabled=false;button.textContent=tr("Retry cancel")}});$(status).append(button)}
   if(j.status==="done")return j;
   if(j.status==="error"||j.status==="cancelled")throw Error(j.message);
   await wait(800)
 }
 }finally{state.jobsActive--;scheduleSave()}
}

function words(){return $("script").value.trim().split(/\s+/).filter(Boolean).length}
function splitScenes(script){
 const parts=script.split(/\n+|(?<=[.!?])\s+/).map(x=>x.trim()).filter(Boolean),groups=[];
 for(const p of parts){const prev=groups.at(-1);if(prev&&prev.split(/\s+/).length<9&&(prev+" "+p).split(/\s+/).length<32)groups[groups.length-1]+=" "+p;else groups.push(p)}
 while(groups.length>10){const last=groups.pop();groups[groups.length-1]+=" "+last}return groups
}
function syncScenes(){
 const previous=[...state.scenes],old=[...previous],next=splitScenes($("script").value);state.scenes=next.map((text,i)=>{
   const pos=old.findIndex(r=>r.text===text);const remembered=pos>=0?old.splice(pos,1)[0]:null;
   return remembered||(previous.length===next.length&&previous[i]?{...previous[i],text}:{text,asset:state.assets.length?i%state.assets.length:null,seconds:0,offset:0,fit:"crop"});
 });
}
function sceneSeconds(scene){
 const size=scene.text.split(/\s+/).filter(Boolean).length;
 if($("voice").value==="silent"&&!state.voiceover)return scene.seconds||Math.max(2,Number($("duration").value)*size/Math.max(1,words()));
 if(state.voiceover)return state.voiceover.info.duration*size/Math.max(1,words());
 return Math.max(2,size/(2.4*Number($("voice-rate").value)));
}
function option(value,text){const o=make("option","",text);o.value=value;return o}
function renderScenePlan(){
 const root=$("scene-plan"),track=$("scene-track"),scenes=state.scenes;root.replaceChildren();track.replaceChildren();$("scene-count").textContent=scenes.length+tr(" scenes");
 if(!scenes.length){root.append(make("p","small muted",tr("Write a script to plan the sequence.")));return}
 let total=scenes.reduce((a,b)=>a+sceneSeconds(b),0);
 scenes.forEach((scene,i)=>{
   const row=make("div","scene-row");row.id="scene-row-"+i;
   const trackBtn=make("button","",String(i+1)+" · "+sceneSeconds(scene).toFixed(1)+"s");trackBtn.style.flexGrow=String(Math.max(.1,sceneSeconds(scene)/total));trackBtn.addEventListener("click",()=>{row.scrollIntoView({behavior:"smooth",block:"center"});row.querySelector("select").focus({preventScroll:true})});track.append(trackBtn);
   const head=make("div","scene-head"), actions=make("div","scene-actions");
   head.append(make("strong","","Scene "+(i+1)+" · "+sceneSeconds(scene).toFixed(1)+"s"));
   for(const d of [-1,1]){
      const button=make("button","secondary",d<0?"↑":"↓");button.type="button";button.setAttribute("aria-label",tr(d<0?"Move scene up":"Move scene down"));button.disabled=i+d<0||i+d>=scenes.length;
      button.addEventListener("click",()=>{[scenes[i],scenes[i+d]]=[scenes[i+d],scenes[i]];$("script").value=scenes.map(r=>r.text).join("\n");updatePreview()});actions.append(button)
   }
   head.append(actions);row.append(head,make("p","",scene.text));
   const controls=make("div","scene-controls");
   function field(label,el){const box=make("div"),lab=make("label","",label);lab.htmlFor=el.id;box.append(lab,el);controls.append(box)}
   const select=make("select");select.id="asset-"+i;select.append(option("",tr("Plain canvas")));state.assets.forEach((a,n)=>select.append(option(String(n),a.name)));select.value=scene.asset===null?"":String(scene.asset);
   select.addEventListener("change",()=>{scene.asset=select.value===""?null:Number(select.value);scene.offset=0;updatePreview()});field("Scene media",select);
   const framing=make("select");framing.id="fit-"+i;framing.append(option("crop",tr("Fill")),option("fit",tr("Fit")));framing.value=scene.fit;framing.addEventListener("change",()=>{scene.fit=framing.value;scheduleSave()});field("Framing",framing);
   const offset=make("input");offset.id="offset-"+i;offset.type="number";offset.min="0";offset.step=".1";offset.value=String(scene.offset);offset.disabled=!(scene.asset!==null&&state.assets[scene.asset]?.info?.duration);if(!offset.disabled)offset.max=String(Math.max(0,state.assets[scene.asset].info.duration-.1));offset.addEventListener("change",()=>{scene.offset=Math.min(Number(offset.max)||7200,Math.max(0,Number(offset.value)||0));scheduleSave()});field("Video in-point (s)",offset);
   const duration=make("input");duration.id="seconds-"+i;duration.type="number";duration.min="0";duration.max="90";duration.step=".1";duration.placeholder=tr("Auto");duration.value=scene.seconds||"";duration.disabled=$("voice").value!=="silent"||!!state.voiceover;duration.addEventListener("change",()=>{scene.seconds=Math.min(90,Math.max(0,Number(duration.value)||0));updatePreview()});field("Silent duration (s)",duration);
   row.append(controls);root.append(row)
 })
}
function updatePreview(){scheduleSave();
 const count=words();$("wordcount").textContent=count+tr(" words");$("estimate").textContent="~"+state.scenes.reduce((t,s)=>t+sceneSeconds(s),0).toFixed(1)+" sec";$("poster-title").textContent=$("opening").checked?$("topic").value.trim():"";$("poster-brand").textContent=$("brand").value.trim();show($("poster-copy"),!!($("poster-title").textContent||$("poster-brand").textContent));
 const asset=state.assets[state.scenes[0]?.asset];if(asset?.preview){$("poster-media").src=asset.preview;show($("poster-media"))}else show($("poster-media"),false);
 show($("created-video"),false);$("preview-caption").textContent=tr("Canvas preview · not a rendered video");renderScenePlan()
}
$("script").addEventListener("input",()=>{syncScenes();updatePreview()});$("topic").addEventListener("input",updatePreview);$("brand").addEventListener("input",updatePreview);$("opening").addEventListener("change",updatePreview);$("duration").addEventListener("change",updatePreview);$("voice").addEventListener("change",updatePreview);
function setTheme(theme){state.theme=theme;els(".theme").forEach(t=>{const yes=t.dataset.theme===theme;t.classList.toggle("selected",yes);t.setAttribute("aria-pressed",String(yes))});$("poster").className=theme+" canvas";updatePreview()}
els(".theme").forEach(b=>b.addEventListener("click",()=>setTheme(b.dataset.theme)));
function voiceDescription(){const v=state.voices.find(v=>v.id===$("voice").value);$("voice-description").textContent=v?(v.description+" · "+v.engine+(v.available?"":" · Not installed")):"Select a voice";$("audition").disabled=!v?.available||v.id==="silent";show($("voice-preview"),false)}
function populateVoices(list){
 const before=$("voice").value;state.voices=list;const q=$("voice-search").value.trim().toLocaleLowerCase();const filtered=list.filter(v=>v.id==="silent"||!q||[v.name,v.description,v.language,v.engine].join(" ").toLocaleLowerCase().includes(q));$("voice").replaceChildren();
 for(const engine of ["Piper","Flite","eSpeak","System.Speech","None"]){const entries=filtered.filter(x=>x.engine===engine);if(!entries.length)continue;const group=document.createElement("optgroup");group.label=tr(engine==="Flite"?"Classic synthetic voices":engine==="Piper"?"Installed neural voices":engine);
 for(const v of entries){const o=make("option","",tr(v.name)+(v.available?"":tr(" (not installed)")));o.value=v.id;o.disabled=!v.available;group.append(o)}$("voice").append(group)}
 const selected=filtered.find(v=>v.id===before&&v.available)||filtered.find(v=>v.available&&v.id!=="silent")||filtered.find(v=>v.id==="silent"); if(selected)$("voice").value=selected.id;voiceDescription()
}
$("voice").addEventListener("change",voiceDescription);$("voice-search").addEventListener("input",()=>{populateVoices(state.voices);updatePreview()});
$("reload-voices").addEventListener("click",async()=>{try{populateVoices(await api("/api/voices"));notify("voice-status","Voice library refreshed.","success")}catch(e){notify("voice-status",e.message,"error")}});
$("voice-rate").addEventListener("input",()=>{$("voice-rate-value").textContent=Number($("voice-rate").value).toFixed(2)+"×";updatePreview()});
$("music-volume").addEventListener("input",()=>{$("music-volume-value").textContent=$("music-volume").value+"%"});
$("audition").addEventListener("click",async()=>{$("audition").disabled=true;show($("voice-preview"),false);notify("voice-status","Preparing actual voice sample…");try{const text=$("voice-sample").value.trim()||splitScenes($("script").value)[0]?.slice(0,220)||"";const j=await job("/api/voice-preview",{voice:$("voice").value,rate:Number($("voice-rate").value),text},"voice-status");$("voice-preview").src=j.result.url;state.voiceAudition=j.result;show($("voice-compare"));show($("voice-preview"));$("voice-preview").play().catch(()=>{});notify("voice-status",j.result.voice+" · "+j.result.engine+" · "+j.result.duration.toFixed(1)+"s","success")}catch(e){notify("voice-status",e.message,"error")}finally{$("audition").disabled=$("voice").value==="silent"}});
$("draft").addEventListener("click",async()=>{if(!$("topic").value.trim()||!$("ollama-model").value.trim()){notify("draft-status","Enter a title and an installed model name.","error");return}const previous=$("script").value;if(previous&&!window.confirm(tr("Replace the current script with an AI-generated draft?")))return;$("draft").disabled=true;notify("draft-status","Drafting locally…");try{const j=await job("/api/draft",{topic:$("topic").value,model:$("ollama-model").value.trim(),duration:Number($("duration").value),language:$("draft-language").value,instructions:$("draft-instructions").value},"draft-status");$("script").value=j.result.script;syncScenes();updatePreview();notify("draft-status","Draft ready. Verify accuracy and edit before rendering.","success")}catch(e){notify("draft-status",e.message,"error")}finally{$("draft").disabled=false}});
function mediaOutput(prefix,result){const video=$(prefix==="create"?"created-video":"clip-video");video.src=result.url;show(video);video.load();$(prefix+"-mp4").href=result.url+"?download=1";$(prefix+"-srt").href=result.srt+"?download=1";show($(prefix+"-downloads"));$(prefix+"-review").dataset.job=(result.url.match(/\/media\/jobs\/([a-f0-9]{32})\/short\.mp4$/)||[])[1]||""}
$("scene-assets").addEventListener("change",async e=>{const files=[...e.target.files].slice(0,10);if(!files.length)return;state.pendingAssets++;$("render").disabled=true;$("asset-status").textContent=tr("Importing scene media…");try{const incoming=[];for(const f of files){const a=await upload(f,"asset");incoming.push(withPreview(a))}state.assets=incoming;state.scenes.forEach((r,i)=>{r.asset=state.assets.length?i%state.assets.length:null;r.offset=0});$("asset-status").textContent=state.assets.length+" assets ready · "+state.assets.map(a=>a.name).join(", ");updatePreview()}catch(err){$("asset-status").textContent="Import failed; previous media kept. "+err.message}finally{state.pendingAssets--;if(!state.pendingAssets&&!state.busy)$("render").disabled=false;scheduleSave()}});
function withPreview(a){return {...a,preview:/\.(jpg|jpeg|png|webp)$/i.test(a.name)?"/media/uploads/"+a.id:null}}
async function importAudio(file,key,status){
 if(!file||state.jobsActive)return;
 state.pendingAssets++;$("render").disabled=true;
 $(status).textContent=tr("Importing audio…");
 try{state[key]=await upload(file,"audio");$(status).textContent=state[key].name+" · "+clock(state[key].info.duration);updatePreview()}
 catch(e){$(status).textContent="Import failed; previous track kept. "+e.message}
 finally{state.pendingAssets--;if(!state.pendingAssets&&!state.busy)$("render").disabled=false;scheduleSave()}
}
$("voiceover").addEventListener("change",e=>importAudio(e.target.files[0],"voiceover","voiceover-status"));
$("music").addEventListener("change",e=>importAudio(e.target.files[0],"music","music-status"));
$("clear-assets").addEventListener("click",()=>{if(state.pendingAssets||state.jobsActive)return;state.assets=[];state.scenes.forEach(s=>{s.asset=null;s.offset=0});$("scene-assets").value="";$("asset-status").textContent=tr("No media. A plain canvas will be used.");updatePreview()});
for(const key of ["voiceover","music"]){$("clear-"+key).addEventListener("click",()=>{if(state.pendingAssets||state.jobsActive)return;state[key]=null;$(key).value="";$(key+"-status").textContent=tr("No custom track selected.");updatePreview()})}
$("render").addEventListener("click",async()=>{if(state.jobsActive)return;if(!$("topic").value.trim()||!$("script").value.trim()){notify("create-status","Enter a title and script.","error");return}state.busy=true;$("render").disabled=true;notify("create-status","Starting render…","",0);try{const j=await job("/api/create",{title:$("topic").value,script:$("script").value,theme:state.theme,timeline:state.scenes.map(r=>({...r})),motion:$("motion").value,transition:$("transition").value,scene_pause:Number($("scene-pause").value),caption_position:$("caption-position").value,caption_size:$("caption-size").value,timing_model:$("timing-model").value.trim(),language:$("timing-language").value,assets:state.assets.map(a=>a.id),voiceover:state.voiceover?.id,voice:$("voice").value,voice_rate:Number($("voice-rate").value),brand:$("brand").value,opening:$("opening").checked,caption_style:document.querySelector('input[name="caption-style"]:checked').value,mastering:$("mastering").checked,music:state.music?.id,music_volume:Number($("music-volume").value)/100,quality:$("quality").value,duration:Number($("duration").value),captions:$("captions").checked},"create-status");state.renderId=j.id;await loadCaptionEditor(j.result,true);scheduleSave();mediaOutput("create",j.result);$("preview-caption").textContent="Rendered video · "+j.result.scenes+tr(" scenes · ")+j.result.subtitle;$("estimate").textContent=j.result.duration.toFixed(1)+" sec";notify("create-status","Your video is ready. Review it before posting.","success")}catch(e){notify("create-status",e.message,"error")}finally{state.busy=false;$("render").disabled=state.pendingAssets>0}});
const drop=$("drop");
function resetAnalysis(){state.analysis=null;state.selected=null;state.queue=[];state.clipDrafts=[];state.batchId=null;show($("signal-review"),false);renderQueue();$("results").replaceChildren();const empty=document.createElement("div");empty.className="empty";empty.textContent=tr("Run analysis to discover suggested clips.");$("results").append(empty);$("result-count").textContent=tr("0 clips");$("analysis-mode").textContent=tr("Analyze a video to see ranked candidates.");show($("export-panel"),false);show($("clip-video"),false);show($("clip-downloads"),false);clear("analyze-status");show($("highlight-guidance"),false)}
async function loadVideo(file){if(!file||state.uploading||state.jobsActive)return;state.uploading=true;state.source=null;resetAnalysis();$("analyze").disabled=true;notify("upload-status","Importing "+file.name+"…");try{const result=await upload(file,"video");state.source=result;state.subtitle=null;$("srt-file").value="";$("srt-status").textContent=tr("Provide subtitles to improve ranking.");scheduleSave();$("source-video").src="/media/uploads/"+result.id;$("source-info").textContent=result.name+" · "+clock(result.info.duration)+" · "+result.info.width+"×"+result.info.height;show(drop,false);show($("source-preview"));notify("upload-status","Video imported successfully.","success")}catch(e){show(drop);show($("source-preview"),false);notify("upload-status",e.message,"error")}finally{state.uploading=false;$("analyze").disabled=!state.source;scheduleSave()}}
$("source-file").addEventListener("change",e=>loadVideo(e.target.files[0]));
["dragenter","dragover"].forEach(name=>drop.addEventListener(name,e=>{e.preventDefault();drop.classList.add("drag")}));["dragleave","drop"].forEach(name=>drop.addEventListener(name,e=>{e.preventDefault();drop.classList.remove("drag")}));drop.addEventListener("drop",e=>loadVideo(e.dataTransfer.files[0]));
$("replace-source").addEventListener("click",()=>{$("source-file").value="";$("source-file").click()});
$("srt-file").addEventListener("change",async e=>{const f=e.target.files[0];if(!f||state.jobsActive)return;state.pendingAssets++;$("analyze").disabled=true;$("srt-status").textContent=tr("Importing subtitles…");try{state.subtitle=await upload(f,"subtitle");resetAnalysis();$("srt-status").textContent="Ready: "+state.subtitle.name+" · run analysis again."}catch(e){$("srt-status").textContent="Import failed; previous subtitles kept. "+e.message}finally{state.pendingAssets--;$("analyze").disabled=!state.source;scheduleSave()}});
$("clear-subtitle").addEventListener("click",()=>{if(state.pendingAssets||state.jobsActive)return;state.subtitle=null;$("srt-file").value="";$("srt-status").textContent=tr("No subtitles selected. Run analysis again.");resetAnalysis();scheduleSave()});
function clock(n){n=Math.floor(n);return (Math.floor(n/60)).toString().padStart(2,"0")+":"+(n%60).toString().padStart(2,"0")}
function make(tag,cls,text){const el=document.createElement(tag);if(cls)el.className=cls;if(text!==undefined)el.textContent=text;return el}
function selectClip(i){
 if(!state.analysis||!state.analysis.result.cuts[i])return;
 const original=state.analysis.result.cuts[i],saved=state.queue.find(c=>c.index===i),a=saved||original;
 state.selected=i;els(".clip-item").forEach((b,index)=>b.classList.toggle("active",index===i));els("#signal-ranges button").forEach((b,index)=>b.classList.toggle("active",index===i));
 $("start-time").value=a.start;$("end-time").value=a.end;$("start-time").max=state.analysis.result.info.duration;$("end-time").max=state.analysis.result.info.duration;
 if(saved){$("layout").value=saved.layout;$("clip-style").value=saved.caption_style;$("clip-captions").checked=saved.captions;}
 $("source-video").pause();try{$("source-video").currentTime=a.start}catch{}
 show($("export-panel"));refreshClipDraft();show($("clip-video"),false);show($("clip-downloads"),false);clear("export-status");updateRange();scheduleSave()
}
function showAnalysis(j){
 state.analysis=j;const {cuts,info,mode,overview}=j.result;$("result-count").textContent=cuts.length+tr(" clips");$("analysis-mode").textContent=mode+" · signals, not virality predictions";$("results").replaceChildren();
 const promising=cuts.filter(c=>(c.evidence||((c.score>=50)?"promising":"review"))==="promising").length;
 notify("highlight-guidance",promising?tr("Promising signal matches: ")+promising+tr(". Review each clip for context and quality."):tr("No strong signal matches. The ranges below are manual review candidates, not recommendations."),promising?"success":"");
 cuts.forEach((c,i)=>{
   const b=make("button","clip-item");const main=make("div","clip-card-main"),copy=make("div","clip-card-copy");
   if(c.thumbnail){const img=make("img");img.alt="Source frame";img.src=c.thumbnail;img.loading="lazy";main.append(img)}
   const top=make("div","clip-top");top.append(make("strong","",clock(c.start)+" – "+clock(c.end)),make("span","score",c.score+"/100"));copy.append(top);const evidence=c.evidence||(c.score>=50?"promising":c.score>0?"review":"manual");copy.append(make("span","candidate-state "+evidence,tr(evidence==="promising"?"Promising signal":evidence==="review"?"Review candidate":"Manual range")));
   const signals=make("div","clip-signal-grid");for(const [key,label] of [["audio","Audio"],["visual","Visual"],["transcript","Speech"],["completeness","Boundaries"],["relevance","Topic"],["standalone","Context"],["flow","Pacing"]])if(c.signals?.[key]!=null)signals.append(make("span","",tr(label)+" "+c.signals[key]+"%"));
   copy.append(signals);main.append(copy);b.append(main,make("p","",c.reasons.map(tr).join(" · ")));if(c.text)b.append(make("small","",c.text.slice(0,160)+(c.text.length>160?"…":"")));b.addEventListener("click",()=>selectClip(i));$("results").append(b)
 });
 const chart=$("signal-chart"),ranges=$("signal-ranges");chart.replaceChildren();ranges.replaceChildren();show($("signal-review"),!!overview?.length);$("signal-end").textContent=clock(info.duration);
 for(const [i,s] of (overview||[]).entries()){const btn=make("button");btn.type="button";btn.title=clock(s.at)+" · audio "+s.audio+"% · visual "+s.visual+"%";btn.setAttribute("aria-label",btn.title);const bar=make("i"),vis=make("em");bar.style.height=(s.audio/2)+"%";vis.style.height=(s.visual/2)+"%";btn.append(bar,vis);btn.addEventListener("click",()=>{try{$("source-video").currentTime=s.at;$("source-video").pause()}catch{}});chart.append(btn)}
 cuts.forEach((c,i)=>{const btn=make("button","",String(i+1));btn.type="button";btn.title="Select clip "+(i+1);btn.style.left=(100*c.start/info.duration)+"%";btn.style.width=(100*(c.end-c.start)/info.duration)+"%";btn.addEventListener("click",()=>selectClip(i));ranges.append(btn)});
 if(cuts.length)selectClip(0);else show($("export-panel"),false);renderQueue();scheduleSave()
}
function currentCut(){
 if(!state.analysis||state.selected===null)throw Error("Select a clip first.");
 const start=Number($("start-time").value),end=Number($("end-time").value);
 if(!(start>=0&&end>start&&end<=state.analysis.result.info.duration+.05&&end-start<=180))throw Error("Choose a valid range (maximum 180 seconds).");
 const draft=state.clipDrafts.find(d=>d.index===state.selected&&Math.abs(d.start-start)<.001&&Math.abs(d.end-end)<.001);
 return {index:state.selected,start,end,layout:$("layout").value,caption_style:$("clip-style").value,captions:$("clip-captions").checked,...(draft?{caption_override:draft.text}:{})};
}
function updateRange(){
 const duration=Number($("end-time").value)-Number($("start-time").value);$("range-duration").textContent=Number.isFinite(duration)&&duration>0?duration.toFixed(1)+" seconds":"Invalid range";
 $("queue-clip").textContent=tr(state.queue.some(c=>c.index===state.selected)?"Update queued clip":"Add to clip queue");refreshClipDraft()
}
let stopAt=null;
$("source-video").addEventListener("timeupdate",()=>{if(stopAt!==null&&$("source-video").currentTime>=stopAt){$("source-video").pause();stopAt=null}});
$("source-video").addEventListener("seeking",()=>{if(stopAt!==null&&$("source-video").currentTime>stopAt){stopAt=null}});
$("play-selection").addEventListener("click",async()=>{try{const c=currentCut();stopAt=c.end;const v=$("source-video");v.currentTime=c.start;await v.play()}catch(e){stopAt=null;notify("export-status",e.message,"error")}});
for(const id of ["start-time","end-time"])$(id).addEventListener("input",()=>{updateRange();scheduleSave()});
$("clip-preview-btn").addEventListener("click",async()=>{if(state.jobsActive)return;try{$("clip-preview-btn").disabled=true;$("export").disabled=true;const c=currentCut();const j=await job("/api/clip-preview",{analysis:state.analysis.id,...c},"export-status");$("clip-video").src=j.result.url;show($("clip-video"));show($("clip-downloads"),false);$("clip-video").load();notify("export-status","540 × 960 review preview · "+clock(c.start)+" – "+clock(c.end)+" · export at full resolution when ready.","success")}catch(e){notify("export-status",e.message,"error")}finally{$("clip-preview-btn").disabled=false;$("export").disabled=false}});
$("queue-clip").addEventListener("click",()=>{if(state.jobsActive)return;try{const c=currentCut(),i=state.queue.findIndex(q=>q.index===c.index);if(i>=0)state.queue[i]=c;else state.queue.push(c);state.batchId=null;show($("batch-result"),false);renderQueue();updateRange();scheduleSave()}catch(e){notify("export-status",e.message,"error")}});
function renderQueue(){
 const root=$("queue-list");root.replaceChildren();show($("queue-panel"),state.queue.length>0);const duration=state.queue.reduce((n,c)=>n+c.end-c.start,0);$("queue-count").textContent=state.queue.length+" clips · "+duration.toFixed(1)+" seconds";
 for(const c of state.queue){const row=make("div","queue-item"),info=make("div");info.append(make("strong","","Clip "+(c.index+1)+" · "+clock(c.start)+" – "+clock(c.end)),make("small","",c.layout+" · "+c.caption_style+(c.caption_override!=null?" · revised SRT":"")));const edit=make("button","secondary",tr("Edit")),remove=make("button","secondary",tr("Remove"));edit.addEventListener("click",()=>{selectClip(c.index);$("export-panel").scrollIntoView({behavior:"smooth"})});remove.addEventListener("click",()=>{if(state.jobsActive)return;state.queue=state.queue.filter(q=>q!==c);state.batchId=null;show($("batch-result"),false);renderQueue();updateRange();scheduleSave()});row.append(info,edit,remove);root.append(row)}
 $("batch-export").disabled=!state.queue.length||duration>600;
 if(duration>600)notify("batch-status","Batch duration limit is 10 minutes.","error");else clear("batch-status")
}
function displayBatch(j){
 const root=$("batch-files");root.replaceChildren();$("batch-download").href=j.result.zip+"?download=1";for(const c of j.result.clips){const row=make("div","history-row"),info=make("strong","","Clip "+c.index),a=make("a","secondary","MP4");a.href=c.url+"?download=1";const b=make("a","secondary","SRT");b.href=c.subtitle+"?download=1";const review=make("button","secondary",tr("Review"));review.addEventListener("click",()=>reviewOutput(j.id,c.index));row.append(info,a,b,review);root.append(row)}show($("batch-result"));state.batchId=j.id;scheduleSave()
}
$("batch-export").addEventListener("click",async()=>{if(!state.queue.length||state.jobsActive)return;$("batch-export").disabled=true;try{const j=await job("/api/batch-export",{analysis:state.analysis.id,clips:state.queue.map(c=>({...c}))},"batch-status");displayBatch(j);notify("batch-status",j.result.clips.length+" full-resolution clips ready.","success")}catch(e){notify("batch-status",e.message,"error")}finally{$("batch-export").disabled=false}});
$("analyze").addEventListener("click",async()=>{if(!state.source||state.jobsActive)return;$("analyze").disabled=true;$("replace-source").disabled=true;resetAnalysis();notify("analyze-status","Starting analysis…","",0);try{const j=await job("/api/analyze",{source:state.source.id,subtitle:state.subtitle?.id,model:$("model-path").value.trim(),language:$("language").value,length:Number($("clip-length").value),focus:$("focus").value,strategy:$("rank-mode").value,limit:Number($("clip-count").value)},"analyze-status");showAnalysis(j);notify("analyze-status",j.result.cuts.length+tr(" candidate ranges ready for review."),"success")}catch(e){notify("analyze-status",e.message,"error")}finally{$("analyze").disabled=false;$("replace-source").disabled=false}});
$("export").addEventListener("click",async()=>{if(!state.analysis||state.jobsActive)return;let start=Number($("start-time").value),end=Number($("end-time").value);if(!(start>=0&&end>start&&end<=state.analysis.result.info.duration+.05&&end-start<=180)){notify("export-status","Choose a valid range (maximum 180 seconds).","error");return}$("export").disabled=true;notify("export-status","Starting export…","",0);try{const j=await job("/api/export",{analysis:state.analysis.id,...currentCut()},"export-status");mediaOutput("clip",j.result);notify("export-status",["face","speaker"].includes(j.result.layout)?"Vertical MP4 exported · "+(j.result.face_detections?j.result.face_detections+" face detections":"No face detected; centre fallback"):"Vertical MP4 exported.","success")}catch(e){notify("export-status",e.message,"error")}finally{$("export").disabled=false}});
async function history(){try{const jobs=(await api("/api/jobs")).filter(j=>!["voice-preview","clip-preview","voice-download","speech-download"].includes(j.kind));const root=$("history");root.replaceChildren();if(!jobs.length){root.className="empty";root.textContent=tr("No jobs yet. Create a Short or analyze a video to begin.");return}root.className="";for(const j of jobs){const row=make("div","history-row"),info=make("div");info.append(make("strong","",j.result?.title||j.result?.name||({analyze:"Video analysis",create:"Short render","caption-revise":"Caption revision",export:"Clip export",draft:"AI script draft","publish-kit":"Publishing kit","batch-export":"Batch clip export"}[j.kind])),make("small","",j.status+" · "+new Date(j.created*1000).toLocaleString()+" · "+j.message));row.append(info);if(j.result?.zip){const a=make("a","secondary",tr("Download ZIP"));a.href=j.result.zip+"?download=1";row.append(a)}else if(j.result?.url){const a=make("a","secondary",tr("Download MP4"));a.href=j.result.url+"?download=1";row.append(a)}else if(j.kind==="analyze"&&j.status==="done"){const b=make("button","secondary",tr("Open analysis"));b.addEventListener("click",()=>{resetAnalysis();state.source={id:j.result.source,name:j.result.name,info:j.result.info};$("source-video").src="/media/uploads/"+state.source.id;$("source-info").textContent=j.result.name+" · "+clock(j.result.info.duration);show(drop,false);show($("source-preview"));$("analyze").disabled=false;switchTab("finder");showAnalysis(j)});row.append(b)}if(j.status==="done"&&["create","caption-revise","export"].includes(j.kind)){const review=make("button","secondary",tr("Review"));review.addEventListener("click",()=>reviewOutput(j.id));row.append(review)}root.append(row)}}catch(e){$("history").textContent=e.message}}
$("refresh").addEventListener("click",history);
(async()=>{try{const r=await api("/api/status");populateVoices(r.voices||[]);const neural=state.voices.find(v=>v.engine==="Piper"&&v.available);if(neural){$("voice").value=neural.id;voiceDescription()}loadNeuralCatalog();loadSpeechCatalog();$("speaker-option").disabled=!r.capabilities?.face_tracking;$("face-option").disabled=!r.capabilities?.face_tracking;$("face-status").textContent=r.capabilities?.face_tracking?"Local detector available. Mouth-motion tracking is an estimate, not speaker identification. No faces: centre fallback.":"Install opencv-python-headless in the local environment, then restart Studio.";$("timing-status").textContent=r.capabilities?.word_timing?"Speech engine available. Manage installed speech models or enter a local directory.":"Install faster-whisper and an existing local model for word timing.";updatePreview();$("engine").replaceChildren(document.createElement("i"),document.createTextNode(tr(r.ffmpeg&&r.ffprobe?"Media engine ready":"Install FFmpeg + FFprobe")));$("engine").classList.toggle("err",!(r.ffmpeg&&r.ffprobe));if(!(r.ffmpeg&&r.ffprobe))notify("create-status","FFmpeg and FFprobe must be installed and on PATH.","error");const resume=sessionStorage.getItem("oss-resume-project");if(resume){sessionStorage.removeItem("oss-resume-project");await openProject(resume)}}catch(e){$("engine").textContent=tr("Engine unavailable");$("engine").classList.add("err")}})();

$("publish").addEventListener("click",async()=>{
 if(!$("topic").value.trim()||!$("script").value.trim()){notify("publish-status","Enter your title and script first.","error");return}
 const fromFrame=$("cover-source").value==="frame";
 if(fromFrame&&!state.renderId){notify("publish-status","Render your video before choosing a frame.","error");return}
 $("publish").disabled=true;notify("publish-status","Preparing publishing kit…");
 try{const j=await job("/api/publish-kit",{title:$("topic").value,script:$("script").value,language:$("publish-language").value,theme:state.theme,render:fromFrame?state.renderId:null,at:Number($("cover-time").value)||0},"publish-status");state.publishId=j.id;scheduleSave();$("publish-titles").value=j.result.titles.join("\n");$("publish-description").value=j.result.description;$("cover-preview").src=j.result.cover;$("cover-download").href=j.result.cover+"?download=1";show($("publish-result"));notify("publish-status","Edit the suggested text before publishing.","success")}catch(e){notify("publish-status",e.message,"error")}finally{$("publish").disabled=false}
});
function publishText(){return $("publish-titles").value+"\n\n"+$("publish-description").value}
$("copy-publish").addEventListener("click",async()=>{try{await navigator.clipboard.writeText(publishText());notify("publish-status","Copied publishing text.","success")}catch(e){notify("publish-status","Clipboard unavailable. Download the text instead.","error")}});
$("download-publish").addEventListener("click",()=>{const url=URL.createObjectURL(new Blob([publishText()],{type:"text/plain;charset=utf-8"}));const a=make("a");a.download="publishing.txt";a.href=url;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)});

/* Local project persistence; no browser-local storage or remote accounts. */
const projectFields=["topic","script","motion","transition","scene-pause","caption-position","caption-size","caption-draft","voice","voice-rate","voice-sample","quality","duration","captions","opening","brand","mastering","music-volume","timing-model","timing-language","ollama-model","draft-language","draft-instructions","publish-language","cover-source","cover-time","publish-titles","publish-description","clip-length","clip-count","rank-mode","focus","model-path","language","layout","clip-style","clip-captions","start-time","end-time"];
let restoring=false,dirty=false,savedSignature="",saveTimer=null,savePromise=null;
function snapshot(){
 const fields={};for(const id of projectFields){const el=$(id);fields[id]=el.type==="checkbox"?el.checked:el.value}
 return {fields,theme:state.theme,tab:state.lastEditor,caption_style:document.querySelector('input[name="caption-style"]:checked').value,scenes:state.scenes.map(r=>({...r})),assets:state.assets.map(a=>a.id),voiceover:state.voiceover?.id||null,music:state.music?.id||null,source:state.source?.id||null,subtitle:state.subtitle?.id||null,analysis:state.analysis?.id||null,render:state.renderId,publish:state.publishId,batch:state.batchId,queue:state.queue.map(c=>({...c})),clip_drafts:state.clipDrafts.map(c=>({...c})),selected:state.selected}
}
function meaningful(){return !!($("topic").value.trim()||$("script").value.trim()||state.assets.length||state.source||state.voiceover||state.music)}
function projectLabel(message){$("project-state").textContent=tr(message)}
function scheduleSave(){
 if(restoring)return;
 clearTimeout(saveTimer);
 const signature=JSON.stringify(snapshot());dirty=signature!==savedSignature;
 if(!state.project){projectLabel(meaningful()?"Unsaved project · save to keep":"Untitled project · not saved");return}
 if(!dirty){projectLabel(state.project.name+tr(" · saved"));return}
 projectLabel(state.project.name+" · unsaved changes");saveTimer=setTimeout(()=>{if(!state.pendingAssets&&!state.uploading&&!state.jobsActive)saveProject(false);else scheduleSave()},1000)
}
async function saveProject(manual=false){
 if(restoring)return false;
 if(state.pendingAssets||state.uploading||state.jobsActive){if(manual)projectLabel("Wait for current media operation before saving.");return false}
 if(savePromise){await savePromise;if(!manual)return true}
 if(!state.project&&!meaningful()){if(manual)projectLabel("Enter a title, script or import media first.");return false}
 const data=snapshot(),signature=JSON.stringify(data),current=state.project;
 if(!manual&&current&&signature===savedSignature){dirty=false;return true}
 let name=current?.name||$("topic").value.trim()||state.source?.name||"Untitled project";
 if(manual&&!current){const proposed=window.prompt(tr("Project name"),name.slice(0,120));if(proposed===null)return false;name=proposed.trim();if(!name){projectLabel("Project name is required.");return false}}
 $("save-project").disabled=true;projectLabel("Saving project…");
 savePromise=(async()=>{
  try{const result=await api("/api/projects/save",{id:current?.id||null,revision:current?.revision,name:name.slice(0,120),snapshot:data});state.project=result;savedSignature=signature;dirty=JSON.stringify(snapshot())!==savedSignature;projectLabel(result.name+tr(" · saved"));if(state.tab==="library")loadProjects();return true}
  catch(e){dirty=true;projectLabel("Save failed: "+e.message);return false}
  finally{$("save-project").disabled=false}
 })();
 const ok=await savePromise;savePromise=null;if(ok&&dirty)scheduleSave();return ok
}
async function mayLeaveProject(){
 if(state.jobsActive||state.pendingAssets||state.uploading){projectLabel("Wait for the active media operation.");return false}
 if(savePromise)await savePromise;
 if(state.project&&dirty){const ok=await saveProject(false);if(!ok)return window.confirm(tr("Project changes could not be saved. Leave this project anyway?"))}
 else if(!state.project&&meaningful()&&!window.confirm(tr("Leave this unsaved project? Save it first to keep your edits.")))return false;
 return true
}
$("save-project").addEventListener("click",()=>saveProject(true));
$("new-project").addEventListener("click",async()=>{if(await mayLeaveProject()){restoring=true;dirty=false;window.location.reload()}});
async function loadProjects(){
 const root=$("projects-list");
 try{const projects=await api("/api/projects");root.replaceChildren();root.className=projects.length?"":"empty";if(!projects.length){root.textContent=tr("No saved projects. Save your workspace to return to it later.");return}
  for(const p of projects){const row=make("div","history-row project-row"),info=make("div");info.append(make("strong","",p.name),make("small","","Updated "+new Date(p.updated*1000).toLocaleString()));const b=make("button","secondary",tr("Open project"));b.addEventListener("click",()=>openProject(p.id));const pack=make("button","secondary",tr("Export saved inputs"));pack.addEventListener("click",()=>packageProject(p.id));row.append(info,b,pack);root.append(row)}
 }catch(e){root.textContent=e.message}
}
$("refresh-projects").addEventListener("click",loadProjects);
async function openProject(id){
 if(!await mayLeaveProject())return;
 restoring=true;clearTimeout(saveTimer);projectLabel("Opening saved project…");
 try{
  const p=await api("/api/projects/"+id),s=p.snapshot;
  const uploadRef=id=>id?api("/api/uploads/"+id):Promise.resolve(null),jobRef=id=>id?api("/api/jobs/"+id):Promise.resolve(null);
  const [assets,voice,music,source,sub,analysis,render,publish,batch]=await Promise.all([Promise.all(s.assets.map(uploadRef)),uploadRef(s.voiceover),uploadRef(s.music),uploadRef(s.source),uploadRef(s.subtitle),jobRef(s.analysis),jobRef(s.render),jobRef(s.publish),jobRef(s.batch)]);
  state.project=p;state.assets=assets.map(withPreview);state.voiceover=voice;state.music=music;state.source=source;state.subtitle=sub;state.scenes=s.scenes.map(r=>({...r}));state.renderId=s.render;state.publishId=s.publish;
  state.queue=s.queue.map(c=>({...c}));state.clipDrafts=(s.clip_drafts||[]).map(c=>({...c}));state.batchId=s.batch;state.analysis=analysis;state.selected=null;
  for(const id of ["scene-assets","source-file","voiceover","music","srt-file"])$(id).value="";
  $("voice-search").value="";populateVoices(state.voices);
  for(const id of projectFields){const el=$(id),v=s.fields[id];if(v===undefined){if(["transition","scene-pause","caption-position","caption-size","caption-draft"].includes(id))el.value=el.tagName==="SELECT"?el.options[0].value:el.defaultValue;continue;}if(el.type==="checkbox")el.checked=v;else{
     if(id==="voice"&&!Array.from(el.options).some(o=>o.value===v)){const unavailable=option(v,v+" (not installed)");unavailable.disabled=true;el.append(unavailable)}
     el.value=v;
  }}
  const style=els('input[name="caption-style"]').find(e=>e.value===s.caption_style);if(style)style.checked=true;
  $("voice-rate-value").textContent=Number($("voice-rate").value).toFixed(2)+"×";$("music-volume-value").textContent=$("music-volume").value+"%";voiceDescription();
  $("asset-status").textContent=assets.length?assets.length+" assets ready · "+assets.map(a=>a.name).join(", "):"No media. A plain canvas will be used.";
  $("voiceover-status").textContent=voice?voice.name:"No custom voice track selected.";$("music-status").textContent=music?music.name:"No music track selected.";$("srt-status").textContent=sub?"Ready: "+sub.name:"Optional subtitles";
  setTheme(s.theme);
  show($("create-downloads"),false);show($("publish-result"),false);show($("batch-result"),false);
  if(source){$("source-video").src="/media/uploads/"+source.id;$("source-info").textContent=source.name+" · "+clock(source.info.duration);show(drop,false);show($("source-preview"));$("analyze").disabled=false}else{$("source-video").removeAttribute("src");show(drop);show($("source-preview"),false);$("analyze").disabled=true}
  if(analysis){showAnalysis(analysis);if(s.selected!=null&&analysis.result.cuts[s.selected])selectClip(s.selected);if(s.fields["start-time"])$("start-time").value=s.fields["start-time"];if(s.fields["end-time"])$("end-time").value=s.fields["end-time"];for(const id of ["layout","clip-style"])if(s.fields[id])$(id).value=s.fields[id];$("clip-captions").checked=s.fields["clip-captions"]??true;updateRange()}
  else resetAnalysis();
  show($("caption-editor"),false);if(render){mediaOutput("create",render.result);await loadCaptionEditor(render.result,s.fields["caption-draft"]===undefined);$("preview-caption").textContent=tr("Previous rendered video · review before posting")}
  if(publish){$("cover-preview").src=publish.result.cover;$("cover-download").href=publish.result.cover+"?download=1";show($("publish-result"))}
  if(batch)displayBatch(batch);
  switchTab(s.tab);savedSignature=JSON.stringify(snapshot());dirty=false;projectLabel(p.name+tr(" · saved"));
 }catch(e){projectLabel("Could not open project: "+e.message)}
 finally{restoring=false}
}
document.addEventListener("input",e=>{if(projectFields.includes(e.target.id)||e.target.name==="caption-style")scheduleSave()});
document.addEventListener("change",e=>{if(projectFields.includes(e.target.id)||e.target.name==="caption-style")scheduleSave()});
window.addEventListener("beforeunload",e=>{if(!restoring&&dirty&&meaningful()){e.preventDefault();e.returnValue=""}});

/* Neural voice installation and real A/B audition. */
$("pin-voice").addEventListener("click",()=>{if(!state.voiceAudition)return;const v=state.voiceAudition;$("pinned-audio").src=v.url;$("pinned-name").textContent="Pinned: "+v.voice+" · "+v.engine;show($("voice-pinned"));});
$("clear-pin").addEventListener("click",()=>{$("pinned-audio").pause();$("pinned-audio").removeAttribute("src");show($("voice-pinned"),false)});
for(const [a,b] of [["voice-preview","pinned-audio"],["pinned-audio","voice-preview"]])$(a).addEventListener("play",()=>$(b).pause());
let downloadsAvailable=false;
function modelSelected(){
 const m=state.neuralModels.find(x=>x.id===$("catalog-voice").value);
 if(m){$("voice-license").href=m.license_url;$("voice-license").textContent="Review "+m.name+" model card & license"}else $("voice-license").removeAttribute("href");
 $("download-voice").disabled=!downloadsAvailable||!m||m.installed||!$("license-accepted").checked||!!state.jobsActive;
 $("catalog-status").textContent=!downloadsAvailable?"Install the optional Piper engine to enable downloads. Local ZIP import is still available.":m?.installed?"Model pair already installed. Select it in Voice profile.":"Download uses internet once; synthesis runs locally."
}
async function loadNeuralCatalog(){
 try{const data=await api("/api/voices/catalog");state.neuralModels=data.models;downloadsAvailable=data.download_available;const before=$("catalog-voice").value;$("catalog-voice").replaceChildren();for(const m of data.models)$("catalog-voice").append(option(m.id,m.name+" · "+m.language+(m.installed?" · installed":" · medium")));if(data.models.some(m=>m.id===before))$("catalog-voice").value=before;modelSelected()}catch(e){$("catalog-status").textContent=e.message}
}
$("catalog-voice").addEventListener("change",()=>{$("license-accepted").checked=false;modelSelected()});
$("license-accepted").addEventListener("change",modelSelected);
function selectInstalled(list,model){$("voice-search").value="";populateVoices(list);const preferred=list.find(v=>v.model===model&&v.available);if(preferred){$("voice").value=preferred.id;voiceDescription();updatePreview()}}
$("download-voice").addEventListener("click",async()=>{if(state.jobsActive||!$("license-accepted").checked)return;$("download-voice").disabled=true;try{const j=await job("/api/voice-download",{model:$("catalog-voice").value,license_accepted:true},"pack-status");selectInstalled(j.result.voices,j.result.models[0]);notify("pack-status","Voice model installed. Audition it before rendering.","success")}catch(e){notify("pack-status",e.message,"error")}finally{$("license-accepted").checked=false;loadNeuralCatalog()}});
$("import-voice").addEventListener("click",async()=>{const f=$("voice-pack").files[0];if(!f||state.jobsActive){notify("pack-status","Select a trusted voice-pack ZIP first.","error");return}if(f.size>350*1024*1024){notify("pack-status","Voice pack exceeds 350 MB.","error");return}state.pendingAssets++;$("import-voice").disabled=true;notify("pack-status","Importing local model pairs…");try{const response=await fetch("/api/voices/import",{method:"POST",body:f}),data=await response.json();if(!response.ok)throw Error(data.error);selectInstalled(data.voices,data.models[0]);notify("pack-status",data.models.length+" model pair(s) imported. Audio synthesis requires an installed Piper engine.","success");$("voice-pack").value=""}catch(e){notify("pack-status",e.message,"error")}finally{state.pendingAssets--;$("import-voice").disabled=false;loadNeuralCatalog();scheduleSave()}});

/* Local caption editor, preserving the original clean master and the user's SRT draft. */
function timestamp(sec){const t=Math.max(0,Math.round(sec*1000));return String(Math.floor(t/3600000)).padStart(2,"0")+":"+String(Math.floor(t/60000)%60).padStart(2,"0")+":"+String(Math.floor(t/1000)%60).padStart(2,"0")+","+String(t%1000).padStart(3,"0")}
function parseTime(s){const m=s.trim().match(/^(\d{2}):(\d{2}):(\d{2})[,.](\d{3})$/);if(!m)throw Error("Use HH:MM:SS,mmm for cue times.");return Number(m[1])*3600+Number(m[2])*60+Number(m[3])+Number(m[4])/1000}
function readCueDraft(){
 const raw=$("caption-draft").value.replace(/\r/g,"").trim();
 if(!raw){state.captionRows=[];return}
 const rows=raw.split(/\n\s*\n/).map((block,i)=>{const lines=block.split("\n");if(/^\d+$/.test(lines[0].trim()))lines.shift();const [a,b,...rest]=lines.shift().split("-->");if(!a||!b||rest.length||!lines.join(" ").trim())throw Error("Invalid SRT cue "+(i+1));const start=parseTime(a),end=parseTime(b);return {start,end,text:lines.join(" ").trim()}});
 state.captionRows=rows;
}
function writeCueDraft(){ $("caption-draft").value=state.captionRows.map((c,i)=>(i+1)+"\n"+timestamp(c.start)+" --> "+timestamp(c.end)+"\n"+c.text.replace(/[\r\n]+/g," ")).join("\n\n");scheduleSave()}
const cuePageSize=8;
function drawCueRows(){
 const root=$("caption-cues");root.replaceChildren();const n=state.captionRows.length,pages=Math.max(1,Math.ceil(n/cuePageSize));state.captionPage=Math.min(pages-1,Math.max(0,state.captionPage));$("caption-count").textContent=n+" cues";$("cue-page").textContent=(state.captionPage+1)+" / "+pages;$("cue-prev").disabled=state.captionPage===0;$("cue-next").disabled=state.captionPage>=pages-1;
 if(!n)root.append(make("p","small muted","No subtitle cues. Add a cue to create captions."));
 state.captionRows.slice(state.captionPage*cuePageSize,(state.captionPage+1)*cuePageSize).forEach((c,i)=>{
   const index=state.captionPage*cuePageSize+i,row=make("div","cue"),head=make("div","cue-head"),actions=make("div","cue-actions");
   const play=make("button","secondary compact",tr("Seek")),remove=make("button","secondary compact",tr("Remove"));play.type=remove.type="button";play.addEventListener("click",()=>{const v=$("created-video");show(v);v.pause();try{v.currentTime=c.start}catch{}});remove.addEventListener("click",()=>{state.captionRows.splice(index,1);writeCueDraft();drawCueRows()});actions.append(play,remove);head.append(make("strong","","Cue "+(index+1)),actions);row.append(head);
   const advisory=make("p","small muted");function assess(){const length=c.end-c.start,cps=length>0?c.text.trim().length/length:Infinity;const problems=[];if(c.end<=c.start)problems.push("Invalid time range");if(index>0&&state.captionRows[index-1].end>c.start+.001)problems.push("Overlaps previous cue");if(cps>20)problems.push("Fast reading pace");if(c.text.length>84)problems.push("Long cue");advisory.textContent=problems.length?problems.join(" · "):"Reading pace: "+Math.round(cps)+" chars/s";advisory.classList.toggle("cue-warning",problems.length>0)}assess();
   const times=make("div","cue-times");for(const key of ["start","end"]){const box=make("div"),input=make("input");input.type="number";input.step=".001";input.min="0";input.max=String(state.captionDuration+.05);input.value=c[key].toFixed(3);input.id="cue-"+key+"-"+index;const label=make("label","",key==="start"?"Start (s)":"End (s)");label.htmlFor=input.id;input.addEventListener("change",()=>{const x=Number(input.value);if(Number.isFinite(x)&&x>=0&&x<=state.captionDuration+.05){c[key]=x;writeCueDraft();assess()}else input.value=c[key].toFixed(3)});box.append(label,input);times.append(box)}row.append(times);
   const text=make("textarea");text.value=c.text;text.maxLength=700;text.rows=2;text.setAttribute("aria-label","Cue "+(index+1)+" text");text.addEventListener("input",()=>{c.text=text.value;writeCueDraft();assess()});row.append(text,advisory);root.append(row)
 });
}
async function loadCaptionEditor(result,reset){
 state.captionDuration=result.duration;show($("caption-editor"),!!result.caption_editable);if(!result.caption_editable)return;
 try{if(reset){const res=await fetch(result.srt);if(!res.ok)throw Error("Could not load exported subtitles.");$("caption-draft").value=await res.text()}state.captionPage=0;readCueDraft();drawCueRows();$("add-cue").disabled=false;clear("caption-status")}catch(e){notify("caption-status",e.message,"error")}
}
$("cue-prev").addEventListener("click",()=>{state.captionPage--;drawCueRows()});
$("cue-next").addEventListener("click",()=>{state.captionPage++;drawCueRows()});
$("caption-draft").addEventListener("input",()=>{state.captionRows=[];$("caption-cues").replaceChildren(make("p","small muted","SRT draft changed. Select Update cue list to edit individual cues."));$("cue-prev").disabled=$("cue-next").disabled=true;$("add-cue").disabled=true;$("caption-count").textContent="Draft"});
$("parse-cues").addEventListener("click",()=>{try{readCueDraft();state.captionPage=0;drawCueRows();$("add-cue").disabled=false;clear("caption-status")}catch(e){notify("caption-status",e.message,"error")}});
$("add-cue").addEventListener("click",()=>{const start=state.captionRows.at(-1)?.end||0,end=Math.min(state.captionDuration,start+2);if(end<=start){notify("caption-status","No room after the last cue. Adjust its ending first.","error");return}state.captionRows.push({start,end,text:""});state.captionPage=Math.floor((state.captionRows.length-1)/cuePageSize);writeCueDraft();drawCueRows();$("caption-cues").querySelector(".cue:last-child textarea")?.focus()});
$("reset-captions").addEventListener("click",async()=>{if(!state.renderId||state.jobsActive)return;try{const j=await api("/api/jobs/"+state.renderId);await loadCaptionEditor(j.result,true);$("add-cue").disabled=false;scheduleSave()}catch(e){notify("caption-status",e.message,"error")}});
$("revise-captions").addEventListener("click",async()=>{if(!state.renderId||state.jobsActive)return;$("revise-captions").disabled=true;try{const j=await job("/api/caption-revise",{render:state.renderId,srt:$("caption-draft").value,caption_style:document.querySelector('input[name="caption-style"]:checked').value,caption_position:$("caption-position").value,caption_size:$("caption-size").value,captions:$("captions").checked},"caption-status");state.renderId=j.id;mediaOutput("create",j.result);$("preview-caption").textContent="Revised captions · original narration and visuals";await loadCaptionEditor(j.result,true);$("add-cue").disabled=false;notify("caption-status","Caption revision exported. Previous render remains in your library.","success");scheduleSave()}catch(e){notify("caption-status",e.message,"error")}finally{$("revise-captions").disabled=false}});

function draftForRange(){
 const start=Number($("start-time").value),end=Number($("end-time").value);
 return state.clipDrafts.find(d=>d.index===state.selected&&Math.abs(d.start-start)<.001&&Math.abs(d.end-end)<.001)
}
function refreshClipDraft(){
 const draft=draftForRange(),field=$("clip-caption-draft");field.disabled=!draft;
 if(draft){field.value=draft.text;$("clip-draft-status").textContent="Revised captions for "+clock(draft.start)+" – "+clock(draft.end)}
 else{field.value="";$("clip-draft-status").textContent=state.clipDrafts.some(d=>d.index===state.selected)?"Range changed; load captions for the new range to revise them.":"Original analysis captions will be used."}
}
$("load-clip-captions").addEventListener("click",async()=>{
 if(state.jobsActive)return;
 try{const cut=currentCut(),analysis=state.analysis.id,button=$("load-clip-captions");button.disabled=true;
  try{const data=await api("/api/analysis/"+analysis+"/captions?start="+encodeURIComponent(cut.start)+"&end="+encodeURIComponent(cut.end));
   if(state.analysis?.id!==analysis||state.selected!==cut.index||Number($("start-time").value)!==cut.start||Number($("end-time").value)!==cut.end)return;
   if(data.srt.length>12000)throw Error("Caption editing limit exceeded; use original analysis captions or a shorter range.");
   state.clipDrafts=state.clipDrafts.filter(d=>d.index!==cut.index);state.clipDrafts.push({index:cut.index,start:cut.start,end:cut.end,text:data.srt});refreshClipDraft();scheduleSave()
  }finally{button.disabled=false}
 }catch(e){notify("export-status",e.message,"error")}
});
$("clip-caption-draft").addEventListener("input",()=>{const draft=draftForRange();if(draft){draft.text=$("clip-caption-draft").value;scheduleSave()}});
$("clear-clip-captions").addEventListener("click",()=>{if(state.jobsActive)return;state.clipDrafts=state.clipDrafts.filter(d=>d.index!==state.selected);refreshClipDraft();scheduleSave()});

/* File-based QC and portable projects. */
async function reviewOutput(id,index){
 if(!id||state.jobsActive){return}
 switchTab("library");show($("review-desk"));show($("review-content"),false);$("review-desk").scrollIntoView({block:"start",behavior:"smooth"});
 try{
  const j=await job("/api/review",{job:id,index},"review-status"),r=j.result.report,v=r.video;
  const specs=$("review-specs");specs.replaceChildren();
  for(const [label,val] of [["Frame",v.width+" × "+v.height],["Duration",v.duration+" s"],["Frame rate",v.fps+" fps"],["File size",(v.bytes/1024/1024).toFixed(1)+" MB"]]){
   const el=make("div","review-metric");el.append(make("small","muted",label),make("strong","",val));specs.append(el)
  }
  const checks=$("review-checks");checks.replaceChildren();
  for(const c of r.checks){const row=make("div","review-row"),info=make("div");info.append(make("strong","",tr(c.label)),make("small","",tr(c.detail)));row.append(info,make("span","review-state "+c.status,c.status==="pass"?"Pass":"Check"));checks.append(row)}
  const intervals=$("review-intervals");intervals.replaceChildren();
  for(const [label,arr] of [["Quiet audio",r.audio.silence],["Near-black picture",r.black_intervals]]){
   if(arr.length){const details=make("details","review-detail"),summary=make("summary","",label+" · "+arr.length+" interval(s)");details.append(summary);for(const [a,b] of arr)details.append(make("p","small",a.toFixed(2)+" s – "+b.toFixed(2)+" s"));intervals.append(details)}
  }
  $("review-note").textContent=r.note;$("review-download").href=j.result.zip+"?download=1";$("review-json").href=j.result.report_url+"?download=1";
  show($("review-content"));notify("review-status",r.review_count?r.review_count+" finding(s) to check.":"No warnings from automated checks. Manual review is still required.",r.review_count?"":"success");history();
 }catch(e){notify("review-status",e.message,"error")}
}
for(const prefix of ["create","clip"]){const b=$(prefix+"-review");b.addEventListener("click",()=>reviewOutput(b.dataset.job))}
async function packageProject(id){
 if(state.jobsActive||state.uploading)return;
 show($("project-package-download"),false);
 try{const j=await job("/api/project-package",{project:id},"project-package-status");$("project-package-download").href=j.result.zip+"?download=1";show($("project-package-download"));notify("project-package-status","Saved inputs packaged · "+j.result.media_count+" media file(s).","success");history()}catch(e){notify("project-package-status",e.message,"error")}
}
$("project-import").addEventListener("click",async()=>{
 const f=$("project-import-file").files[0];if(!f||state.jobsActive||state.uploading){notify("project-package-status","Select a project ZIP and wait for active work to finish.","error");return}
 if(f.size>4*1024**3+1048576+65536){notify("project-package-status","Project ZIP exceeds size limit.","error");return}
 $("project-import").disabled=true;state.uploading=true;notify("project-package-status","Validating archive and restoring original sources…");
 try{const res=await fetch("/api/projects/import",{method:"POST",body:f}),p=await res.json();if(!res.ok)throw Error(p.error);await loadProjects();$("project-import-file").value="";notify("project-package-status","Imported as a new saved project: "+p.name+". Open it from the list.","success")}
 catch(e){notify("project-package-status",e.message,"error")}finally{$("project-import").disabled=false;state.uploading=false}
});

/* Real local system readiness verification; never report optional models as tested. */
let systemReport=null;
async function systemCheck(){
 const button=$("system-check");if(button.disabled)return;
 button.disabled=true;show($("system-results"),false);
 try{
  notify("system-status","Checking media tools, workspace storage and a real captioned MP4 export…");
  systemReport=await api("/api/diagnostics");
  const root=$("system-checks");root.replaceChildren();
  for(const c of systemReport.checks){
   const row=make("div","review-row"),info=make("div");info.append(make("strong","",tr(c.label)),make("small","",tr(c.detail)));
   const label={pass:"Pass",fail:"Required",warn:"Check",optional:"Optional"}[c.status];
   row.append(info,make("span","review-state "+c.status,tr(label)));root.append(row)
  }
  show($("system-results"));notify("system-status",systemReport.ready?"Core tools ready. Optional engines may require separate setup.":"Resolve required checks before rendering.",systemReport.ready?"success":"error");
  $("engine").classList.toggle("err",!systemReport.ready);$("engine").textContent=tr(systemReport.ready?"✓ Media engine verified":"! Check media setup");
 }catch(e){notify("system-status",e.message,"error")}finally{button.disabled=false}
}
$("system-check").addEventListener("click",systemCheck);
$("engine").addEventListener("click",()=>{switchTab("library");$("system-panel").scrollIntoView({block:"start"});systemCheck()});
$("system-copy").addEventListener("click",async()=>{
 if(!systemReport)return;
 try{await navigator.clipboard.writeText(JSON.stringify(systemReport,null,2));notify("system-status","Diagnostic report copied.","success")}
 catch(e){notify("system-status","Clipboard unavailable; check your browser permissions.","error")}
});

/* Explicit local speech model installation. Saved projects store a portable managed identifier. */
let speechModels=[],speechAvailable=false;
function speechSelection(){
 const m=speechModels.find(x=>x.id===$("speech-model-select").value),enabled=!!m;
 $("speech-license").href=m?.model_url||"#";$("speech-license").setAttribute("aria-disabled",String(!enabled));
 $("speech-download").disabled=!speechAvailable||!enabled||m.installed||!$("speech-accepted").checked||!!state.jobsActive;
 $("speech-use").disabled=!enabled||!m.installed||!speechAvailable||!!state.jobsActive;
 $("speech-info").textContent=tr(!speechAvailable?"Install optional AI engines using Setup_AI_Engines.cmd, then restart Studio.":m?.installed?"Installed locally. Use this model in both editors.":"Download uses internet once; recognition runs locally.");
}
async function loadSpeechCatalog(){
 try{const data=await api("/api/speech/catalog");speechModels=data.models;speechAvailable=data.download_available;
 const select=$("speech-model-select"),before=select.value;select.replaceChildren();for(const m of speechModels)select.append(option(m.id,m.id+" · "+tr(m.label)+" · "+Math.ceil(m.bytes/1e6)+" MB"+(m.installed?" · "+tr("Installed"):"")));if(speechModels.some(m=>m.id===before))select.value=before;else if(speechModels.some(m=>m.installed))select.value=speechModels.find(m=>m.installed).id;speechSelection()}
 catch(e){notify("speech-status",e.message,"error")}
}
$("speech-refresh").addEventListener("click",loadSpeechCatalog);
$("speech-model-select").addEventListener("change",()=>{$("speech-accepted").checked=false;speechSelection()});
$("speech-accepted").addEventListener("change",speechSelection);
$("speech-use").addEventListener("click",()=>{
 const m=speechModels.find(x=>x.id===$("speech-model-select").value);if(!m?.installed||!speechAvailable||state.jobsActive)return;
 $("model-path").value=$("timing-model").value="managed:"+m.id;scheduleSave();notify("speech-status","Selected in both editors. You can now use automatic subtitles or speech-aligned captions.","success");
});
$("speech-download").addEventListener("click",async()=>{
 if($("speech-download").disabled)return;$("speech-download").disabled=true;
 try{const j=await job("/api/speech-download",{model:$("speech-model-select").value,license_accepted:$("speech-accepted").checked},"speech-status");$("model-path").value=$("timing-model").value=j.result.reference;scheduleSave();notify("speech-status","Speech model installed and selected in both editors.","success")}
 catch(e){notify("speech-status",e.message,"error")}finally{$("speech-accepted").checked=false;await loadSpeechCatalog()}
});
els(".open-models").forEach(b=>b.addEventListener("click",()=>{switchTab("library");$("speech-model-panel").scrollIntoView({block:"start"});loadSpeechCatalog()}));
$("ui-language").addEventListener("change",async()=>{
 const select=$("ui-language"),next=select.value;
 if(next===locale)return;
 if(state.jobsActive||state.pendingAssets||state.uploading){select.value=locale;projectLabel(tr("Wait for the active media operation."));return}
 if(meaningful()){
   if(!await saveProject(!state.project)){select.value=locale;return}
   if(state.project)sessionStorage.setItem("oss-resume-project",state.project.id);
 }
 localStorage.setItem("oss-language",next);restoring=true;dirty=false;window.location.reload();
});
