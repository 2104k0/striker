# Known-case diagnostic created after E card 05-contract identified caller visibility.
# Separate from frozen 13; checks a documented parse_hookimpl_opts override, not arbitrary tampering.
from pluggy import PluginManager,HookimplMarker,HookspecMarker
import json,traceback
mark=HookimplMarker('x');spec=HookspecMarker('x');seen=[]
class Spec:
 @spec
 def z_later(self):pass
class CustomManager(PluginManager):
 def parse_hookimpl_opts(self,plugin,name):
  opts=super().parse_hookimpl_opts(plugin,name)
  if name=='z_later' and opts is not None:
   # A legitimate custom parser can consult the hook registry for a previously discovered implementation.
   hc=getattr(self.hook,'a_optional',None);seen.append(hc is not None and hc.name=='a_optional')
   if hc is None:raise RuntimeError('previous hook caller unavailable during discovery')
  return opts
class New:
 @mark(optionalhook=True)
 def a_optional(self):return 'a'
 @mark
 def z_later(self):return 'z'
pm=CustomManager('x');pm.add_hookspecs(Spec);n=New();out={}
try:
 assert pm.register(n,'new')=='new';assert seen==[True];assert pm.hook.a_optional()==['a'] and pm.hook.z_later()==['z'];out['passed']=True
except BaseException:out.update(passed=False,error=traceback.format_exc())
out['seen']=seen;out['registered']=pm.get_plugin('new') is n;print(json.dumps(out,indent=2))
