import assert from 'node:assert/strict';
import {pathToFileURL} from 'node:url';
import {resolve} from 'node:path';
const {quantile,quantiles}=await import(pathToFileURL(resolve(process.argv[2],process.argv[3] || 'src/index.js')));
const out=[];
function check(name,fn){try{fn();out.push({name,passed:true});}catch(e){out.push({name,passed:false,error:e.name+': '+e.message});}}
check('empty scalar short-circuits coercion, batch agrees',()=>{
  let converted=0;
  let p={valueOf(){converted++;throw new Error('coerced empty probability');}};
  assert.strictEqual(quantile([],p),undefined);
  assert.deepEqual(quantiles([], [p, Symbol('p')]),[undefined,undefined]);
  assert.equal(converted,0);
});
check('nonempty scalar coercion error and batch iterator cleanup',()=>{
  assert.throws(()=>quantile([1,2],Symbol()),TypeError);
  let closed=false;
  function* probs(){try{yield .5;yield Symbol();yield .7;}finally{closed=true;}}
  assert.throws(()=>quantiles([1,2],probs()),TypeError);
  assert.equal(closed,true);
});
check('one coercion per probability on nonempty data',()=>{
  let calls=0;
  let p={valueOf(){calls++;return .5;}};
  assert.deepEqual(quantiles([1,5],[p,p]),[3,3]);
  assert.equal(calls,2);
});
console.log(JSON.stringify(out,null,2));
