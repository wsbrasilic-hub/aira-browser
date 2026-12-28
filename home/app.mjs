import {defaults,cleanModel,cleanShortcut,address,webURL,exportModel,importModel,LIMIT} from "./model.mjs";
const $ = id => document.getElementById(id);
const KEY = "aira-home-8";
const nativeHome=location.href==="about:aira";
let state=defaults(), editing=-1, stored=!nativeHome, loading=nativeHome, privateHome=false, saving=false;
let messageId=0, writeVersion=0, writes=Promise.resolve();
function nativeRequest(operation, data){
 return new Promise(resolve=>{
  const id=++messageId;
  let timer;
  const finish=value=>{clearTimeout(timer);document.removeEventListener("AiraHomeResponse",receive);resolve(value)};
  const receive=event=>{
   try{const value=JSON.parse(event.detail);if(value.id===id)finish(value)}catch{}
  };
  document.addEventListener("AiraHomeResponse",receive);
  timer=setTimeout(()=>finish({ok:false}),5000);
  document.dispatchEvent(new CustomEvent("AiraHomeRequest",{bubbles:true,detail:JSON.stringify({id,operation,state:data})}));
 });
}
if(!nativeHome){
 try { const saved=localStorage.getItem(KEY); if(saved) state=cleanModel(JSON.parse(saved)); } catch { stored=false; }
}
function storageNotice(){
 msg(loading?"Carregando preferências…":privateHome?"Janela privada: personalizações não são salvas.":saving?"Salvando preferências…":stored?"":"Armazenamento local indisponível. Exporte um backup antes de sair.");
 document.documentElement.dataset.storage=loading?"loading":privateHome?"private":saving?"saving":stored?"ready":"unavailable";
}
function save(){
 state=cleanModel(state);
 if(nativeHome){
  if(!privateHome){
   const version=++writeVersion,data=JSON.stringify(state);
   saving=true;
   writes=writes.then(()=>nativeRequest("save",data)).catch(()=>({ok:false})).then(answer=>{
    if(version===writeVersion){saving=false;stored=answer.ok===true;privateHome=answer.private===true;storageNotice()}
   });
  }
 }else{
  try{localStorage.setItem(KEY,JSON.stringify(state));stored=true}catch{stored=false}
 }
 render();
}
function msg(s){$("notice").textContent=s}
function node(tag,content="",cls=""){const n=document.createElement(tag);n.textContent=content;if(cls)n.className=cls;return n}
function render(){
 document.documentElement.dataset.theme=state.theme;
 document.documentElement.dataset.density=state.density;
 document.documentElement.dataset.panel=state.panel;
 $("sidebar").hidden=state.panel==="hidden";
 $("sidebarToggle").setAttribute("aria-expanded",String(state.panel==="shown"));
 const h=new Date().getHours(),g=h<12?"Bom dia":h<18?"Boa tarde":"Boa noite";
 $("greeting").textContent=g+(state.name?", "+state.name:"")+".";
 for(const id of ["spaces","railSpaces"]){
  $(id).replaceChildren();
  for(const s of state.spaces){
   const b=node("button","");b.type="button";b.setAttribute("aria-pressed",String(s.id===state.space));
   if(id==="railSpaces"){const label=node("span",s.label,"rail-label"),badge=node("span",s.label.slice(0,2).toUpperCase(),"rail-symbol "+s.color);badge.setAttribute("aria-hidden","true");b.append(badge,label)}
   else b.textContent=s.label;
   b.onclick=()=>{state.space=s.id;save()};$(id).append(b)
  }
 }
 $("tiles").replaceChildren();
 const items=state.shortcuts[state.space];
 if(!items.length)$("tiles").append(node("div","Adicione os sites que você usa neste espaço.","empty"));
 items.forEach((s,i)=>{const tile=node("div","","tile"),a=node("a"),symbol=node("span",s.symbol,"symbol "+s.color),info=node("span","","tile-info");
  a.href=s.url;a.referrerPolicy="no-referrer";info.append(node("span",s.name,"tile-title"),node("span",new URL(s.url).hostname,"host"));a.append(symbol,info);const edit=node("button","⋯","tile-edit");edit.type="button";edit.setAttribute("aria-label","Editar "+s.name);edit.onclick=()=>showEdit(i);tile.append(a,edit);$("tiles").append(tile);
 });
 $("add").disabled=items.length>=LIMIT;
 $("railAdd").disabled=items.length>=LIMIT;
 storageNotice();
}
function showEdit(index){editing=index;const s=state.shortcuts[state.space][index];$("editTitle").textContent=s?"Editar atalho":"Novo atalho";$("shortcutName").value=s?.name||"";$("shortcutUrl").value=s?.url||"";$("shortcutColor").value=s?.color||"purple";$("remove").hidden=!s;$("editError").textContent="";$("edit").showModal()}
$("add").onclick=()=>showEdit(-1);
$("editForm").onsubmit=e=>{e.preventDefault();const list=state.shortcuts[state.space];let url=webURL($("shortcutUrl").value);
 if(!url){const guess=$("shortcutUrl").value.trim();if(/^(?:[\w-]+\.)+[\w-]+(?::\d+)?(?:[/?#].*)?$/i.test(guess))url=webURL("https://"+guess)}
 const item=cleanShortcut({name:$("shortcutName").value,url,color:$("shortcutColor").value});
 if(!item){$("editError").textContent="Informe um nome e um endereço HTTP ou HTTPS válido.";return}
 if(list.some((s,i)=>s.url===item.url&&i!==editing)){$("editError").textContent="Esse site já está neste espaço.";return}
 if(editing<0){if(list.length>=LIMIT)return;list.push(item)}else list[editing]=item;
 $("edit").close();save();
};
$("remove").onclick=()=>{if(editing>=0){state.shortcuts[state.space].splice(editing,1);$("edit").close();save()}};
$("search").onsubmit=e=>{e.preventDefault();const url=address($("query").value,state.engine);if(!url){$("searchStatus").textContent="Digite um endereço HTTP/HTTPS ou termo de pesquisa.";return}location.assign(url)};
$("customize").onclick=()=>{for(const id of ["name","theme","density","engine","panel","performance","idleLock"])$(id).value=state[id];$("spaceName").value=state.spaces.find(s=>s.id===state.space).label;$("settingsStatus").textContent="";$("settings").showModal()};
for(const id of ["name","theme","density","engine","panel","performance","idleLock"])$(id).onchange=()=>{state[id]=$(id).value;save()};
$("spaceName").onchange=()=>{state.spaces.find(s=>s.id===state.space).label=$("spaceName").value;save()};
$("export").onclick=()=>{const b=new Blob([JSON.stringify(exportModel(state),null,2)],{type:"application/json"}),url=URL.createObjectURL(b),a=node("a");a.href=url;a.download="aira-atalhos.json";document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),1000);$("settingsStatus").textContent="Backup preparado."};
$("import").onclick=()=>$("importFile").click();
$("importFile").onchange=async()=>{const file=$("importFile").files[0];if(!file)return;try{if(file.size>1024*1024)throw Error("Arquivo grande demais.");const next=importModel(JSON.parse(await file.text()));if(!confirm("Substituir atalhos e preferências atuais pelo backup?"))return;state=next;save();$("settings").close();msg(stored?"Backup importado.":"Backup importado nesta sessão; armazenamento local indisponível.")}catch(e){$("settingsStatus").textContent=e.message||"Arquivo inválido."}finally{$("importFile").value=""}};
$("tools").onclick=$("railTools").onclick=()=>$("help").showModal();
$("keys").onclick=$("railKeys").onclick=()=>$("keyboard").showModal();
$("updates").onclick=$("railUpdates").onclick=()=>$("updateCenter").showModal();
$("railAdd").onclick=()=>showEdit(-1);
$("railCustomize").onclick=()=>$("customize").click();
$("sidebarToggle").onclick=()=>{state.panel=state.panel==="shown"?"hidden":"shown";save()};
for(const b of document.querySelectorAll("[data-close]"))b.onclick=() => $(b.dataset.close).close();
if(!nativeHome)window.addEventListener("storage",e=>{if(e.key===KEY){try{state=e.newValue?cleanModel(JSON.parse(e.newValue)):defaults();render()}catch{}}});
render();
if(nativeHome){
 document.body.inert=true;
 nativeRequest("load").then(answer=>{
  stored=answer.ok===true;
  privateHome=answer.private===true;
  if(stored&&answer.state)state=cleanModel(answer.state);
 }).catch(()=>{stored=false}).finally(()=>{
  loading=false;document.body.inert=false;render();
 });
}

