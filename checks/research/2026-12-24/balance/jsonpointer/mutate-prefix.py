from pathlib import Path
import re,sys
p=Path(sys.argv[1])/'jsonpointer.py';s=p.read_text()
a=s.index('    def relative_to(')
m=re.search(r'^    (?:def |@)',s[a+1:],re.M); assert m
b=a+1+m.start()
mutant="""    def relative_to(self, base):
        if isinstance(base, str):
            base = JsonPointer(base)
        elif not isinstance(base, JsonPointer):
            raise TypeError("base must be a JsonPointer or pointer string")
        path, prefix = self.path, base.path
        if not path.startswith(prefix):
            raise JsonPointerException("base is not an ancestor")
        suffix = path[len(prefix):]
        if suffix and not suffix.startswith('/'):
            suffix = '/' + suffix
        return self.__class__.from_parts(JsonPointer(suffix).parts)

"""
p.write_text(s[:a]+mutant+s[b:])
