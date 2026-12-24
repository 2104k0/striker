import sys,pathlib,tempfile,shutil,subprocess
src=pathlib.Path(sys.argv[1]).resolve();bad=False
with tempfile.TemporaryDirectory() as td:
 t=pathlib.Path(td);shutil.copytree(src/'resources',t/'resources');bin=t/'xmltest';p=subprocess.run(['g++','-std=c++11','-Wall',str(src/'xmltest.cpp'),str(src/'tinyxml2.cpp'),'-I',str(src),'-o',str(bin)],capture_output=True,text=True);print(p.stderr);bad=bool(p.returncode)
 if not bad:
  r=subprocess.run([str(bin)],cwd=t,capture_output=True,text=True,timeout=120);print(r.stdout);print(r.stderr);bad=bool(r.returncode)
sys.exit(1 if bad else 0)
