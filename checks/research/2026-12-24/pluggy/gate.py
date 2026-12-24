import json,traceback,sys,warnings
from pluggy import PluginManager,HookspecMarker,HookimplMarker,PluginValidationError
spec=HookspecMarker('x'); impl=HookimplMarker('x'); cases={}
def case(f):cases[f.__name__]=f;return f
class Spec:
 @spec
 def a(self,arg):pass
 @spec
 def z(self,arg):pass
 @spec(historic=True)
 def b_hist(self,arg):pass
 @spec(historic=True)
 def y_hist(self,arg):pass
 def not_hook(self):pass
class Good:
 @impl
 def a(self,arg):return 'good'+str(arg)
def pm0():
 p=PluginManager('x');p.add_hookspecs(Spec);return p
def raises(t,f):
 try:f()
 except t as e:return e
 raise AssertionError(f'expected {t}')
def clean(p,plugin,name):
 assert p.get_plugin(name) is None and not p.has_plugin(name) and not p.is_registered(plugin) and p.get_name(plugin) is None and p.get_hookcallers(plugin) is None
 assert all(h.plugin is not plugin for hc in p.hook.__dict__.values() for h in hc.get_hookimpls())
@case
def validation_partial_and_retry():
 p=pm0();good=Good();p.register(good,'good');hc=p.hook.a
 class Bad:
  @impl
  def a(self,arg):return 'partial'
  @impl
  def z(self,wrong):return 'wrong'
 b=Bad();e=raises(PluginValidationError,lambda:p.register(b,'bad'));assert e.plugin is b;clean(p,b,'bad');assert p.hook.a is hc and p.hook.a(arg=2)==['good2'];assert p.register(Good(),'bad')=='bad'
@case
def unknown_hook_not_left():
 p=pm0()
 class Bad:
  @impl(optionalhook=True)
  def aa_unknown(self):return 42
  @impl
  def z(self,wrong):pass
 b=Bad();raises(PluginValidationError,lambda:p.register(b,'b'));clean(p,b,'b');assert not hasattr(p.hook,'aa_unknown');p.check_pending()
@case
def discovery_failure():
 p=pm0()
 class Bad:
  @impl
  def a(self,arg):return 'partial'
  @property
  def zz(self):raise RuntimeError('discover')
 b=Bad();e=raises(RuntimeError,lambda:p.register(b,'b'));assert str(e)=='discover';clean(p,b,'b');assert p.hook.a(arg=1)==[]
@case
def validate_all_before_history():
 p=pm0();seen=[];p.hook.b_hist.call_historic(seen.append,dict(arg=1))
 class Bad:
  @impl
  def b_hist(self,arg):seen.append('implementation');return arg
  @impl
  def z(self,wrong):pass
 b=Bad();raises(PluginValidationError,lambda:p.register(b,'b'));clean(p,b,'b');assert seen==[]
@case
def historic_throw_cleanup():
 p=pm0();g=Good();p.register(g,'g');p.hook.b_hist.call_historic(kwargs={'arg':2});hc=p.hook.a
 class Bad:
  @impl
  def a(self,arg):return 'partial'
  @impl(optionalhook=True)
  def aa_unknown(self):return 'partial'
  @impl
  def b_hist(self,arg):raise RuntimeError('replay')
 b=Bad();assert str(raises(RuntimeError,lambda:p.register(b,'b')))=='replay';clean(p,b,'b');assert p.hook.a is hc and p.hook.a(arg=1)==['good1'];assert not hasattr(p.hook,'aa_unknown');p.check_pending()
@case
def result_callback_throw_cleanup():
 p=pm0();seen=[]
 def callback(v):seen.append(v);raise LookupError('callback')
 p.hook.b_hist.call_historic(callback,{'arg':4})
 class Bad:
  @impl
  def a(self,arg):return 'partial'
  @impl
  def b_hist(self,arg):return arg
 b=Bad();assert str(raises(LookupError,lambda:p.register(b,'b')))=='callback';assert seen==[4];clean(p,b,'b');assert p.hook.a(arg=1)==[]
