import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';

const repo = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const script = path.join(repo, 'install', 'striker-install.mjs');
function setup(t) {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), 'striker test '));
  t.after(() => fs.rmSync(root, { recursive: true, force: true }));
  const home = path.join(root, 'home space'), project = path.join(root, 'project space');
  fs.mkdirSync(home); fs.mkdirSync(project);
  return { root, home, project };
}
function run(home, cwd, ...args) {
  return spawnSync(process.execPath, [script, ...args], { cwd, encoding: 'utf8', env: { ...process.env, HOME: home, USERPROFILE: home, XDG_CONFIG_HOME: path.join(home, 'xdg cfg') } });
}
function skill(home) { return path.join(home, '.agents', 'skills', 'striker'); }
function sameTree(a, b) {
  const files = p => fs.readdirSync(p, { withFileTypes: true }).flatMap(e => e.isDirectory() ? [[e.name, 'dir'], ...files(path.join(p, e.name)).map(([n,v])=>[`${e.name}/${n}`,v])] : [[e.name, fs.readFileSync(path.join(p,e.name))]]);
  const aa = files(a), bb = files(b);
  return aa.length === bb.length && aa.every(([n,v],i) => n === bb[i][0] && (Buffer.isBuffer(v) ? v.equals(bb[i][1]) : v === bb[i][1]));
}

test('fresh global install and idempotent rerun', t => {
  const { home, project } = setup(t), first = run(home, project);
  assert.equal(first.status, 0, first.stderr); assert.ok(sameTree(path.join(repo,'striker'), skill(home)));
  const cmd = path.join(home,'xdg cfg','opencode','commands','striker.md');
  assert.match(fs.readFileSync(cmd,'utf8'), /\$ARGUMENTS/);
  const second = run(home, project); assert.equal(second.status, 0, second.stderr);
  assert.equal(fs.readdirSync(path.join(home,'.agents','skills')).filter(x=>x.startsWith('.striker-stage')).length, 0);
});

test('modified recognized copy is backed up before update', t => {
  const { home, project } = setup(t); assert.equal(run(home, project).status, 0);
  const old = path.join(skill(home),'SKILL.md'); fs.appendFileSync(old,'\nlocal edit\n');
  const result = run(home, project); assert.equal(result.status,0,result.stderr);
  assert.ok(!fs.readFileSync(old,'utf8').includes('local edit'));
  const backupBase = path.join(home,'.striker-installer','backups');
  const backups = fs.readdirSync(backupBase); assert.equal(backups.length,1);
  assert.ok(fs.readFileSync(path.join(backupBase,backups[0],'0-striker','SKILL.md'),'utf8').includes('local edit'));
});

test('unrelated skill or command collision fails without touching either', t => {
  const { home, project } = setup(t), skillDir=skill(home), cmd=path.join(home,'xdg cfg','opencode','commands','striker.md');
  fs.mkdirSync(skillDir,{recursive:true}); fs.writeFileSync(path.join(skillDir,'notes.txt'),'keep');
  const r=run(home,project); assert.notEqual(r.status,0); assert.equal(fs.readFileSync(path.join(skillDir,'notes.txt'),'utf8'),'keep');
  fs.rmSync(skillDir,{recursive:true}); fs.mkdirSync(path.dirname(cmd),{recursive:true}); fs.writeFileSync(cmd,'unrelated');
  const c=run(home,project); assert.notEqual(c.status,0); assert.equal(fs.existsSync(skillDir),false); assert.equal(fs.readFileSync(cmd,'utf8'),'unrelated');
});

test('project install and custom skills root with spaces', t => {
  const { home, project } = setup(t), p=run(home,project,'--project'); assert.equal(p.status,0,p.stderr);
  assert.ok(sameTree(path.join(repo,'striker'),path.join(project,'.agents','skills','striker')));
  assert.ok(fs.existsSync(path.join(project,'.opencode','commands','striker.md')));
  const custom=path.join(project,'custom skills'); const c=run(home,project,'--skills-dir',custom);
  assert.equal(c.status,0,c.stderr); assert.ok(sameTree(path.join(repo,'striker'),path.join(custom,'striker')));
  assert.equal(fs.existsSync(path.join(custom,'.opencode')),false);
});

