from pathlib import Path
import sys
src=Path(sys.argv[1])/'tinyxml2.cpp'; out=Path(sys.argv[2])
s=src.read_bytes()
a=s.index(b'bool XMLNode::SpliceChildren(') if b'bool XMLNode::SpliceChildren(' in s else s.index(b'bool XMLNode::SpliceChildren( ')
b=s.index(b'\r\n}',a) if b'\r\n}' in s[a:] else s.index(b'\n}',a)
part=s[a:b]
loop1=b'for ( XMLNode* ancestor = this; ancestor; ancestor = ancestor->_parent ) {'
loop2=b'for ( XMLNode* node = first; ; node = node->_next ) {'
assert part.count(loop1)==1 and part.count(loop2)==1
part=part.replace(loop1,loop1+b' ++::striker_ancestor_visits;').replace(loop2,loop2+b' ++::striker_range_visits;')
prefix=b'unsigned long long striker_ancestor_visits=0;\nunsigned long long striker_range_visits=0;\n'
out.write_bytes(prefix+s[:a]+part+s[b:])