@case
def reentrant_unrelated_registration_survives():
 p=pm0();nested=Good();events=[]
 def callback(v):events.append(v);p.register(nested,'nested')
 p.hook.b_hist.call_historic(callback,{'arg':5});p.hook.y_hist.call_historic(kwargs={'arg':7})
 class Bad:
  @impl
  def a(self,arg):return 'partial'
  @impl
  def b_hist(self,arg):return arg
  @impl
  def y_hist(self,arg):raise ValueError('later')
 b=Bad();assert str(raises(ValueError,lambda:p.register(b,'b')))=='later';clean(p,b,'b');assert p.get_plugin('nested') is nested and p.hook.a(arg=1)==['good1'];assert events==[5]
@case
def multiple_impls_same_spec_rollback():
 p=pm0();p.hook.y_hist.call_historic(kwargs={'arg':1})
 class Bad:
  @impl(specname='a')
  def aa(self,arg):return '1'
  @impl(specname='a')
  def ab(self,arg):return '2'
  @impl
  def y_hist(self,arg):raise ValueError('later')
 b=Bad();raises(ValueError,lambda:p.register(b,'b'));clean(p,b,'b');assert p.hook.a(arg=1)==[] and p.hook.a.get_hookimpls()==[]
@case
def blocked_and_duplicate_controls():
 p=pm0();p.set_blocked('no');g=Good();assert p.register(g,'no') is None and p.is_blocked('no');assert not p.is_registered(g);assert p.register(g,'g')=='g';h=p.hook.a;raises(ValueError,lambda:p.register(Good(),'g'));raises(ValueError,lambda:p.register(g,'alias'));assert p.get_plugin('g') is g and h(arg=1)==['good1']
@case
def success_history_visibility_and_order():
 p=pm0();seen=[]
 def cb(v):seen.append(('cb',v,p.get_plugin('new') is n))
 p.hook.b_hist.call_historic(cb,{'arg':1});p.hook.b_hist.call_historic(cb,{'arg':2})
 class New:
  @impl
  def b_hist(self,arg):seen.append(('impl',arg));return arg+5
  @impl(tryfirst=True)
  def a(self,arg):return 'new'+str(arg)
 n=New();p.register(Good(),'old');assert p.register(n,'new')=='new';assert seen==[('impl',1),('cb',6,True),('impl',2),('cb',7,True)];assert p.hook.a(arg=1)==['new1','good1']
@case
def warning_as_error():
 p=PluginManager('x')
 class S:
  @spec
  def a(self,arg):pass
  @spec(warn_on_impl=UserWarning('warn'))
  def z(self,arg):pass
 p.add_hookspecs(S)
 class Bad:
  @impl
  def a(self,arg):return 'partial'
  @impl
  def z(self,arg):return arg
 b=Bad()
 with warnings.catch_warnings():
  warnings.simplefilter('error',UserWarning);raises(UserWarning,lambda:p.register(b,'b'))
 clean(p,b,'b');assert p.hook.a(arg=1)==[]
@case
def existing_subset_and_hookcaller_not_replaced():
 p=pm0();g=Good();p.register(g,'g');orig=p.hook.a;subset=p.subset_hook_caller('a',[g]);p.hook.y_hist.call_historic(kwargs={'arg':1})
 class Bad:
  @impl
  def a(self,arg):return 'partial'
  @impl
  def y_hist(self,arg):raise ValueError('later')
 b=Bad();raises(ValueError,lambda:p.register(b,'b'));clean(p,b,'b');assert p.hook.a is orig and orig(arg=1)==['good1'];assert subset(arg=1)==[]
@case
def success_unknown_and_alias():
 p=pm0()
 class N:
  @impl(optionalhook=True)
  def unknown(self):return 8
  @impl(specname='a')
  def alias1(self,arg):return 1
  @impl(specname='a')
  def alias2(self,arg):return 2
 n=N();assert p.register(n,'n')=='n';assert p.hook.a(arg=0)==[2,1] and p.hook.unknown()==[8];p.check_pending();p.unregister(n);assert p.hook.a(arg=0)==[]
out=[]
for n,f in cases.items():
 try:f();out.append({'case':n,'passed':True})
 except BaseException:out.append({'case':n,'passed':False,'error':traceback.format_exc()})
print(json.dumps(out,indent=2));sys.exit(0 if all(r['passed'] for r in out) else 1)
