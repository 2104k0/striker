from pathlib import Path
import re,sys
p=Path(sys.argv[1])/'index.js';s=p.read_text();a=s.index('\tonce(eventNames, predicateOrOptions) {');b=s.index('\tevents(eventNames,',a)
part=s[a:b];changed,n=re.subn(r'\bclearTimeout\(([^;\n]+)\);',r'void \1; /* deliberately omit timer cancellation */',part)
assert n==1,n;p.write_text(s[:a]+changed+s[b:])
