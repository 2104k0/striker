import assert from 'node:assert/strict';
import {pathToFileURL} from 'node:url';
import {resolve} from 'node:path';
const {default:Emittery}=await import(pathToFileURL(resolve(process.argv[2],'index.js')));
const realSet=globalThis.setTimeout,realClear=globalThis.clearTimeout,rows=[];
async function observe(p){let t;try{return await Promise.race([p.then(value=>({kind:'resolved',value}),error=>({kind:'rejected',error})),new Promise(r=>{t=realSet(()=>r({kind:'pending'}),300);})]);}finally{realClear(t);}}
for(const mode of ['event','timeout','off']){
 const timers=new Map();let promise;
 globalThis.setTimeout=(cb,ms,...a)=>{const id={unref(){return this;}};timers.set(id,()=>cb(...a));return id;};
 globalThis.clearTimeout=id=>{timers.delete(id);};
 try{
  const e=new Emittery(),a=new AbortController(),boom=new Error('abort removal reports failure');
  const remove=a.signal.removeEventListener.bind(a.signal);
  a.signal.removeEventListener=(...args)=>{remove(...args);throw boom;};
  promise=e.once(['x','y'],{signal:a.signal,timeout:10});promise.catch(()=>{});
  assert.equal(timers.size,1);
  if(mode==='event'){await e.emit('x',1);const o=await observe(promise);assert.equal(o.kind,'rejected');assert.equal(o.error,boom);}
  else if(mode==='timeout'){const [id,cb]=timers.entries().next().value;timers.delete(id);cb();const o=await observe(promise);assert.equal(o.kind,'rejected');assert.equal(o.error.name,'TimeoutError');}
  else {assert.throws(()=>promise.off(),err=>err===boom);}
  assert.equal(e.listenerCount('x'),0);assert.equal(e.listenerCount('y'),0);assert.equal(timers.size,0);
  rows.push({name:mode+' cleanup continues when abort-detachment throws',passed:true});
 }catch(e){rows.push({name:mode+' cleanup continues when abort-detachment throws',passed:false,error:e.name+': '+e.message});}
 finally{try{promise?.off();}catch{};globalThis.setTimeout=realSet;globalThis.clearTimeout=realClear;}
}
console.log(JSON.stringify(rows,null,2));
