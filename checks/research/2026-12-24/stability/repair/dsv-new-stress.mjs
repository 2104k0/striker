import {pathToFileURL} from 'node:url';
import {resolve} from 'node:path';
import assert from 'node:assert/strict';
const stock=await import(pathToFileURL(resolve(process.argv[2],'src/index.js')));
const candidate=await import(pathToFileURL(resolve(process.argv[3],'src/index.js')));
let seed=0x9b827a2a; const rand=()=>((seed=(Math.imul(seed,1664525)+1013904223)>>>0)/2**32);
const alphabet=['a','b',',','"','\r','\n','\t','🌲',''];
let total=0,passed=0,first=null;
for(let i=0;i<5000;i++){
 let source='';let length=1+Math.floor(rand()*400);
 for(let j=0;j<length;j++)source+=alphabet[Math.floor(rand()*alphabet.length)];
 const chunks=[];for(let j=0;j<source.length;){const n=1+Math.floor(rand()*20);chunks.push(source.slice(j,j+n));j+=n;if(rand()<.15)chunks.push('');}
 let expected=stock.csvParseRows(source);let actual=Array.from(candidate.csvParseRowsChunks(chunks));total++;
 try {assert.deepEqual(actual,expected);passed++;}catch(e){if(!first)first={source,chunks,expected,actual};}
}
console.log(JSON.stringify({seed:'0x9b827a2a',total,passed,first}));process.exitCode=Number(passed!==total);
