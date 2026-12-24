import json,pathlib,re,html
r=pathlib.Path(__file__).parent
labels={};p={}
for repo in ['libyaml','tomlkit','d3-dsv']:
 h=r/'handoffs'/repo; key=json.loads((h/'KEY.json').read_text()); logs={arm:(h/l/'gate.log').read_text() for l,arm in key.items()};p[repo]=logs
get=lambda s,pat:tuple(map(int,re.search(pat,s).groups()))
rows=[]
for repo in p:
 rows.append((repo,'Independent gate groups',get(p[repo]['U1'],r'TOTAL (\d+)/(\d+)'),get(p[repo]['Q1'],r'TOTAL (\d+)/(\d+)')))
for title,pat in [('Short partitions',r'all small partitions (\d+)/(\d+)'),('Long random input',r'deterministic random partitions (\d+)/(\d+)')]:rows.append(('d3-dsv',title,get(p['d3-dsv']['U1'],pat),get(p['d3-dsv']['Q1'],pat)))
W,H=1100,695;s=[]
def line(x1,y1,x2,y2,stroke='#171b1f',width=1,dash=''):
 s.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{stroke}" stroke-width="{width}"'+(f' stroke-dasharray="{dash}"' if dash else '')+'/>')
def t(x,y,v,size=20,color='#171b1f',weight='normal',anchor='start'):
 s.append(f'<text x="{x}" y="{y}" font-family="DejaVu Sans,Arial,sans-serif" font-size="{size}" fill="{color}" font-weight="{weight}" text-anchor="{anchor}">{html.escape(str(v))}</text>')
def circle(x,y,fill='#fff',stroke='#171b1f'):
 s.append(f'<circle cx="{x}" cy="{y}" r="7" fill="{fill}" stroke="{stroke}" stroke-width="2"/>')
s.append(f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}"><rect width="100%" height="100%" fill="#fff"/>')
t(54,58,'STRIKER  /  INDEPENDENT EXECUTION',27,weight='bold');t(54,88,'Six isolated Luna High implementations · identical frozen acceptance gates',16,color='#50575c');line(54,106,1046,106,width=2)
X0=520;X1=965; scale=lambda v:X0+(X1-X0)*v/100
for tick in range(0,101,20):
 x=scale(tick);line(x,138,x,555,'#d7dce0');t(x,127,f'{tick}%',15,color='#535c63',anchor='middle')
t(1035,127,'Δ pp',15,color='#535c63',anchor='end');circle(54,583);t(73,589,'U: current Striker',16);circle(296,583,'#171b1f');t(316,589,'Q: U + focused closure',16)
for i,(repo,name,u,q) in enumerate(rows):
 y=178+i*85;up=100*u[0]/u[1];qp=100*q[0]/q[1];t(54,y-4,repo,20,weight='bold');t(54,y+21,name,15,color='#535c63');t(265,y+7,f'{u[0]}/{u[1]} → {q[0]}/{q[1]}',18,weight='bold')
 line(scale(min(up,qp)),y,scale(max(up,qp)),y,'#171b1f',3);circle(scale(up),y);circle(scale(qp),y+9 if up==qp else y,'#171b1f');t(1035,y+7,f'{qp-up:+.1f}',17,weight='bold',anchor='end')
 if i in (0,1,2):line(54,y+40,1046,y+40,'#b9c0c6')
line(54,610,1046,610,width=2);t(54,642,'TOMLKit improves; d3-dsv trades short-input correctness for random-input failures.',18,weight='bold');t(54,668,'DSV partitions are diagnostics within gate groups, not additional independent tasks.',15,color='#50575c')
s.append('</svg>');(r/'Striker-Stability-Executions.svg').write_text('\n'.join(s))
