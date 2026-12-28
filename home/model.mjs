import {DEFAULT_NAME,DEFAULT_SPACES,DEFAULT_SHORTCUTS} from "./edition.mjs";
export const ENGINES=Object.freeze({google:"https://www.google.com/search?q=",duckduckgo:"https://duckduckgo.com/?q=",bing:"https://www.bing.com/search?q="});
export const COLORS=["purple","blue","green","orange","red","grey"];
export const KEYS=["work","exata","personal"];
export const LIMIT=32;
export const text=(x,max)=>typeof x==="string"?x.trim().slice(0,max):"";
export function defaults(){
 return {name:DEFAULT_NAME,theme:"light",panel:"shown",performance:"economy",idleLock:"0",density:"compact",engine:"google",space:"work",spaces:DEFAULT_SPACES.map(x=>({...x})),shortcuts:Object.fromEntries(KEYS.map(k=>[k,(DEFAULT_SHORTCUTS[k]||[]).map(([name,url,symbol,color])=>({name,url,symbol,color}))]))}
}
export function webURL(value){
 if(typeof value!=="string"||value.length>4096)return null;
 try{const u=new URL(value.trim());return ["https:","http:"].includes(u.protocol)&&!u.username&&!u.password&&u.hostname?u.href:null}catch{return null}
}
export function address(value,engine="google"){
 const s=text(value,4097);if(!s||s.length>4096)return null;
 const direct=webURL(s);if(direct)return direct;
 if(/^(?:localhost|(?:[\w-]+\.)+[\w-]+|\d{1,3}(?:\.\d{1,3}){3})(?::\d+)?(?:[/?#].*)?$/i.test(s)&&! /\s/.test(s)){
  const u=webURL((/^(localhost|127\.|192\.168\.|10\.)/i.test(s)?"http://":"https://")+s);if(u)return u;
 }
 if(/^[a-z][a-z\d+.-]*:/i.test(s))return null;
 return (Object.hasOwn(ENGINES,engine)?ENGINES[engine]:ENGINES.google)+encodeURIComponent(s);
}
export function cleanShortcut(x){
 if(!x||typeof x!=="object")return null;
 const name=text(x.name,50),url=webURL(x.url);
 if(!name||!url)return null;
 return {name,url,symbol:(text(x.symbol,3)||name.slice(0,2)).toUpperCase().slice(0,3),color:COLORS.includes(x.color)?x.color:"purple"};
}
function unique(items){
 const out=[],seen=new Set();
 for(const item of items.slice(0,1000)){const v=cleanShortcut(item);if(v&&!seen.has(v.url)){seen.add(v.url);out.push(v)}if(out.length>=LIMIT)break}
 return out;
}
export function cleanModel(input){
 const d=defaults(),v=input&&typeof input==="object"?input:{};
 const out={name:typeof v.name==="string"?text(v.name,40):d.name,theme:["light","dark","violet","system"].includes(v.theme)?v.theme:d.theme,panel:["shown","hidden"].includes(v.panel)?v.panel:d.panel,performance:["economy","balanced","performance"].includes(v.performance)?v.performance:d.performance,idleLock:["0","15","30","60"].includes(v.idleLock)?v.idleLock:d.idleLock,density:["compact","cards"].includes(v.density)?v.density:d.density,engine:Object.hasOwn(ENGINES,v.engine)?v.engine:d.engine,space:KEYS.includes(v.space)?v.space:d.space,spaces:[],shortcuts:{}};
 for(const k of KEYS){
  const orig=d.spaces.find(x=>x.id===k),s=Array.isArray(v.spaces)?v.spaces.find(x=>x?.id===k):null;
  out.spaces.push({...orig,label:text(s?.label,24)||orig.label});
  out.shortcuts[k]=unique(Array.isArray(v.shortcuts?.[k])?v.shortcuts[k]:d.shortcuts[k]);
 }
 return out;
}
export function importModel(x){
 if(!x||!["aira6-lab","aira7","aira8"].includes(x.format)||x.version!==1||!x.data||!KEYS.every(k=>Array.isArray(x.data.shortcuts?.[k])))throw Error("Arquivo incompatível.");
 return cleanModel(x.data);
}
export function exportModel(x){return {format:"aira8",version:1,data:cleanModel(x)}}

