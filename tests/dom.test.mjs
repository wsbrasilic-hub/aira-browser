import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
const html=fs.readFileSync(new URL("../home/index.html",import.meta.url),"utf8");
class El {
 constructor(tag="div"){this.tagName=tag;this.children=[];this.dataset={};this.value="";this.textContent="";this.attrs={};this.hidden=false}
 append(...x){this.children.push(...x)} replaceChildren(...x){this.children=x} setAttribute(k,v){this.attrs[k]=v}
 showModal(){this.open=true} close(){this.open=false} click(){return this.onclick?.()} remove(){}
}
const ids=Object.fromEntries([...html.matchAll(/\bid="([\w-]+)"/g)].map(m=>[m[1],new El()]));
const store=new Map();
globalThis.document={getElementById:id=>ids[id]||null,createElement:tag=>new El(tag),documentElement:new El("html"),body:new El("body"),querySelectorAll:()=>[]};
globalThis.window={addEventListener(){}};
globalThis.localStorage={getItem:k=>store.get(k)||null,setItem:(k,v)=>store.set(k,v)};
globalThis.location={last:null,assign(url){this.last=url}};
await import("../home/app.mjs");
const submit=id=>ids[id].onsubmit({preventDefault(){}});
test("simulated DOM: edits, space, settings, persists, search",()=>{
 assert.equal(ids.tiles.children[0].className,"empty");
 ids.add.click();ids.shortcutName.value="Exemplo";ids.shortcutUrl.value="example.com";ids.shortcutColor.value="purple";submit("editForm");
 assert.equal(ids.tiles.children[0].children[0].href,"https://example.com/");
 assert.equal(JSON.parse(store.get("aira-home-8")).shortcuts.work.length,1);
 ids.spaces.children[1].click();assert.equal(ids.tiles.children[0].className,"empty");
 ids.spaces.children[0].click();assert.equal(ids.tiles.children[0].className,"tile");
 ids.customize.click();ids.theme.value="dark";ids.theme.onchange();assert.equal(document.documentElement.dataset.theme,"dark");
 ids.name.value="Pessoa Teste";ids.name.onchange();assert.match(ids.greeting.textContent,/Pessoa Teste/);
 ids.query.value="javascript:alert(1)";submit("search");assert.equal(location.last,null);
 ids.query.value="https://example.com";submit("search");assert.equal(location.last,"https://example.com/");
});


test("panel toggle, duplicate space selection, and manual update center",()=>{
 assert.equal(ids.sidebar.hidden,false);ids.sidebarToggle.click();assert.equal(ids.sidebar.hidden,true);
 assert.equal(JSON.parse(store.get("aira-home-8")).panel,"hidden");
 ids.sidebarToggle.click();assert.equal(ids.sidebar.hidden,false);
 ids.railSpaces.children[1].click();assert.equal(ids.tiles.children[0].className,"empty");
 ids.railSpaces.children[0].click();assert.equal(ids.tiles.children[0].className,"tile");
 ids.railUpdates.click();assert.equal(ids.updateCenter.open,true);
});

test("performance selector persists without touching personal shortcuts",()=>{
 ids.customize.click();ids.performance.value="balanced";ids.performance.onchange();
 const s=JSON.parse(store.get("aira-home-8"));assert.equal(s.performance,"balanced");
 assert.equal(s.shortcuts.work.length,1);
});
