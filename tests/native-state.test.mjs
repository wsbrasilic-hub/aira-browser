import assert from "node:assert/strict";
import test from "node:test";
import {validateAiraState,encodeAiraState} from "../native/AiraHomeState.sys.mjs";
import {defaults} from "../home/model.mjs";
test("native storage accepts only bounded preferences",()=>{
 const d=defaults();
 d.name="Exemplo";
 d.shortcuts.work.push({name:"Teste",url:"https://example.com",symbol:"T",color:"blue"});
 d.password="never store";
 const saved=validateAiraState(JSON.stringify(d));
 assert.equal(saved.name,"Exemplo");
 assert.equal(saved.shortcuts.work[0].url,"https://example.com/");
 assert.equal(Object.hasOwn(saved,"password"),false);
});
test("reject malformed, privileged URLs and large messages",()=>{
 const d=defaults();
 d.shortcuts.work.push({name:"Bad",url:"javascript:alert(1)",symbol:"B",color:"blue"});
 assert.throws(()=>validateAiraState(JSON.stringify(d)));
 d.shortcuts.work[0].url="https://user:pass@example.com/";
 assert.throws(()=>validateAiraState(JSON.stringify(d)));
 assert.throws(()=>validateAiraState("x".repeat(550001)));
 assert.throws(()=>validateAiraState("{}"));
});


test("native validator handles v8.2.2 preferences and v8.3 theme/panel",()=>{
 const old=defaults();delete old.panel;assert.equal(validateAiraState(JSON.stringify(old)).panel,"shown");
 const v={...defaults(),theme:"violet",panel:"hidden"};assert.equal(validateAiraState(JSON.stringify(v)).panel,"hidden");assert.equal(validateAiraState(JSON.stringify(v)).theme,"violet");
 assert.throws(()=>validateAiraState(JSON.stringify({...v,panel:"invalid"})));
});

test("violet storage retains 8.2.2-compatible theme on rollback",()=>{
 const v={...defaults(),theme:"violet",panel:"hidden"};
 v.shortcuts.work.push({name:"Exemplo",url:"https://example.com/",symbol:"EX",color:"purple"});
 const raw=encodeAiraState(JSON.stringify(v));assert.equal(raw.theme,"dark");assert.equal(raw.palette,"violet");
 assert.deepEqual(validateAiraState(JSON.stringify(raw)),v);
 assert.equal(raw.shortcuts.work.length,1);
});

test("performance modes only change the two reviewed prefs",async()=>{
 const {performanceMode}=await import("../native/AiraHomeState.sys.mjs");
 assert.deepEqual(performanceMode("economy"),{preload:false,preallocated:1});
 assert.deepEqual(performanceMode("balanced"),{preload:false,preallocated:2});
 assert.deepEqual(performanceMode("performance"),{preload:true,preallocated:3});
 assert.throws(()=>performanceMode("__proto__"));
 const old=defaults();delete old.performance;
 assert.equal(validateAiraState(JSON.stringify(old)).performance,"economy");
 assert.throws(()=>validateAiraState(JSON.stringify({...old, performance:"bad"})));
});
