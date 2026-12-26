import test from "node:test";import assert from "node:assert/strict";
import {address,webURL,cleanShortcut,defaults,cleanModel,importModel,exportModel} from "../home/model.mjs";
test("search and address",()=>{assert.equal(address("example.com"),"https://example.com/");assert.equal(address("bom dia"),"https://www.google.com/search?q=bom%20dia")});
test("reject non-web schemes and credentials",()=>{for(const u of ["javascript:alert(1)","data:text/html,a","file:///C:/x","chrome://test","https://user:password@example.com"])assert.equal(webURL(u),null);assert.equal(address("javascript:alert(1)"),null)});
test("backups compatible with v7",()=>{const data=defaults();assert.deepEqual(importModel({format:"aira7",version:1,data}),data);assert.equal(exportModel(data).format,"aira8")});
test("clean imports reject invalid links, deduplicate",()=>{const data=defaults();data.shortcuts.work=[{name:"Test",url:"https://example.com"},{name:"Duplicate",url:"https://example.com/"},{name:"Unsafe",url:"javascript:a"}];assert.equal(cleanModel(data).shortcuts.work.length,1);assert.equal(cleanShortcut(data.shortcuts.work[2]),null)});
test("clean edition starts empty",()=>{assert.equal(defaults().name,"");assert.equal(defaults().shortcuts.work.length,0)});


test("legacy preferences migrate without losing shortcuts or changing theme",()=>{
 const v=defaults(); delete v.panel; v.name="Pessoa Teste";v.theme="dark";v.shortcuts.work=[{name:"Exemplo",url:"https://example.com/"}];
 const result=importModel({format:"aira8",version:1,data:v});assert.equal(result.panel,"shown");assert.equal(result.theme,"dark");assert.equal(result.name,v.name);assert.equal(result.shortcuts.work.length,1);
});
test("new home theme and panel are persisted, invalid choices rejected",()=>{
 const v=defaults(); v.theme="violet";v.panel="hidden";assert.deepEqual(importModel(exportModel(v)),v);
 assert.equal(cleanModel({...v,panel:"invalid"}).panel,"shown");
});
