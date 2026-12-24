import assert from 'node:assert/strict';
import {pathToFileURL} from 'node:url';
import {resolve} from 'node:path';
const {default:Emittery}=await import(pathToFileURL(resolve(process.argv[2],'index.js')));
const realSet=globalThis.setTimeout,realClear=globalThis.clearTimeout;
const results=[];
async function observe(p){
 let id;
 const deadline=new Promise(resolve=>{id=realSet(()=>resolve({status:'pending'}),300);});
 try{return await Promise.race([p.then(value=>({status:'resolved',value}),error=>({status:'rejected',error})),deadline]);}
 finally{realClear(id);}
}
async function test(name,fn){
 const pending=new Map(),promises=[];
 let serial=0;
 globalThis.setTimeout=(cb,ms,...args)=>{const id={serial:++serial,unref(){return this;}};pending.set(id,{cb,ms,args});return id;};
 globalThis.clearTimeout=id=>{pending.delete(id);};
 const ctx={
  pending,
  once(e,...args){const p=e.once(...args);p.catch(()=>{});promises.push(p);return p;},
  fire(){assert.equal(pending.size,1,'expected one active library timer');const [id,t]=pending.entries().next().value;pending.delete(id);t.cb(...t.args);}
 };
 try {await fn(ctx);results.push({name,passed:true});}
 catch(e){results.push({name,passed:false,error:e.name+': '+e.message});}
 finally{for(const p of promises){try{p.off();}catch{}}pending.clear();globalThis.setTimeout=realSet;globalThis.clearTimeout=realClear;}
}
const noListeners=(e,...es)=>{for(const x of es)assert.equal(e.listenerCount(x),0);};
const rejected=async(p,type)=>{const o=await observe(p);assert.equal(o.status,'rejected');if(typeof type==='string')assert.equal(o.error.name,type);else assert(o.error instanceof type);return o.error;};
await test('legacy once without timeout',async c=>{
 const e=new Emittery();const p=c.once(e,'x');assert.equal(c.pending.size,0);await e.emit('x',7);assert.deepEqual(await p,{name:'x',data:7});noListeners(e,'x');
});
await test('timeout rejection and multi-name cleanup',async c=>{
 const e=new Emittery();const p=c.once(e,['a','b'],{timeout:12});assert.equal(c.pending.size,1);assert.equal([...c.pending.values()][0].ms,12);c.fire();await rejected(p,'TimeoutError');noListeners(e,'a','b');
});
await test('success cancels timer and preserves payload',async c=>{
 const e=new Emittery();const p=c.once(e,['a','b'],{timeout:25});assert.equal(c.pending.size,1);await e.emit('b',undefined);assert.deepEqual((await observe(p)).value,{name:'b',data:undefined});assert.equal(c.pending.size,0);noListeners(e,'a','b');
});
await test('predicate mismatch leaves deadline live',async c=>{
 const e=new Emittery();const p=c.once(e,'x',{timeout:10,predicate:({data})=>data.ok});await e.emit('x',{ok:false});assert.equal(c.pending.size,1);assert.equal(e.listenerCount('x'),1);c.fire();await rejected(p,'TimeoutError');noListeners(e,'x');
});
await test('external abort preserves reason and cancels timer',async c=>{
 const e=new Emittery(),a=new AbortController(),reason=new Error('external');const p=c.once(e,'x',{timeout:30,signal:a.signal});assert.equal(c.pending.size,1);a.abort(reason);const o=await observe(p);assert.equal(o.status,'rejected');assert.equal(o.error,reason);assert.equal(c.pending.size,0);noListeners(e,'x');
});
await test('pre-aborted signal creates no work',async c=>{
 const e=new Emittery(),reason=new Error('already aborted');const p=c.once(e,'x',{timeout:30,signal:AbortSignal.abort(reason)});const o=await observe(p);assert.equal(o.error,reason);assert.equal(c.pending.size,0);noListeners(e,'x');
});
await test('manual off cancels timer but does not settle',async c=>{
 const e=new Emittery();const p=c.once(e,'x',{timeout:30});let settled=false;p.then(()=>{settled=true;},()=>{settled=true;});assert.equal(c.pending.size,1);p.off();p.off();await e.emit('x');await Promise.resolve();assert.equal(settled,false);assert.equal(c.pending.size,0);noListeners(e,'x');
});
await test('timeout removes external abort listener',async c=>{
 const e=new Emittery(),a=new AbortController(),signal=a.signal;
 const registrations=new Set(),add=signal.addEventListener.bind(signal),remove=signal.removeEventListener.bind(signal);
 signal.addEventListener=(name,fn,opts)=>{if(name==='abort')registrations.add(fn);return add(name,fn,opts);};
 signal.removeEventListener=(name,fn,opts)=>{if(name==='abort')registrations.delete(fn);return remove(name,fn,opts);};
 const p=c.once(e,'x',{timeout:6,signal});assert.equal(registrations.size,1);c.fire();await rejected(p,'TimeoutError');assert.equal(registrations.size,0);noListeners(e,'x');
});
await test('timeout reason wins over throwing deinit',async c=>{
 const e=new Emittery();e.init('a',()=>()=>{throw new Error('deinit');});e.init('b',()=>()=>{});
 const p=c.once(e,['a','b'],{timeout:5});c.fire();await rejected(p,'TimeoutError');noListeners(e,'a','b');
});
await test('manual off clears work even when deinit throws',async c=>{
 const e=new Emittery();e.init('x',()=>()=>{throw new Error('deinit');});const p=c.once(e,'x',{timeout:7});assert.throws(()=>p.off(),/deinit/);assert.equal(c.pending.size,0);noListeners(e,'x');
});
await test('external abort during synchronous registration',async c=>{
 const e=new Emittery(),a=new AbortController(),reason=new Error('init abort');
 e.init('x',()=>{a.abort(reason);return ()=>{};});const p=c.once(e,'x',{signal:a.signal,timeout:8});const o=await observe(p);assert.equal(o.status,'rejected');assert.equal(o.error,reason);assert.equal(c.pending.size,0);noListeners(e,'x');
});
await test('partial registration error creates no pending work',async c=>{
 const e=new Emittery();const p=c.once(e,['x',false],{timeout:9});await rejected(p,TypeError);assert.equal(c.pending.size,0);noListeners(e,'x');
});
await test('zero and max timeout accepted',async c=>{
 const e=new Emittery();for(const n of [0,2147483647]){const p=c.once(e,'x',{timeout:n});assert.equal(c.pending.size,1);assert.equal([...c.pending.values()][0].ms,n);p.off();assert.equal(c.pending.size,0);}
});
await test('explicit undefined remains no timeout',async c=>{
 const e=new Emittery();const p=c.once(e,'x',{timeout:undefined});assert.equal(c.pending.size,0);await e.emit('x',4);assert.deepEqual(await p,{name:'x',data:4});
});
for(const [v,type] of [[null,TypeError],['5',TypeError],[true,TypeError],[-1,RangeError],[.25,RangeError],[NaN,RangeError],[Infinity,RangeError],[2147483648,RangeError]]){
 await test('invalid timeout '+String(v),async c=>{
  const e=new Emittery();let inits=0;e.init('x',()=>{inits++;return ()=>{};});
  const p=c.once(e,'x',{timeout:v});await rejected(p,type);assert.equal(inits,0);assert.equal(c.pending.size,0);noListeners(e,'x');
 });
}
await test('throwing predicate behavior stays live until timeout',async c=>{
 const e=new Emittery();const boom=new Error('predicate');
 const p=c.once(e,'x',{timeout:8,predicate:()=>{throw boom;}});
 await assert.rejects(e.emit('x'),error=>error instanceof AggregateError && error.errors[0]===boom);
 assert.equal(c.pending.size,1);assert.equal(e.listenerCount('x'),1);c.fire();await rejected(p,'TimeoutError');
});
console.log(JSON.stringify(results,null,2));
