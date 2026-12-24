import json,pathlib,subprocess,sys,tempfile
R=pathlib.Path(__file__).parent;src=pathlib.Path(sys.argv[1]).resolve();out=[]
with tempfile.TemporaryDirectory() as td:
 for mode,flags in [('release',['-DNDEBUG']),('debug',['-DTINYXML2_DEBUG'])]:
  bin=pathlib.Path(td)/mode
  p=subprocess.run(['g++','-std=c++11','-Wall','-Wextra',*flags,'-I',str(src),str(R/'gate-corrected.cpp'),str(src/'tinyxml2.cpp'),'-o',str(bin)],capture_output=True,text=True)
  for n in range(15):
   if p.returncode:out.append({'mode':mode,'case':n,'passed':False,'error':p.stderr[:1000]});continue
   try:r=subprocess.run([str(bin),str(n)],capture_output=True,text=True,timeout=5);out.append({'mode':mode,'case':n,'passed':r.returncode==0,'error':r.stderr,'returncode':r.returncode})
   except subprocess.TimeoutExpired:out.append({'mode':mode,'case':n,'passed':False,'error':'timeout'})
print(json.dumps(out,indent=2));sys.exit(0 if all(r['passed'] for r in out) else 1)
