import test from "node:test";import assert from "node:assert/strict";
import {address,webURL,cleanShortcut,defaults,cleanModel,importModel,exportModel} from "../home/model.mjs";
test("search and address",()=>{assert.equal(address("example.com"),"https://example.com/");assert.equal(address("bom dia"),"https://www.google.com/search?q=bom%20dia")});
test("reject non-web schemes and credentials",()=>{for(const u of ["javascript:alert(1)","data:text/html,a","file:///C:/x","chrome://test","https://user:password@example.com"])assert.equal(webURL(u),null);assert.equal(address("javascript:alert(1)"),null)});
test("backups compatible with v7",()=>{const data=defaults();assert.deepEqual(importModel({format:"aira7",version:1,data}),data);assert.equal(exportModel(data).format,"aira8")});
test("clean imports reject invalid links, deduplicate",()=>{const data=defaults();data.shortcuts.work=[{name:"Test",url:"https://example.com"},{name:"Duplicate",url:"https://example.com/"},{name:"Unsafe",url:"javascript:a"}];assert.equal(cleanModel(data).shortcuts.work.length,1);assert.equal(cleanShortcut(data.shortcuts.work[2]),null)});
test("clean edition starts empty",()=>{assert.equal(defaults().name,"");assert.equal(defaults().shortcuts.work.length,0)});
