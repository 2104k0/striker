#!/usr/bin/env node
import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';
import { fileURLToPath } from 'node:url';
const root=path.dirname(path.dirname(fileURLToPath(import.meta.url))), files={};
function walk(rel){const p=path.join(root,rel);const st=fs.lstatSync(p);if(st.isSymbolicLink()||(!st.isDirectory()&&!st.isFile()))throw Error(`Unsafe payload: ${rel}`);if(st.isDirectory()){for(const name of fs.readdirSync(p).sort())walk(`${rel}/${name}`);}else files[rel]=crypto.createHash('sha256').update(fs.readFileSync(p)).digest('hex');}
walk('striker');walk('install/opencode-striker.md');
const bytes=JSON.stringify({version:1,files:Object.fromEntries(Object.entries(files).sort(([a],[b])=>a<b?-1:a>b?1:0))},null,2)+'\n';
const dest=path.join(root,'install','payload-manifest.json');
if(process.argv.includes('--check')){if(fs.readFileSync(dest,'utf8')!==bytes)throw Error('Payload manifest is stale');}else fs.writeFileSync(dest,bytes);
