#!/usr/bin/env node
import fs from 'node:fs';
import path from 'node:path';
import os from 'node:os';
import crypto from 'node:crypto';
import { fileURLToPath } from 'node:url';

const here = path.dirname(fileURLToPath(import.meta.url));
const root = path.dirname(here), source = path.join(root, 'striker');
const commandSource = path.join(here, 'opencode-striker.md');
const hash = data => crypto.createHash('sha256').update(data).digest('hex');
const help = `Striker installer (Node.js 18+, no network or elevated permissions)\n\nUsage: striker-install [--project | --skills-dir <dir>] [--no-opencode-command] [--adopt-existing]\nDefault: install ~/.agents/skills/striker and the OpenCode command.\n--project                 install in current directory (.agents and .opencode)\n--skills-dir <dir>        install only the skill into an Agent Skills root\n--no-opencode-command     install only the skill\n--adopt-existing          explicitly adopt a different existing skill (backup first)\n-h, --help                show help\n`;
function parse(argv) {
  let project = false, skillsDir, noCommand = false, adopt = false;
  for (let i=0; i<argv.length; i++) {
    const a=argv[i];
    if (a==='-h'||a==='--help') return {help:true};
    if (a==='--project') project=true;
    else if (a==='--no-opencode-command') noCommand=true;
    else if (a==='--adopt-existing') adopt=true;
    else if (a==='--skills-dir') { if (!argv[i+1] || argv[i+1].startsWith('--')) throw Error('--skills-dir needs a path'); skillsDir=argv[++i]; }
    else throw Error(`Unknown option: ${a}`);
  }
  if (project && skillsDir) throw Error('Choose either --project or --skills-dir.');
  return {project,skillsDir,noCommand,adopt};
}
function exists(p) { try { fs.lstatSync(p); return true; } catch(e) { if(e.code==='ENOENT') return false; throw e; } }
function safePath(p) {
  const abs=path.resolve(p), base=path.parse(abs).root; let cur=base;
  for(const part of abs.slice(base.length).split(path.sep).filter(Boolean)) {
    cur=path.join(cur,part); if(!exists(cur)) continue;
    const st=fs.lstatSync(cur);
    if(st.isSymbolicLink()) throw Error(`Refusing symlink path component: ${cur}`);
    if(cur!==abs&&!st.isDirectory()) throw Error(`Not a directory: ${cur}`);
  }
}
// Inventory includes directories, not only file bytes. Never follows symlinks.
function inventory(p) {
  safePath(p); const entries=Object.create(null);
  function walk(full,rel) {
    const st=fs.lstatSync(full);
    if(st.isSymbolicLink()||(!st.isFile()&&!st.isDirectory())) throw Error(`Unexpected symlink or special file: ${full}`);
    if(st.isFile()) entries[rel]=hash(fs.readFileSync(full));
    else { entries[rel]='dir'; for(const name of fs.readdirSync(full).sort()) walk(path.join(full,name),rel?`${rel}/${name}`:name); }
  }
  walk(p,''); return entries;
}
function equal(a,b) { return Object.keys(a).length===Object.keys(b).length&&Object.keys(a).every(k=>Object.hasOwn(b,k)&&a[k]===b[k]); }
function verify(p,expected) { if(!equal(inventory(p),expected)) throw Error(`File inventory or hash mismatch: ${p}`); }
function payload() {
  const manifestPath=path.join(here,'payload-manifest.json'); safePath(manifestPath);
  if(!fs.lstatSync(manifestPath).isFile()) throw Error('Invalid payload manifest.');
  const manifest=JSON.parse(fs.readFileSync(manifestPath,'utf8'));
  if(manifest.version!==1||!manifest.files || Object.keys(manifest.files).length===0) throw Error('Invalid payload manifest.');
  const expectedSkill=Object.assign(Object.create(null),{'':'dir'}), expectedCommand=Object.create(null);
  for(const [rel,digest] of Object.entries(manifest.files)) {
    if(!/^[a-f0-9]{64}$/.test(digest)) throw Error('Invalid payload hash.');
    if(rel==='install/opencode-striker.md') { expectedCommand['']=digest; continue; }
    if(!rel.startsWith('striker/') || rel.split('/').some(s=>!s||s==='.'||s==='..')) throw Error(`Invalid payload path: ${rel}`);
    const parts=rel.slice(8).split('/'); expectedSkill[parts.join('/')]=digest;
    while(parts.length>1) { parts.pop(); expectedSkill[parts.join('/')]??='dir'; }
  }
  if(!expectedSkill['SKILL.md']||!expectedCommand['']) throw Error('Incomplete payload manifest.');
  verify(source,expectedSkill); verify(commandSource,expectedCommand);
  return {expectedSkill,expectedCommand};
}
function mkdirSafe(p) { safePath(p); fs.mkdirSync(p,{recursive:true}); }
function copy(src,dst) {
  const st=fs.lstatSync(src);
  if(st.isSymbolicLink()||(!st.isFile()&&!st.isDirectory())) throw Error(`Unsafe source: ${src}`);
  if(st.isFile()) { fs.copyFileSync(src,dst,fs.constants.COPYFILE_EXCL); fs.chmodSync(dst,st.mode&0o777); }
  else { fs.mkdirSync(dst); for(const name of fs.readdirSync(src)) copy(path.join(src,name),path.join(dst,name)); }
}
function inside(child,parent) { const relative=path.relative(parent,child); return !relative||(!relative.startsWith(`..${path.sep}`)&&relative!=='..'&&!path.isAbsolute(relative)); }
function skillRoots(home,cwd,config) {
  const roots=new Set([path.join(home,'.agents','skills'),path.join(config,'opencode','skills'),path.join(home,'.claude','skills')]);
  for(let dir=cwd;;dir=path.dirname(dir)) {
    for(const prefix of ['.agents','.opencode','.claude']) roots.add(path.join(dir,prefix,'skills'));
    if(dir===path.dirname(dir)) break;
  }
  if(process.env.OPENCODE_CONFIG_DIR) roots.add(path.resolve(process.env.OPENCODE_CONFIG_DIR,'skills'));
  return [...roots];
}
function commandRoots(home,cwd,config) {
  const roots=new Set([path.join(config,'opencode','commands'),path.join(config,'opencode','command'),path.join(home,'.opencode','commands'),path.join(home,'.opencode','command')]);
  for(let dir=cwd;;dir=path.dirname(dir)) {
    roots.add(path.join(dir,'.opencode','commands')); roots.add(path.join(dir,'.opencode','command'));
    if(dir===path.dirname(dir)) break;
  }
  if(process.env.OPENCODE_CONFIG_DIR) for(const name of ['commands','command']) roots.add(path.resolve(process.env.OPENCODE_CONFIG_DIR,name));
  return [...roots];
}
function warnShadows(skillDest,commandDest,skills,commands) {
  const paths=new Set([...skills.map(p=>path.join(p,'striker')),...commands.map(p=>path.join(p,'striker.md'))]);
  for(const p of paths) if(p!==skillDest&&p!==commandDest) {
    try { if(exists(p)) console.warn(`Warning: another Striker candidate may shadow this install: ${p}`); }
    catch(e) { console.warn(`Warning: could not check shadow candidate ${p}: ${e.message}`); }
  }
}
function receipt(target,base) {
  const bytes=Buffer.from(JSON.stringify({version:1,installer:'striker-skill-installer',kind:target.kind,path:target.dest})+'\n');
  const dest=path.join(base,'receipts',`${hash(target.dest)}.json`);
  return {kind:'receipt',dest,bytes,expected:{'':hash(bytes)}};
}
function preflight(targets,base,adopt) {
  const receipts=[];
  for(const t of targets) {
    safePath(t.dest); const r=receipt(t,base); safePath(r.dest);
    const managed=exists(r.dest); if(managed) verify(r.dest,r.expected);
    if(exists(t.dest)) {
      t.old=inventory(t.dest);
      if(!equal(t.old,t.expected)) {
        // A stale receipt must not authorize replacing an unrelated skill that later took this path.
        const skillEntry=path.join(t.dest,'SKILL.md');
        const frontmatter=t.kind==='skill'&&t.old['']==='dir'&&exists(skillEntry)&&fs.lstatSync(skillEntry).isFile()?fs.readFileSync(skillEntry,'utf8').match(/^---\r?\n([\s\S]*?)\r?\n---(?:\r?\n|$)/):null;
        const validSkill=!!frontmatter&&/^name:[ \t]*(?:striker|"striker"|'striker')[ \t]*$/m.test(frontmatter[1]);
        const owned=managed&&(t.kind==='skill'?validSkill:(t.old['']!=='dir'&&fs.readFileSync(t.dest,'utf8').split(/\r?\n/).includes('<!-- striker-skill-installer: managed command -->')));
        if(!owned&&!(adopt&&t.kind==='skill'&&t.old['']==='dir')) throw Error(`Unmanaged ${t.kind} collision at ${t.dest}; refusing to overwrite it.${t.kind==='skill'?' Use --adopt-existing only if you intend to replace it.':''}`);
      }
    }
    if(!managed) receipts.push(r);
  }
  return [...targets,...receipts];
}
function install({skillDest,commandDest,adopt,home,cwd,config}) {
  // The committed manifest is verified before any filesystem mutation.
  const {expectedSkill,expectedCommand}=payload();
  const targets=[{kind:'skill',dest:path.resolve(skillDest),src:source,expected:expectedSkill}];
  if(commandDest) targets.push({kind:'command',dest:path.resolve(commandDest),src:commandSource,expected:expectedCommand});
  const base=path.join(home,'.striker-installer');
  const skills=skillRoots(home,cwd,config), commands=commandRoots(home,cwd,config);
  for(const dir of [...skills,...commands,path.dirname(skillDest)]) if(inside(base,dir)||inside(dir,base)) throw Error(`Installer metadata overlaps discovery root: ${dir}`);
  for(const t of targets) if(inside(t.dest,base)||inside(base,t.dest)||inside(t.dest,source)||inside(source,t.dest)||inside(t.dest,here)||inside(here,t.dest)) throw Error(`Unsafe overlapping destination: ${t.dest}`);
  const all=preflight(targets,base,adopt);
  const changes=all.filter(t=>!t.old||!equal(t.old,t.expected));
  let backupRoot;
  try {
    // Stage under each destination's parent for same-filesystem activation.
    for(const t of changes) {
      mkdirSafe(path.dirname(t.dest)); t.work=fs.mkdtempSync(path.join(path.dirname(t.dest),'.striker-install-'));
      t.stage=path.join(t.work,'stage'); t.rollback=path.join(t.work,'old');
      if(t.bytes) fs.writeFileSync(t.stage,t.bytes,{flag:'wx'}); else copy(t.src,t.stage);
      verify(t.stage,t.expected);
    }
    // Backups are COPY + verify, outside discovery roots, including different volumes.
    const old=changes.filter(t=>t.old);
    if(old.length) {
      const backups=path.join(base,'backups'); mkdirSafe(backups); backupRoot=fs.mkdtempSync(path.join(backups,'update-'));
      for(const [i,t] of old.entries()) { const backup=path.join(backupRoot,`${i}-${path.basename(t.dest)}`); copy(t.dest,backup); verify(backup,t.old); }
    }
    for(const t of changes) {
      safePath(t.dest);
      if(t.old) { verify(t.dest,t.old); fs.renameSync(t.dest,t.rollback); t.moved=true; }
      else if(exists(t.dest)) throw Error(`Destination appeared during install: ${t.dest}`);
      if(exists(t.dest)) throw Error(`Destination changed during activation: ${t.dest}`);
      fs.renameSync(t.stage,t.dest); t.activated=true;
      verify(t.dest,t.expected);
    }
    // Final validation of every committed tree is inside the rollback boundary.
    for(const t of all) verify(t.dest,t.expected);
  } catch(e) {
    const notes=[];
    for(const t of changes.slice().reverse()) {
      if(!t.work) continue;
      try {
        if(t.activated&&exists(t.dest)) {
          // Never remove unexpected concurrent content; leave it and preserve old.
          verify(t.dest,t.expected); fs.renameSync(t.dest,t.stage);
        }
        if(t.moved) { if(exists(t.dest)) throw Error(`Destination occupied: ${t.dest}`); fs.renameSync(t.rollback,t.dest); }
        fs.rmSync(t.work,{recursive:true,force:true});
      } catch(rollbackError) { notes.push(`Retained recovery files at ${t.work}: ${rollbackError.message}`); }
    }
    if(backupRoot) notes.push(`Backup files retained at ${backupRoot}`);
    throw Error([e.message,...notes].join('\n'));
  }
  for(const t of changes) if(t.work) { try { fs.rmSync(t.work,{recursive:true,force:true}); } catch(e) { console.warn(`Installed; cleanup needed at ${t.work}: ${e.message}`); } }
  for(const t of targets) console.log(`Installed/verified ${t.dest}`);
  if(backupRoot) console.log(`Previous data preserved at ${backupRoot}`);
  warnShadows(targets[0].dest,targets[1]?.dest,skills,commands);
}
try {
  const options=parse(process.argv.slice(2));
  if(options.help) console.log(help);
  else {
    const cwd=process.cwd(), home=os.homedir(), config=process.env.XDG_CONFIG_HOME&&path.isAbsolute(process.env.XDG_CONFIG_HOME)?process.env.XDG_CONFIG_HOME:path.join(home,'.config');
    const skillDest=options.skillsDir?path.resolve(options.skillsDir,'striker'):path.join(options.project?cwd:home,'.agents','skills','striker');
    const commandDest=options.skillsDir||options.noCommand?undefined:options.project?path.join(cwd,'.opencode','commands','striker.md'):path.join(config,'opencode','commands','striker.md');
    install({skillDest,commandDest,adopt:options.adopt,home,cwd,config});
  }
} catch(e) { console.error(`striker-install: ${e.message}`); process.exitCode=1; }
