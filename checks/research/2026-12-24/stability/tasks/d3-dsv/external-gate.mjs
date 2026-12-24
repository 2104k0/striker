import assert from 'node:assert/strict';
import {pathToFileURL} from 'node:url';
import {resolve} from 'node:path';
const stock=await import(pathToFileURL(resolve(process.argv[2],'src/index.js')));
const stockOnly=process.argv[3]==='--stock-fixtures';
const candidate=stockOnly?stock:await import(pathToFileURL(resolve(process.argv[3],'src/index.js')));
const cases=[];
function* partitions(s){
 if(!s.length){yield [];yield [''];return;}
 for(let flags=0;flags<(1<<(s.length-1));flags++){
  const chunks=[];let start=0;
  for(let i=1;i<s.length;i++) if(flags&(1<<(i-1))){chunks.push(s.slice(start,i));start=i;}
  chunks.push(s.slice(start));yield chunks;
 }
}
const alphabet=['a',',','"','\r','\n'];let strings=[''];
for(let n=1,level=[''];n<=4;n++){level=level.flatMap(p=>alphabet.map(c=>p+c));strings.push(...level);}
strings.push('a,\r\n','"a,b",c','"a""b"','"a\nb"','"a\r\nb"','"a"b,c','"a""','a,"b','"\n','a,\n','\ufeffa,b','🌲,ø','\r\n\r\n','a,,','a\n\r');
for(const s of strings)for(const parts of partitions(s))cases.push(parts);
let seed=29241; const rand=()=>((seed=(Math.imul(seed,1664525)+1013904223)>>>0)/2**32);
const random=[];for(let i=0;i<200;i++){let s='';for(let j=0;j<90;j++)s+=alphabet[Math.floor(rand()*alphabet.length)];const chunks=[];for(let j=0;j<s.length;){const n=1+Math.floor(rand()*8);chunks.push(s.slice(j,j+n));j+=n;if(rand()<.2)chunks.push('');}random.push(chunks);}
if(stockOnly){for(const parts of [...cases,...random])assert(Array.isArray(stock.csvParseRows(parts.join(''))));console.log('STOCK_ORACLE_OK',cases.length+random.length);process.exit(0)}
let pass=0,total=0;
function check(name,fn){total++;try{fn();console.log('PASS',name);pass++;}catch(e){console.log('FAIL',name,String(e).slice(0,350));}}
function diff(name,cs,parse,stream){let p=0;const examples=[];for(const c of cs){try{assert.deepEqual(Array.from(stream(c)),parse(c.join('')));p++;}catch(e){if(examples.length<3)examples.push([c,String(e).slice(0,100)]);}}total++;if(p===cs.length)pass++;console.log(p===cs.length?'PASS':'FAIL',name,p+'/'+cs.length,JSON.stringify(examples));}
check('public exports',()=>{assert.equal(typeof candidate.csvParseRowsChunks,'function');assert.equal(typeof candidate.tsvParseRowsChunks,'function');assert.equal(typeof candidate.dsvFormat('|').parseRowsChunks,'function')});
diff('all small partitions',cases,stock.csvParseRows,candidate.csvParseRowsChunks);
diff('deterministic random partitions',random,stock.csvParseRows,candidate.csvParseRowsChunks);
diff('empty chunks at boundaries',cases.map(c=>['',...c.flatMap(x=>[x,''])]),stock.csvParseRows,candidate.csvParseRowsChunks);
diff('TSV separator',cases.map(c=>c.map(x=>x.replaceAll(',','\t'))),stock.tsvParseRows,candidate.tsvParseRowsChunks);
diff('custom separator',cases.map(c=>c.map(x=>x.replaceAll(',','|'))),stock.dsvFormat('|').parseRows,candidate.dsvFormat('|').parseRowsChunks);
check('callback values and raw indices',()=>{const parts=['a,b\n','c,d\n','e,f\n','g,h\n','i,j\n','k,l'];const a=[],b=[];const cb=log=>(row,i)=>{log.push([row,i]);return [null,undefined,false,0,'',row][i];};assert.deepEqual(Array.from(candidate.csvParseRowsChunks(parts,cb(a))),stock.csvParseRows(parts.join(''),cb(b)));assert.deepEqual(a,b);});
function input(values,errAt=-1){let pulls=0,returns=0;const err=new Error('input sentinel');const iterable={[Symbol.iterator](){return {next(){const i=pulls++;if(i===errAt)throw err;return i<values.length?{value:values[i]}:{done:true}},return(){returns++;return {done:true}}}}};return {iterable,err,get pulls(){return pulls},get returns(){return returns}};}
check('lazy first row and early closure',()=>{const t=input(['a\nb\nc','d\ne']);let calls=0;const it=candidate.csvParseRowsChunks(t.iterable,(r)=>{calls++;return r});assert.equal(t.pulls,0);assert.equal(calls,0);assert.deepEqual(it.next(),{value:['a'],done:false});assert.equal(t.pulls,1);assert.equal(calls,1);it.return();assert.equal(t.returns,1);assert.equal(t.pulls,1)});
check('consumer break closes source',()=>{const t=input(['a\nb\nc','d\ne']);for(const r of candidate.csvParseRowsChunks(t.iterable)){assert.deepEqual(r,['a']);break;}assert.equal(t.returns,1);assert.equal(t.pulls,1)});
check('callback exception closes source and propagates',()=>{const t=input(['a\nb\nc','unused']);const err=new Error('callback sentinel');assert.throws(()=>Array.from(candidate.csvParseRowsChunks(t.iterable,()=>{throw err})),e=>e===err);assert.equal(t.returns,1);assert.equal(t.pulls,1)});
check('input exception closes source and propagates',()=>{const t=input(['a,b'],1);assert.throws(()=>Array.from(candidate.csvParseRowsChunks(t.iterable)),e=>e===t.err);assert.equal(t.returns,1)});
check('many records streamed with bounded pull count',()=>{let pulls=0,closed=0;function* gen(){try{for(let i=0;i<10000;i++){pulls++;yield `${i},v\n`;}}finally{closed++}}const seen=[];for(const row of candidate.csvParseRowsChunks(gen())){seen.push(row);if(seen.length===10)break}assert.deepEqual(seen,Array.from({length:10},(_,i)=>[String(i),'v']));assert(pulls<=12);assert.equal(closed,1)});
check('wide field split across chunks',()=>{const chunks=Array(100000).fill('a');assert.deepEqual(Array.from(candidate.csvParseRowsChunks(chunks)),[['a'.repeat(chunks.length)]])});
check('legacy parse/format remain unchanged',()=>{for(const text of ['a,b\n1,2','x,y\r\n3,4','a,b\n"c,d",e']){assert.deepEqual(candidate.csvParse(text),stock.csvParse(text));assert.deepEqual(candidate.csvParseRows(text),stock.csvParseRows(text));assert.equal(candidate.csvFormat(candidate.csvParse(text)),stock.csvFormat(stock.csvParse(text)));}});
console.log(`TOTAL ${pass}/${total}`);process.exitCode=Number(pass!==total);
