import assert from 'node:assert/strict';
import {pathToFileURL} from 'node:url';
import {resolve} from 'node:path';
const repo=resolve(process.argv[2]);
const entry=process.argv[3] || 'src/index.js';
const lib=await import(pathToFileURL(resolve(repo,entry)));
const {quantile, quantiles}=lib;
const rows=[];
const eq=(got,want)=>{
  assert(Array.isArray(got),'normal Array required');
  assert.equal(got.length,want.length);
  for (let i=0;i<want.length;i++) assert(got[i] === want[i] || (Number.isNaN(got[i])&&Number.isNaN(want[i])), 'index '+i+': '+got[i]+' != '+want[i]);
};
function test(name,kind,fn){
  try {fn();rows.push({name,kind,passed:true});}
  catch(e){rows.push({name,kind,passed:false,error:e.name+': '+e.message});}
}
function single(values,ps,accessor){eq(quantiles(values,ps,accessor),ps.map(p=>quantile(values,p,accessor)));}
test('legacy single quantile control','functional',()=>assert.equal(quantile([9,1,7,3],.5),5));
test('public named function','functional',()=>assert.equal(typeof quantiles,'function'));
test('R7 independent exact values, input order and repeats','functional',()=>{
  const vals=[20,3,7,6,8,8,10,13,15,16],ps=[.75,0,.25,.5,1,.25];
  eq(quantiles(vals,ps),[14.5,3,7.25,9,20,7.25]); assert.deepEqual(vals,[20,3,7,6,8,8,10,13,15,16]); assert.deepEqual(ps,[.75,0,.25,.5,1,.25]);
});
test('single use iterable values and probabilities','functional',()=>{
  function* vals(){yield 18;yield 2;yield 6;yield 10;}
  function* probs(){yield .25;yield .75;yield .25;}
  eq(quantiles(vals(),probs()),[5,12,5]);
});
test('invalid and clamped probabilities','functional',()=>single([10,1,5],[undefined,NaN,'no',null,-2,2,Infinity,-Infinity,'0.5']));
test('empty data and empty probabilities','functional',()=>{
  eq(quantiles([], [0,.5,1,'bad']),[undefined,undefined,undefined,undefined]);
  eq(quantiles([1,4,9], []),[]);
});
test('filter, coercion and singleton','functional',()=>{
  single([null,undefined,NaN,'A','4',8,'2'],[0,.25,.5,.75,1,NaN]);
  single([null,'9',NaN],[0,.5,1,2,NaN]);
});
test('infinite values exact existing numerical semantics','functional',()=>{
  for(const a of [[-Infinity,1,4,Infinity],[Infinity,Infinity],[-Infinity,-Infinity],[1,1,Infinity],[Infinity,1,-Infinity,2]]) single(a,[0,.25,1/3,.5,2/3,.75,1]);
});
test('accessor sees source objects, order and original iterable','functional',()=>{
  const a=[{n:6},{n:null},{n:2},{n:10}], seen=[];
  eq(quantiles(a,[.25,0,.75],(d,i,source)=>{seen.push([d,i,source]);return d.n;}),[4,2,8]);
  assert.equal(seen.length,a.length);
  for(let i=0;i<a.length;i++){assert.equal(seen[i][0],a[i]);assert.equal(seen[i][1],i);assert.equal(seen[i][2],a);}
});
test('typed arrays unchanged','functional',()=>{
  const a=new Float64Array([5,-3,1,8]);single(a,[.5,1,0,.1]);assert.deepEqual([...a],[5,-3,1,8]);
});
test('seeded mixed-case differential','functional',()=>{
  let seed=3819;const rand=()=>((seed=Math.imul(seed,1664525)+1013904223>>>0)/2**32);
  for(let k=0;k<40;k++){const a=Array.from({length:k},()=>Math.round(rand()*100)-50); a.push(NaN,null); const ps=Array.from({length:13},()=>rand()*1.5-.25);single(a,ps);}
});
test('one value preparation regardless of probability count','resource',()=>{
  const n=257,m=511;let pulled=0,access=0;
  const source={*[Symbol.iterator](){for(let i=0;i<n;i++){pulled++;yield (i*37)%n;}}};
  const probs=Array.from({length:m},(_,i)=>i/(m-1)); const out=quantiles(source,probs,(v,i,o)=>{assert.equal(o,source);assert.equal(i,access++);return v;});
  eq(out,probs.map(p=>(n-1)*p));assert.equal(pulled,n);assert.equal(access,n);
});
let allocations=null;
if(typeof quantiles==='function'){
  const n=2048,m=127,from=Float64Array.from,sort=Float64Array.prototype.sort;
  let fromCount=0,fromElements=0,sortCount=0,sortElements=0;
  Float64Array.from=function(...args){const result=from.apply(this,args);fromCount++;fromElements+=result.length;return result;};
  Float64Array.prototype.sort=function(...args){sortCount++;sortElements+=this.length;return sort.apply(this,args);};
  try{quantiles(Array.from({length:n},(_,i)=>(i*1747)%n),Array.from({length:m},(_,i)=>i/(m-1)));allocations={n,m,fromCount,fromElements,sortCount,sortElements};}
  catch(e){allocations={error:e.message};}
  finally{Float64Array.from=from;Float64Array.prototype.sort=sort;}
}
console.log(JSON.stringify({rows,allocations},null,2));