test('symlink target is rejected without following or replacing it', t => {
  const { home, project, root } = setup(t), outside=path.join(root,'outside'); fs.mkdirSync(outside); fs.writeFileSync(path.join(outside,'keep'),'safe');
  fs.mkdirSync(path.join(home,'.agents','skills'),{recursive:true});
  fs.symlinkSync(outside, skill(home), 'dir');
  const r=run(home,project,'--no-opencode-command'); assert.notEqual(r.status,0);
  assert.equal(fs.readFileSync(path.join(outside,'keep'),'utf8'),'safe');
  assert.equal(fs.lstatSync(skill(home)).isSymbolicLink(),true);
});

test('help is available', () => { const r=spawnSync(process.execPath,[script,'--help'],{encoding:'utf8'}); assert.equal(r.status,0); assert.match(r.stdout,/--project/); });


test('same name alone is not ownership; explicit adoption backs up the old tree', t => {
  const {home,project}=setup(t), dest=skill(home); fs.mkdirSync(dest,{recursive:true});
  fs.writeFileSync(path.join(dest,'SKILL.md'),'---\nname: striker\n---\nmy custom data');
  assert.notEqual(run(home,project).status,0); assert.match(fs.readFileSync(path.join(dest,'SKILL.md'),'utf8'),/custom data/);
  const r=run(home,project,'--adopt-existing'); assert.equal(r.status,0,r.stderr);
  const base=path.join(home,'.striker-installer','backups'); assert.match(fs.readFileSync(path.join(base,fs.readdirSync(base)[0],'0-striker','SKILL.md'),'utf8'),/custom data/);
});
test('same phrase command is not ownership', t => {
  const {home,project}=setup(t), dest=path.join(home,'xdg cfg','opencode','commands','striker.md');
  fs.mkdirSync(path.dirname(dest),{recursive:true}); fs.writeFileSync(dest,'Load the skill with ID `striker` $ARGUMENTS my data');
  const r=run(home,project); assert.notEqual(r.status,0); assert.match(fs.readFileSync(dest,'utf8'),/my data/); assert.ok(!fs.existsSync(skill(home)));
});
test('project no-command and distinct shadow warnings', t=>{
  const {home,project}=setup(t); assert.equal(run(home,project,'--no-opencode-command').status,0);
  const other=path.join(home,'.claude','skills','striker'); fs.mkdirSync(other,{recursive:true});
  const r=run(home,project,'--project','--no-opencode-command'); assert.equal(r.status,0,r.stderr); assert.ok(!fs.existsSync(path.join(project,'.opencode')));
  assert.equal(r.stderr.split('another Striker candidate').length-1,2);
});
for(const mode of ['corrupt','missing','extra','linked-command']) test(`payload ${mode} rejected before writes`, t=>{
  const {home,project,root}=setup(t), copy=path.join(root,'payload'); fs.mkdirSync(copy); fs.cpSync(path.join(repo,'striker'),path.join(copy,'striker'),{recursive:true}); fs.cpSync(path.join(repo,'install'),path.join(copy,'install'),{recursive:true});
  const skillFile=path.join(copy,'striker','SKILL.md'), cmd=path.join(copy,'install','opencode-striker.md');
  if(mode==='corrupt') fs.appendFileSync(skillFile,'corrupt');
  if(mode==='missing') fs.unlinkSync(skillFile);
  if(mode==='extra') fs.writeFileSync(path.join(copy,'striker','extra'),'extra');
  if(mode==='linked-command'){const original=cmd+'.original'; fs.renameSync(cmd,original); fs.symlinkSync(original,cmd,'file');}
  const r=spawnSync(process.execPath,[path.join(copy,'install','striker-install.mjs')],{cwd:project,encoding:'utf8',env:{...process.env,HOME:home,USERPROFILE:home,XDG_CONFIG_HOME:path.join(home,'xdg cfg')}});
  assert.notEqual(r.status,0); assert.deepEqual(fs.readdirSync(home),[]);
});
function injected(home,project,root,body){ const hook=path.join(root,'hook.mjs'); fs.writeFileSync(hook,`import fs from 'node:fs'; import path from 'node:path'; ${body}`); return spawnSync(process.execPath,['--import',hook,script],{cwd:project,encoding:'utf8',env:{...process.env,HOME:home,USERPROFILE:home,XDG_CONFIG_HOME:path.join(home,'xdg cfg')}}); }
test('copy failure cleans the tracked stage', t=>{
 const {home,project,root}=setup(t); const r=injected(home,project,root,`const original=fs.copyFileSync; let n=0; fs.copyFileSync=(...a)=>{if(++n===2)throw Error('injected copy failure');return original(...a)};`);
 assert.notEqual(r.status,0); assert.match(r.stderr,/injected copy/); assert.deepEqual(fs.readdirSync(path.dirname(skill(home))),[]);
});
test('second-target post-activation failure restores original skill and command', t=>{
 const {home,project,root}=setup(t); assert.equal(run(home,project).status,0);
 const sf=path.join(skill(home),'SKILL.md'), cmd=path.join(home,'xdg cfg','opencode','commands','striker.md'); fs.appendFileSync(sf,'\nlocal skill'); fs.appendFileSync(cmd,'\nlocal command');
 const r=injected(home,project,root,`const original=fs.renameSync;const read=fs.readFileSync;let fault=false;fs.renameSync=(a,b)=>{const v=original(a,b);if(path.basename(a)==='stage'&&path.basename(b)==='striker.md')fault=true;return v};fs.readFileSync=(a,...rest)=>{if(fault&&path.basename(String(a))==='striker.md'){fault=false;throw Error('injected post-activation read failure');}return read(a,...rest)};`);
 assert.notEqual(r.status,0); assert.match(r.stderr,/injected post-activation/); assert.match(fs.readFileSync(sf,'utf8'),/local skill/); assert.match(fs.readFileSync(cmd,'utf8'),/local command/);
 assert.ok(!fs.readdirSync(path.dirname(skill(home))).some(n=>n.startsWith('.striker-install-')));
});

