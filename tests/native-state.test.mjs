import assert from "node:assert/strict";
import test from "node:test";
import {validateAiraState} from "../native/AiraHomeState.sys.mjs";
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
