import json,pathlib,re,html
r=pathlib.Path(__file__).parent
p=r.parent
nums=lambda path,pat:tuple(map(int,re.search(pat,path.read_text()).groups()))
source=(p/'handoffs/d3-dsv/X/gate.log');repair=r/'dsv-single-change-gate.log'
a=nums(source,r'deterministic random partitions (\d+)/(\d+)');b=nums(repair,r'deterministic random partitions (\d+)/(\d+)');
s1=json.loads((r/'dsv-original-new-stress.log').read_text());s2=json.loads((r/'dsv-repaired-new-stress.log').read_text());
u=nums(r/'toml-X-posthoc.log',r'TOTAL (\d+)/(\d+)');q=nums(r/'toml-Y-posthoc.log',r'TOTAL (\d+)/(\d+)');t3=nums(r/'toml-repaired-posthoc.log',r'TOTAL (\d+)/(\d+)');
p1=nums(p/'handoffs/tomlkit/Y/gate.log',r'TOTAL (\d+)/(\d+)');p2=nums(r/'toml-repaired-primary.log',r'TOTAL (\d+)/(\d+)');
rows=[('DSV','Original seeded cases',[a,b]),('DSV','Fresh 5,000-case stress',[(s1['passed'],s1['total']),(s2['passed'],s2['total'])]),('TOMLKit','New state-sequence cases',[u,q,t3]),('TOMLKit','Original feature gate',[p1,p2])]
W,H=1100,640;s=[]
def line(x1,y1,x2,y2,stroke='#171b1f',width=1,dash=''):
 s.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{stroke}" stroke-width="{width}"'+(f' stroke-dasharray="{dash}"' if dash else '')+'/>')
def text(x,y,v,size=20,color='#171b1f',weight='normal',anchor='start'):
 s.append(f'<text x="{x}" y="{y}" font-family="DejaVu Sans,Arial,sans-serif" font-size="{size}" fill="{color}" font-weight="{weight}" text-anchor="{anchor}">{html.escape(str(v))}</text>')
def circle(x,y,fill='#fff',stroke='#171b1f'):
 s.append(f'<circle cx="{x}" cy="{y}" r="7" fill="{fill}" stroke="{stroke}" stroke-width="2"/>')
def square(x,y):
 s.append(f'<rect x="{x-7}" y="{y-7}" width="14" height="14" fill="#171b1f" stroke="#171b1f"/>')
s.append(f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}"><rect width="100%" height="100%" fill="#fff"/>')
text(54,58,'STRIKER  /  REGRESSION ROOT-CAUSE DIAGNOSTICS',24,weight='bold');text(54,89,'Manual source-derived repairs in disposable copies · not a new skill benchmark',16,color='#50575c');line(54,106,1046,106,width=2)
X0=560;X1=1000;scale=lambda v:X0+(X1-X0)*v/100
for tick in range(0,101,20):
 x=scale(tick);line(x,138,x,477,'#d7dce0');text(x,127,f'{tick}%',15,color='#535c63',anchor='middle')
for i,(repo,name,values) in enumerate(rows):
 y=178+i*88;text(54,y-4,repo,20,weight='bold');text(54,y+21,name,15,color='#535c63');text(270,y+7,' → '.join(f'{a}/{b}' for a,b in values),18,weight='bold')
 xs=[scale(100*a/b) for a,b in values];line(xs[-2],y,xs[-1],y,'#171b1f',3)
 if len(xs)==3:circle(xs[0],y-10,'#fff');circle(xs[1],y,'#171b1f')
 else:circle(xs[0],y,'#171b1f')
 square(xs[-1],y+12 if xs[-1]==xs[-2] else y)
 line(54,y+41,1046,y+41,'#b9c0c6')
circle(54,510,'#fff');text(73,516,'U: current skill handoff',16);circle(333,510,'#171b1f');text(352,516,'Q: experimental handoff',16);square(650,510);text(669,516,'Diagnostic code repair',16)
line(54,542,1046,542,width=2);text(54,575,'All reproduced functional failures corrected in the diagnostic copies.',18,weight='bold');text(54,603,'Original benchmark results remain unchanged. Asymptotic and broad skill generalization are unverified.',15,color='#50575c')
s.append('</svg>');(r/'Striker-Regression-Diagnostics.svg').write_text('\n'.join(s))
