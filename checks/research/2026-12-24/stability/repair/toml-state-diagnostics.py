import tomlkit,sys
from tomlkit.exceptions import KeyAlreadyPresent

def assert_valid_view(d,v,path,old,new,val,expected):
 assert d.as_string()==expected,(d.as_string(),expected)
 fresh=d
 for k in path:fresh=fresh[k]
 assert old not in v and old not in fresh and v[new]==val and fresh[new]==val
 reparsed=tomlkit.parse(d.as_string())
 for k in path:reparsed=reparsed[k]
 assert reparsed.unwrap()==fresh.unwrap()==v.unwrap()

def assigned():
 d=tomlkit.parse('a.x=1\na.y=2\na.z=3\n');v=d['a'];v['x']=820;old=v['x'];v.rename_key('x','new')
 assert_valid_view(d,v,('a',),'x','new',820,'a.new=820\na.y=2\na.z=3\n');assert v['new'] is old

def deleted():
 d=tomlkit.parse('a.x=1\na.y=2\na.z=3\n');v=d['a'];del v['x'];before=d.as_string();keys=list(v);old=v['y']
 try:v.rename_key('y','z')
 except KeyAlreadyPresent:pass
 else:raise AssertionError('missing collision')
 assert d.as_string()==before and list(v)==keys
 v.rename_key('y','new');assert_valid_view(d,v,('a',),'y','new',2,'a.new=2\na.z=3\n');assert v['new'] is old
 del v['z'];assert 'z' not in d['a'] and d['a']['new']==2

def nested():
 d=tomlkit.parse('a.b.x=1\na.b.y=2\n');outer=d['a'];v=outer['b'];old=v['x'];v.rename_key('x','new');assert_valid_view(d,v,('a','b'),'x','new',1,'a.b.new=1\na.b.y=2\n');assert v['new'] is old;assert outer['b']['new']==1 and 'x' not in outer['b']

def same_name_other_owner():
 d=tomlkit.parse('a.x=7\na.b.x=1\na.b.y=2\n');outer=d['a'];v=outer['b'];v.rename_key('x','new')
 assert_valid_view(d,v,('a','b'),'x','new',1,'a.x=7\na.b.new=1\na.b.y=2\n')
 assert list(outer)==['x','b'] and outer['x']==7 and 'new' not in outer


cases=[('after proxy assignment',assigned),('after earlier-part deletion and collision',deleted),('retained nested parent',nested),('same name under another owner',same_name_other_owner)];passed=0
for name,test in cases:
 try:test();print('PASS',name);passed+=1
 except Exception as e:print('FAIL',name,type(e).__name__,repr(e))
print(f'TOTAL {passed}/{len(cases)}');sys.exit(passed!=len(cases))
