import pathlib,subprocess,tempfile,shutil,sys,json
src=pathlib.Path(sys.argv[1]).resolve();t=src/'tests'
names='parse_examples parse_number parse_hex4 parse_string parse_array parse_object parse_value print_string print_number print_array print_object print_value misc_tests parse_with_opts compare_tests cjson_add readme_examples minify_tests'.split()
rows=[]
with tempfile.TemporaryDirectory() as td:
 d=pathlib.Path(td);shutil.copytree(t/'inputs',d/'inputs')
 for name in names:
  exe=d/name
  # The upstream test common.h includes cJSON.c directly.
  p=subprocess.run(['gcc','-std=c99','-O1','-I',str(t),str(t/(name+'.c')),str(t/'unity/src/unity.c'),'-lm','-o',str(exe)],capture_output=True,text=True)
  if p.returncode:rows.append(dict(name=name,passed=False,compile=p.stderr));continue
  q=subprocess.run([str(exe)],cwd=d,capture_output=True,text=True,timeout=90)
  rows.append(dict(name=name,passed=q.returncode==0,stdout=q.stdout,stderr=q.stderr))
print(json.dumps(rows,indent=2))
