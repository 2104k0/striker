import json, pathlib, re, statistics, html
r=pathlib.Path(__file__).parent
repos=['libyaml','tomlkit','d3-dsv']; scores={}; executions={}
for repo in repos:
    judge=r/'judges'/repo/'result.md'; keyfile=r/'judges'/('key-'+repo+'.json')
    if judge.is_file() and keyfile.is_file():
        data=json.loads(re.search(r'```json\s*(\{.*?\})\s*```',judge.read_text(),re.S).group(1));key=json.loads(keyfile.read_text());scores[repo]={key[l]:v for l,v in data.items()}
    k=r/'handoffs'/repo/'KEY.json'
    if k.is_file():
        key=json.loads(k.read_text()); executions[repo]={}
        for label,arm in key.items():
            log=r/'handoffs'/repo/label/'gate.log'
            if log.is_file():
                mt=re.findall(r'TOTAL (\d+)/(\d+)',log.read_text()); executions[repo][arm]={'gate':list(map(int,mt[-1])) if mt else None,'raw_label':label}
paired=[a[f'Q{i}']['total']-a[f'U{i}']['total'] for a in scores.values() for i in [1,2]]
out={'scores':scores,'executions':executions,'paired_deltas':paired,'positive':sum(x>0 for x in paired),'ties':sum(x==0 for x in paired),'negative':sum(x<0 for x in paired),'median':statistics.median(paired) if paired else None}
(r/'results-summary.json').write_text(json.dumps(out,indent=2)+'\n')
W,H=1100,900;s=[]
def line(x1,y1,x2,y2,stroke='#171b1f',width=1,dash=''):
    s.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{stroke}" stroke-width="{width}"'+(f' stroke-dasharray="{dash}"' if dash else '')+'/>')
def t(x,y,v,size=20,color='#171b1f',weight='normal',anchor='start'):
    s.append(f'<text x="{x}" y="{y}" font-family="DejaVu Sans,Arial,sans-serif" font-size="{size}" fill="{color}" font-weight="{weight}" text-anchor="{anchor}">{html.escape(str(v))}</text>')
def circle(x,y,fill='#fff',stroke='#171b1f'):
    s.append(f'<circle cx="{x}" cy="{y}" r="7" fill="{fill}" stroke="{stroke}" stroke-width="2"/>')
s.append(f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}"><rect width="100%" height="100%" fill="#fff"/>')
t(54,58,'STRIKER  /  FOCUSED-CLOSURE STUDY',27,weight='bold');t(54,88,'Luna High plans · independent blind Astra 6.2 MAX scoring · 0–16 per plan',16,color='#50575c');line(54,106,1046,106,width=2)
X0=300; X1=950;scale=lambda value:X0+(X1-X0)*value/16
for tick in range(0,17,2):
    x=scale(tick);line(x,138,x,681,'#d7dce0');t(x,127,tick,15,color='#535c63',anchor='middle')
t(1032,127,'Δ pts',15,color='#535c63',anchor='end');circle(54,730);t(73,736,'U: current Striker',16);circle(296,730,'#171b1f');t(316,736,'Q: U + focused closure',16);line(584,730,620,730,'#8d969e',2,'6 4');t(631,736,'D: plain draft',16)
for idx,repo in enumerate(repos):
    y=170+idx*177; t(54,y+9,repo,24,weight='bold')
    if repo not in scores:
        t(54,y+48,'Pending independent scoring',17,color='#80868c');continue
    a=scores[repo];d=a['D']['total'];line(scale(d),y+17,scale(d),y+143,'#8d969e',2,'6 4');t(scale(d),y+14,f'D {d}',15,color='#69747c',anchor='middle')
    for i in [1,2]:
        yy=y+46+(i-1)*63;u=a[f'U{i}']['total'];q=a[f'Q{i}']['total'];delta=q-u;t(54,yy+7,f'Pair {i}',18);t(160,yy+7,f'{u} → {q}',18,weight='bold')
        line(scale(min(u,q)),yy,scale(max(u,q)),yy,'#171b1f',3);circle(scale(u),yy);circle(scale(q),yy+8 if u==q else yy,'#171b1f');t(1032,yy+7,f'{delta:+d}',20,weight='bold',anchor='end')
    line(54,y+151,1046,y+151,'#b9c0c6')
line(54,756,1046,756,width=2)
t(54,789,f'Paired results: {out["positive"]} improved / {out["ties"]} tied / {out["negative"]} declined ({len(paired)} pairs)',22,weight='bold')
t(54,819,'Scores measure plans, not shipped code. Extra review means extra inference effort.',15,color='#50575c')
t(54,843,'Adoption also requires no material regression and a verified implementation gain.',15,color='#50575c')
s.append('</svg>');(r/'Striker-Stability-Plan-Scores.svg').write_text('\n'.join(s))
print(json.dumps(out,indent=2))