test('cross-device project update and backup', t=>{
  const {home,project}=setup(t); const other='/dev/shm';
  if(!fs.existsSync(other)||fs.statSync(other).dev===fs.statSync(home).dev) return t.skip('No second mounted filesystem');
  let external; try {external=fs.mkdtempSync(path.join(other,'striker-test-'));} catch {return t.skip('Second mounted filesystem not writable');}
  t.after(()=>fs.rmSync(external,{recursive:true,force:true}));
  let r=run(home,external,'--project'); assert.equal(r.status,0,r.stderr);
  const f=path.join(external,'.agents','skills','striker','SKILL.md'); fs.appendFileSync(f,'\nlocal cross-device edit');
  r=run(home,external,'--project'); assert.equal(r.status,0,r.stderr); assert.ok(!fs.readFileSync(f,'utf8').includes('local cross-device edit'));
  const base=path.join(home,'.striker-installer','backups'); assert.match(fs.readFileSync(path.join(base,fs.readdirSync(base)[0],'0-striker','SKILL.md'),'utf8'),/local cross-device edit/);
});


test('stale command receipt does not authorize replacing an unrelated command', t=>{
 const {home,project}=setup(t); assert.equal(run(home,project).status,0);
 const cmd=path.join(home,'xdg cfg','opencode','commands','striker.md'); fs.writeFileSync(cmd,'unrelated replacement');
 const sf=path.join(skill(home),'SKILL.md'); fs.appendFileSync(sf,'\nkeep skill edit');
 const r=run(home,project); assert.notEqual(r.status,0); assert.equal(fs.readFileSync(cmd,'utf8'),'unrelated replacement'); assert.match(fs.readFileSync(sf,'utf8'),/keep skill edit/);
});


test('stale skill receipt does not authorize replacing a different logical skill', t=>{
 const {home,project}=setup(t); assert.equal(run(home,project).status,0);
 const sf=path.join(skill(home),'SKILL.md'); fs.writeFileSync(sf,'---\nname: unrelated\n---\nname: striker\nmy custom data');
 const result=run(home,project); assert.notEqual(result.status,0); assert.match(fs.readFileSync(sf,'utf8'),/my custom data/);
});
