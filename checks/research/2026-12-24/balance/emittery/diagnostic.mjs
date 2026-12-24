import assert from 'node:assert/strict';
import {pathToFileURL} from 'node:url';
import {resolve} from 'node:path';
const {default:Emittery}=await import(pathToFileURL(resolve(process.argv[2],'index.js')));
const realSet=globalThis.setTimeout,realClear=globalThis.clearTimeout,rows=[];
async function check(name,fn){
 const pending=new Map(),promises=[];
 globalThis.setTimeout=(cb,ms,...args)=>{const id={unref(){return this;}};pending.set(id,{cb,args});return id;};
 globalThis.clearTimeout=id=>{pending.delete(id);};
 const once=(e,...args)=>{const p=e.once(...args);p.catch(()=>{});promises.push(p);return p;};
 const fire=()=>{assert.equal(pending.size,1);const [id,t]=pending.entries().next().value;pending.delete(id);t.cb(...t.args);};
 try{await fn(once,pending,fire);rows.push({name,passed:true});}
 catch(e){rows.push({name,passed:false,error:e.name+': '+e.message});}
 finally{for(const p of promises){try{p.off();}catch{}}pending.clear();globalThis.setTimeout=realSet;globalThis.clearTimeout=realClear;}
}
const settle=async p=>{let id;try{return await Promise.race([p.then(value=>({kind:'resolved',value}),error=>({kind:'rejected',error})),new Promise(r=>{id=realSet(()=>r({kind:'pending'}),300);})]);}finally{realClear(id);}};
await check('event wins before deinit abort',(async(once,pending)=>{
 const e=new Emittery(),a=new AbortController();e.init('x',()=>()=>a.abort(new Error('during deinit')));
 const p=once(e,'x',{timeout:10,signal:a.signal});await e.emit('x',42);
 assert.deepEqual(await settle(p),{kind:'resolved',value:{name:'x',data:42}});assert.equal(pending.size,0);assert.equal(e.listenerCount('x'),0);
}));
await check('timeout wins before deinit abort',(async(once,pending,fire)=>{
 const e=new Emittery(),a=new AbortController();e.init('x',()=>()=>a.abort(new Error('during deinit')));
 const p=once(e,'x',{timeout:10,signal:a.signal});fire();const o=await settle(p);
 assert.equal(o.kind,'rejected');assert.equal(o.error.name,'TimeoutError');assert.equal(pending.size,0);assert.equal(e.listenerCount('x'),0);
}));
await check('matching event and throwing deinit clears timer',(async(once,pending)=>{
 const e=new Emittery(),boom=new Error('cleanup');e.init('x',()=>()=>{throw boom;});
 const p=once(e,'x',{timeout:15});await e.emit('x',42);const o=await settle(p);
 assert.equal(o.kind,'rejected');assert.equal(o.error,boom);assert.equal(pending.size,0);assert.equal(e.listenerCount('x'),0);
}));
console.log(JSON.stringify(rows,null,2));
