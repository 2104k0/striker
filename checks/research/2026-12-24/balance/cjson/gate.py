import sys,pathlib,subprocess,tempfile,json
r=pathlib.Path(__file__).parent;c=pathlib.Path(sys.argv[1]).resolve();out=[]
with tempfile.TemporaryDirectory() as td:
 for mode,flags in [('debug',['-O0','-g']),('optimized',['-O2','-DNDEBUG'])]:
  exe=pathlib.Path(td)/mode
  p=subprocess.run(['gcc','-std=c99','-Wall','-Wextra',*flags,'-I',str(c),str(r/'gate.c'),str(c/'cJSON.c'),'-lm','-o',str(exe)],capture_output=True,text=True)
  for i in range(13):
   if p.returncode:out.append(dict(mode=mode,case=i,passed=False,error=p.stderr[:1200]));continue
   try:q=subprocess.run([str(exe),str(i)],capture_output=True,text=True,timeout=10);out.append(dict(mode=mode,case=i,passed=q.returncode==0,error=q.stderr,returncode=q.returncode))
   except subprocess.TimeoutExpired:out.append(dict(mode=mode,case=i,passed=False,error='timeout'))
print(json.dumps(out,indent=2))
