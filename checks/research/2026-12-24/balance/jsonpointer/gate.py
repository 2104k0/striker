import sys,json
from pathlib import Path
sys.path.insert(0,str(Path(sys.argv[1]).resolve()))
from jsonpointer import JsonPointer,JsonPointerException
rows=[]
def test(name,fn):
    try:fn();rows.append(dict(name=name,passed=True))
    except Exception as e:rows.append(dict(name=name,passed=False,error=f'{type(e).__name__}: {e}'))
def suffix(path,base,want):
    p=JsonPointer(path);b=base if isinstance(base,JsonPointer) else JsonPointer(base)
    original=(list(p.parts),list(b.parts))
    out=p.relative_to(base)
    assert isinstance(out,JsonPointer) and out.path==want,(out,want)
    assert out is not p and out is not b
    assert b.join(out)==p
    assert original==(p.parts,b.parts)
def bad(path,base,typ):
    try:JsonPointer(path).relative_to(base)
    except typ:return
    raise AssertionError(f'expected {typ.__name__}')
def subtype():
    class Child(JsonPointer):pass
    p=Child('/a/b');out=p.relative_to(Child('/a'))
    assert type(out) is Child and out.path=='/b'
    out.parts[0]='other';assert p.path=='/a/b'
def assert_true(x): assert x
test('existing join/contains control',lambda: (assert_true(JsonPointer('/a/b').contains(JsonPointer('/a'))),assert_true(JsonPointer('/a').join('/b').path=='/a/b')))
test('ancestor string',lambda:suffix('/a/b','/a','/b'))
test('ancestor object',lambda:suffix('/a/b/c',JsonPointer('/a'),'/b/c'))
test('equal pointer to root',lambda:suffix('/a/b','/a/b',''))
test('root base',lambda:suffix('/a/~1/~0','', '/a/~1/~0'))
test('root equals root',lambda:suffix('','',''))
test('decoded token escape boundaries',lambda:suffix('/a~1b/~01/c~0d','/a~1b','/~01/c~0d'))
test('empty tokens preserved',lambda:suffix('/a//','/a','//'))
test('leading empty token',lambda:suffix('//x','/','/x'))
test('unicode and array lexical tokens',lambda:suffix('/é/01/-','/é','/01/-'))
test('string prefix not token prefix',lambda:bad('/abc','/ab',JsonPointerException))
test('base longer',lambda:bad('/a','/a/b',JsonPointerException))
test('sibling',lambda:bad('/a/c','/a/b',JsonPointerException))
test('malformed base escape',lambda:bad('/a','/a~2',JsonPointerException))
test('malformed missing slash',lambda:bad('/a','a',JsonPointerException))
for b in (None,1,[],b'/a'):
    test('invalid base type '+repr(b),lambda b=b:bad('/a',b,TypeError))
test('subclass and fresh parts',subtype)
print(json.dumps(rows,indent=2))
