#!/usr/bin/env node
import { readFileSync, writeFileSync } from 'node:fs';
const read = p => readFileSync(new URL(p, import.meta.url), 'utf8');
function render(early,fresh,ratings){
const parse=s=>s.split("\n").filter(l=>l.startsWith("| ")).map(l=>l.split("|").slice(1,-1).map(w=>w.trim()));
const A=parse(early),B=parse(fresh);
const take=(name,n,i)=>{const a=A.filter(r=>r[0]===name&&r.length===n&&/^\d\/\d\/\d$/.test(r[1]))[i];return {name,n:a[1],c:+a[2],d:+a[3],r:+a[4],rc:+a[5],rd:+a[7],ratio:parseFloat(a[8])}};
const scores=[take("JSBSim",9,0),take("Open WebUI",9,0),take("ripgrep",9,0),take("ripgrep",10,0),take("HTTPX",10,0)];
for(const name of ["pytest","Pillow"]){const a=B.find(r=>r[0]===name&&r.length===9);scores.push({name,n:"1/1/1",c:+a[1],d:+a[2],r:+a[3],rc:+a[4],rd:+a[6],ratio:parseFloat(a[8])});}
const names=["JSBSim","Open WebUI","ripgrep","ripgrep repeat","HTTPX repeat","pytest","Pillow"];
const usage=B.filter(a=>a.length===11&&/^\d+$/.test(a[5])).map(a=>{const [f]=a[4].match(/(?<=\()[^)]+/)??[];if(!f)throw Error(a[4]);return {project:f.includes("pytest")?"pytest":"Pillow",arm:(a[0].match(/^\[(\w+)\]/)?.[1]??"R2"),requests:+a[5],missing:+a[6],input:+a[7],cached:+a[8],output:+a[9],minutes:a[10]}});
if (usage.length!==12 || usage.reduce((s,a)=>s+a.input+a.output,0)!==51654716 || usage.reduce((s,a)=>s+a.requests,0)!==405) throw Error("Input parse failed totals");
const ref=[["Route & scope","Retry semantics","Attempt state","Fixture lifetimes","Boundary exit","Report lifecycle","History & terminal","JUnit XML","Lifecycle tests","Acceptance & rollout"],["Implementation map","API & compatibility","True block reads","Global filter grid","Byte equality","Work scheduling","Memory budget","Streaming output","Numerical tests","Acceptance & rollout"]];
const detail=ratings.map((group,i)=>{
 if(group.length!==6)throw Error("Expected six rating sessions");
 const project=["pytest","pillow"][i];
 return ["b01","f01-draft","f01","b02","f02-draft"].map((arm,k)=>{
  const vectors=group.map(block=>block.find(j=>j.run===project+"-"+arm).grades);
  if(vectors.some(v=>v.length!==10||v.some(x=>![0,1,2].includes(x))))throw Error("Invalid rating vector");
  return {label:["C1","D1","R1","C2","D2"][k],vectors,means:vectors[0].map((_,j)=>vectors.reduce((s,v)=>s+v[j],0)/6),scores:vectors.map(v=>v.reduce((a,b)=>a+b,0))};
 });
});
const F=n=>n.toFixed(2), S=n=>(n<0?"−":"+")+F(Math.abs(n));
const esc=s=>String(s).replace(/[&<>"]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
const ink="#17273a", mut="#526477", grid="#dbe4ed", teal="#007f77", violet="#5b52a7", slate="#536779", red="#af3646", blue="#3270a8";
const T=(x,y,s,o={})=>`<text x="${x}" y="${y}" fill="${o.c??ink}" font-size="${o.z??17}" text-anchor="${o.a??"start"}" font-weight="${o.w??400}">${esc(s)}</text>`;
const L=(x,y,x2,y2,c=grid,w=1)=>`<line x1="${x}" y1="${y}" x2="${x2}" y2="${y2}" stroke="${c}" stroke-width="${w}"/>`;
const R=(x,y,w,h,c,r=0)=>`<rect x="${x}" y="${y}" width="${w}" height="${h}" fill="${c}" rx="${r}"/>`;
const C=(x,y,r,c)=>`<circle cx="${x}" cy="${y}" r="${r}" fill="${c}"/>`;
const svg=(title,sub,h,body,notes)=>`<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="${h}" viewBox="0 0 1000 ${h}" role="img" aria-labelledby="title desc"><title id="title">${esc(title)}</title><desc id="desc">${esc(sub+" "+notes.join(" "))}</desc>${R(0,0,1000,h,"#fff")}${R(0,0,1000,7,ink)}<g font-family="DejaVu Sans, Arial, sans-serif">${T(37,39,"STRIKER  /  BENCHMARK REPORT",{c:mut,z:13,w:700})}${T(37,79,title,{z:31,w:700})}${T(37,108,sub,{c:mut,z:16})}${body}${L(37,h-24-notes.length*21,963,h-24-notes.length*21)}${notes.map((n,i)=>T(37,h-23-(notes.length-1-i)*21,n,{z:13,c:mut})).join("")}</g></svg>\n`;
let x=n=>210+n*28, b="";
[[0,slate,"C · Plain control"],[1,violet,"D · Same-plan draft"],[2,teal,"R · Revised draft"]].forEach(([i,c,s])=>{b+=C(218+i*218,145,5,c)+T(230+i*218,151,s,{z:15});});
for(let n=0;n<=20;n+=5)b+=L(x(n),184,x(n),603)+T(x(n),177,n,{a:"middle",z:15,c:mut});
b+=T(842,177,"R − C",{z:15,w:700})+T(926,177,"C/D/R",{z:14,c:mut});
for(const [i,s] of scores.entries()){
 const y=222+i*55;
 b+=T(37,y+5,names[i],{w:700,z:17});
 [s.c,s.d,s.r].forEach((value,k)=>{const yy=y+(k-1)*14;const c=[slate,violet,teal][k];b+=L(x(0),yy,x(value),yy,c,2)+C(x(value),yy,4,c)+T(x(value)+10,yy+4,F(value),{z:12,c});});
 b+=T(842,y+5,S(s.rc),{z:17,w:700,c:s.rc<0?red:teal})+T(926,y+5,s.n,{z:14,c:mut});
 if(i===2||i===4)b+=L(37,y+27,961,y+27,grid,2);
}
const p1=svg("Plan quality across six repositories","Scores out of 20 · three separate series, shown in chronological order",675,b,["Rows 1–3: original series. Rows 4–5: 1,200 s request-timeout follow-up. Rows 6–7: first fresh CLI triplets.","C/D/R counts are texts, not reviewers. HTTPX had no original revision. Interrupted CLI revisions were not scored."]);
b="";
for(let i=0;i<2;i++){
const ox=37+i*476; const d=detail[i]; b+=T(ox,154,["pytest · retry architecture","Pillow · tiled TIFF resizing"][i],{w:700,z:20});
d.forEach((v,k)=>{b+=T(ox+188+k*50,187,v.label,{a:"middle",z:13,w:700});});
for(let j=0;j<10;j++){const y=200+j*31;const core=j>=2&&j<=7;b+=T(ox,y+19,`${j+1}. ${ref[i][j]}`,{z:13,c:core?ink:mut,w:core?700:400});d.forEach((v,k)=>{const val=v.means[j];const shade=val>=1.75?"#b6e4dc":val>=1.25?"#d2ede8":val>=0.75?"#e8f4f2":"#f2e8eb";b+=R(ox+165+k*50,y,46,26,shade,2)+T(ox+188+k*50,y+18,F(val),{a:"middle",z:12});});}
d.forEach((v,k)=>{const all=v.means.reduce((a,z)=>a+z,0);const core=v.means.slice(2,8).reduce((a,z)=>a+z,0);b+=T(ox+188+k*50,534,F(all),{a:"middle",z:13,w:700})+T(ox+188+k*50,558,F(core),{a:"middle",z:13,c:teal,w:700});});
b+=T(ox,534,"Total / 20",{w:700,z:14})+T(ox,558,"Core / 12",{w:700,z:14,c:teal});
}
const p2=svg("Which engineering criteria improved?","Mean score per criterion out of 2 · six blinded rating sessions per project",635,b,["Bold criteria 3–8 form the engineering core. C1/C2: independent plans; D1/D2: initial drafts; R1: revised D1.","R2 is absent for both projects. Labels are shortened; see the linked scoring rubrics for the full definitions."]);
b="";
for(let i=0;i<2;i++){
 const ox=37+i*476, ys=detail[i]; const sx=n=>ox+101+(n-7)*24;
 b+=T(ox,152,["pytest","Pillow"][i],{w:700,z:21});
 for(let k=8;k<=18;k+=2)b+=L(sx(k),175,sx(k),412)+T(sx(k),431,k,{a:"middle",z:13,c:mut});
 ys.forEach((v,j)=>{const y=201+j*45;b+=T(ox,y+4,v.label,{w:700,z:15});const grouped={};for(const n of v.scores)grouped[n]=(grouped[n]??0)+1;for(const [n,k] of Object.entries(grouped))for(let m=0;m<k;m++)b+=C(sx(+n),y+(m-(k-1)/2)*5.7,2.4,v.label[0]==="R"?teal:slate);const mx=sx(v.scores.reduce((a,d)=>a+d,0)/6);b+=L(mx,y-17,mx,y+17,v.label[0]==="R"?teal:violet,1.8);b+=T(ox+383,y+5,F(v.scores.reduce((a,d)=>a+d,0)/6),{z:14,w:700});});
}
const p3=svg("How much did reviewers agree?","Fresh CLI study · each dot is one reviewer’s total on the same saved text",515,b,["Dots at identical scores are stacked. Vertical marks and right-hand labels show means. Axis displays 8–18 of 20.","These are repeat ratings of the same text, not independent model runs or a confidence interval."]);
b="";
[[slate,"Uncached input"],[blue,"Cached input"],[teal,"Output"]].forEach(([c,s],i)=>{b+=R(193+175*i,142,13,13,c)+T(213+175*i,154,s,{z:15});});
const xx=n=>147+n*31.4;b+=T(671,186,"Total tokens",{z:13,w:700})+T(779,186,"Minutes",{z:13,w:700})+T(870,186,"Calls",{z:13,w:700});
for(const n of [0,4,8,12,16]) b+=L(xx(n),195,xx(n),570)+T(xx(n),186,n+"M",{z:13,a:"middle",c:mut});
usage.forEach((a,i)=>{const y=219+i*28+(i>=6?14:0);const total=a.input+a.output;const c=a.arm==="R2"?red:ink;
 b+=T(37,y+4,a.arm,{z:14,c,w:700})+T(72,y+4,a.project,{z:13,c:mut});
 let pos=0;[[a.input-a.cached,slate],[a.cached,blue],[a.output,teal]].forEach(([n,sc])=>{if(n)b+=R(xx(pos/1e6),y-6,n/1e6*31.4,12,sc);pos+=n;});
 b+=T(671,y+4,total?F(total/1e6)+"M"+(a.missing?"*":""):"unknown",{z:14,c})+T(779,y+4,a.minutes,{z:14,c})+T(870,y+4,a.requests+(a.missing?` (${a.missing} missing)`:""),{z:14,c});
 if(i===5)b+=L(37,y+22,963,y+22,grid,2);
});
const p4=svg("Token and time cost by phase","Recorded provider tokens · draft and revision are shown separately",665,b,["A full reviewed answer costs D + R. First-triplet ratio vs C1: pytest 2.33×; Pillow 10.18×; pooled 4.86×.","Cache reads are part of input, not billing. * partial usage. Both R2 attempts stopped; reported time is a lower bound."]);
return {"quality.svg":p1,"criteria.svg":p2,"ratings.svg":p3,"cost.svg":p4,
"series.csv":"series,project,control_texts,draft_texts,revision_texts,control_score,draft_score,revision_score,revision_minus_control,revision_minus_draft,token_ratio\n"+scores.map((a,i)=>[[ "original","extended-timeout","fresh-cli"][i<3?0:i<5?1:2],a.name,...a.n.split("/"),a.c,a.d,a.r,a.rc,a.rd,a.ratio].join(",")).join("\n")+"\n",
"usage.csv":"project,arm,requests,missing_usage,input_including_cache,cached_input,output,minutes,status\n"+usage.map(a=>[a.project,a.arm,a.requests,a.missing,a.input||"",a.cached||"",a.output||"",a.minutes.replace(/^≥/,">="),a.arm==="R2"?"interrupted":a.arm==="R1"?(a.project==="pytest"?"final_file_strict_check_failed":"strict_check_passed"):"completed"].join(",")).join("\n")+"\n"};
}
const files = render(read('../draft-first/tables.md'), read('../transfer/tables.md'), ['pytest','pillow'].map(p => JSON.parse(read('../transfer/ratings/'+p+'-transfer.json'))));
for (const [file, contents] of Object.entries(files)) writeFileSync(new URL(file, import.meta.url), contents);
