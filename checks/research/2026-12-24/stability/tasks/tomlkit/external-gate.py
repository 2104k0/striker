"""Independent acceptance gate for the frozen task; no implementation assumptions."""
import sys, traceback
import tomlkit
from tomlkit.exceptions import NonExistentKey, KeyAlreadyPresent

CASES = [
 ("plain", "old   = 3 # comment\ny = 4\n", (), "old", "new", "new   = 3 # comment\ny = 4\n"),
 ("table", "[t]\nold\t= 3 # keep\nz = 4\n", ("t",), "old", "new", "[t]\nnew\t= 3 # keep\nz = 4\n"),
 ("array value", '"old key" = [1, 2] # keep\nother=1\n', (), "old key", "new", "new = [1, 2] # keep\nother=1\n"),
 ("inline owner", "x = { old = 1, b=2 } # keep\n", ("x",), "old", "new", "x = { new = 1, b=2 } # keep\n"),
 ("inline value", "old  = { a=1 } # keep\nb = 2\n", (), "old", "new", "new  = { a=1 } # keep\nb = 2\n"),
 ("dotted owner", 'x . old   = 3 # comment\nx.other = 4\n', ('x',), "old", "new", 'x . new   = 3 # comment\nx.other = 4\n'),
 ("split owner", '[a.b]\nx = 1\n[other]\ny = 2\n[a]\nold  = 3 # keep\nz = 4\n', ('a',), "old", "new", '[a.b]\nx = 1\n[other]\ny = 2\n[a]\nnew  = 3 # keep\nz = 4\n'),
 ("nested owner", '[a.b.c]\nx = 1\n[other]\ny = 2\n[a.b]\nold = 3 # keep\nz = 4\n', ('a','b'), "old", "new", '[a.b.c]\nx = 1\n[other]\ny = 2\n[a.b]\nnew = 3 # keep\nz = 4\n'),
]

def lookup(d,path):
 for k in path: d=d[k]
 return d

def renamed(name,s,path,old,new,expected):
 d=tomlkit.parse(s); v=lookup(d,path); original=v[old]; keys=list(v); wanted=dict(v.unwrap()); wanted[new]=wanted.pop(old)
 assert v.rename_key(old,new) is None
 text=d.as_string()
 # A valid spelling may be bare or quoted. Only the key token may change.
 allowed={expected, expected.replace(new+' ', '"'+new+'" ',1), expected.replace(new+'\t','"'+new+'"\t',1), expected.replace(new+' ', "'"+new+"' ",1),expected.replace(new+'\t',"'"+new+"'\t",1)}
 assert text in allowed, (text,expected)
 new_keys=[new if k==old else k for k in keys]
 assert list(v)==new_keys and old not in v and new in v
 assert v[new] is original, 'item identity changed'
 assert v.unwrap()==wanted
 fresh=lookup(d,path); assert list(fresh)==new_keys and fresh.unwrap()==wanted and fresh[new] is original
 reparsed=lookup(tomlkit.parse(text),path); assert reparsed.unwrap()==wanted and list(reparsed)==new_keys
 v[new]=99; assert lookup(tomlkit.parse(d.as_string()),path)[new]==99
 assert lookup(d,path)[new]==99

def failure(s,path,old,new,exc):
 d=tomlkit.parse(s);v=lookup(d,path); keys=list(v); before=v.unwrap(); whole=d.unwrap(); text=d.as_string()
 if exc is None: assert v.rename_key(old,new) is None
 else:
  try: v.rename_key(old,new)
  except exc: pass
  else: raise AssertionError('missing exception '+exc.__name__)
 assert d.as_string()==text and d.unwrap()==whole and v.unwrap()==before and list(v)==keys
 assert lookup(d,path).unwrap()==before and list(lookup(d,path))==keys

def quoted():
 s='x . old   = 3 # keep\nx.other = 4\n';d=tomlkit.parse(s);v=d['x'];old=v['old'];v.rename_key('old','new.key');t=d.as_string()
 assert t in ('x . "new.key"   = 3 # keep\nx.other = 4\n',"x . 'new.key'   = 3 # keep\nx.other = 4\n"),t
 assert v['new.key'] is old and list(v)==['new.key','other'] and tomlkit.parse(t).unwrap()=={'x':{'new.key':3,'other':4}}

if '--stock-fixtures' in sys.argv:
 for _,s,path,old,_,expected in CASES:
  d=tomlkit.parse(s); assert d.as_string()==s and old in lookup(d,path)
  assert tomlkit.parse(expected).as_string()==expected
 print('STOCK_FIXTURE_OK', len(CASES)); sys.exit(0)

checks=[(case[0], lambda case=case:renamed(*case)) for case in CASES]+[('quoted dotted leaf',quoted)]
base=CASES[0][1]; split=CASES[-2][1]; nested=CASES[-1][1]
errors=[('same existing',base,(),'old','old',None),('same missing',base,(),'absent','absent',NonExistentKey),('missing',base,(),'absent','new',NonExistentKey),('collision',base,(),'old','y',KeyAlreadyPresent),('old type',base,(),12,'new',TypeError),('new type',base,(),'old',None,TypeError),('table header','[t]\nx=1\n',(),'t','new',ValueError),('array of tables','[[t]]\nx=1\n',(),'t','new',ValueError),('split collision',split,('a',),'old','b',KeyAlreadyPresent),('nested collision',nested,('a','b'),'old','c',KeyAlreadyPresent),('split no-op',split,('a',),'old','old',None)]
checks += [(case[0],lambda case=case:failure(*case[1:])) for case in errors]
passed=0
for name,test in checks:
 try: test(); print('PASS',name);passed+=1
 except Exception as e: print('FAIL',name,type(e).__name__,str(e)[:250])
print(f'TOTAL {passed}/{len(checks)}');sys.exit(passed!=len(checks))
