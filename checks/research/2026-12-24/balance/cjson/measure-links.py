"""Instrument copies only. Record link reads in existing lookup helpers and new batch function."""
from pathlib import Path
import re,sys,json
src=Path(sys.argv[1]);out=Path(sys.argv[2]);s=src.read_text()
def span(name):
 # locate actual definition (not call/prototype), then count braces.
 pat=re.compile(r'(?m)^\s*(?:CJSON_PUBLIC\([^\n]+?\)|static\s+cJSON\s*\*\s*|static\s+\w+\s+|int\s+)\s*'+re.escape(name)+r'\s*\([^;{}]*?\)\s*\{')
 m=pat.search(s)
 if not m:return None
 a=m.start();openbrace=m.end()-1;depth=1;i=openbrace+1
 while depth:
  if s[i]=='{':depth+=1
  if s[i]=='}':depth-=1
  i+=1
 return a,i
regions=[];replaced={}
for name in ['cJSON_GetArraySize','get_array_item','cJSON_GetArrayItems']:
 p=span(name)
 if not p:raise SystemExit('function not found '+name)
 a,b=p;part=s[a:b]
 # All these operations are read-only by contract; do not instrument writes.
 pat=re.compile(r'\b([A-Za-z_]\w*)->next\b(?!\s*=)')
 changed,n=pat.subn(r'striker_read_next(\1)',part)
 regions.append((a,b,changed));replaced[name]=n
for a,b,text in sorted(regions,reverse=True):s=s[:a]+text+s[b:]
needle='static cJSON* get_array_item('
# Helper is defined after cJSON.h includes, before any lookup helper using it.
pos=s.index('CJSON_PUBLIC(int) cJSON_GetArraySize')
s=s[:pos]+'unsigned long long striker_link_reads=0;\nstatic cJSON *striker_read_next(const cJSON *n) { ++striker_link_reads; return n->next; }\n'+s[pos:]
out.write_text(s);print(json.dumps(replaced))
