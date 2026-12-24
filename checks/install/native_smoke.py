"""Linux host-registration and slash-command smoke using a loopback mock only.

Usage: python checks/install/native_smoke.py INSTALLER_ZIP --opencode /path/to/opencode --codex /path/to/codex --result result.json
No real inference, API credentials, or user-home changes. Hosts must already be installed.
"""
from __future__ import annotations
import argparse, base64, json, os, pathlib, secrets, select, socket, subprocess, tempfile, threading, time, urllib.error, urllib.parse, urllib.request, zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

MARKER = 'STRIKER_NATIVE_SMOKE_2026'


def stop(proc):
    if proc.poll() is None:
        proc.terminate()
        try: proc.wait(5)
        except subprocess.TimeoutExpired: proc.kill(); proc.wait()


def codex_smoke(binary, project, env):
    proc=subprocess.Popen([binary,'app-server','--stdio'],cwd=project,env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,bufsize=1)
    def send(obj):proc.stdin.write(json.dumps(obj)+'\n');proc.stdin.flush()
    def receive(id):
        until=time.monotonic()+25
        while time.monotonic()<until:
            if not select.select([proc.stdout],[],[],1)[0]:continue
            line=proc.stdout.readline()
            if not line:break
            try:r=json.loads(line)
            except ValueError:continue
            if r.get('id')==id:return r
        raise RuntimeError(f'No response id {id}; process status {proc.poll()}; '+(proc.stderr.read()[:500] if proc.poll() is not None else 'running'))
    try:
        send({'id':1,'method':'initialize','params':{'clientInfo':{'name':'striker-install-smoke','version':'1.0'},'capabilities':{'experimentalApi':True}}})
        init=receive(1); assert not init.get('error'),init.get('error')
        send({'method':'initialized'});send({'id':2,'method':'skills/list','params':{'cwds':[str(project)],'forceReload':True}})
        result=receive(2);assert not result.get('error'),result.get('error')
        matches=[skill for scope in result.get('result',{}).get('data',[]) for skill in scope.get('skills',[]) if skill.get('name')=='striker']
        assert len(matches)==1 and matches[0].get('enabled',True) and str(matches[0].get('path','')).replace('\\','/').endswith('/.agents/skills/striker/SKILL.md')
        return {'striker_count':len(matches),'enabled':matches[0].get('enabled',True),'correct_path':True}
    finally: stop(proc)


def opencode_smoke(binary, project, env, body):
    requests=[]
    class Mock(BaseHTTPRequestHandler):
        def log_message(self,*a):pass
        def send_json(self,v):
            data=json.dumps(v).encode();self.send_response(200);self.send_header('Content-Type','application/json');self.send_header('Content-Length',str(len(data)));self.end_headers();self.wfile.write(data)
        def do_GET(self):
            if self.path.endswith('/models'):self.send_json({'object':'list','data':[{'id':'echo','object':'model','created':1,'owned_by':'local'}]})
            else:self.send_error(404)
        def do_POST(self):
            q=json.loads(self.rfile.read(int(self.headers['content-length'])));messages=q.get('messages',[]);serialized=json.dumps(messages,ensure_ascii=False);toolnames=[x.get('function',{}).get('name') for x in q.get('tools',[])];loaded='Run the core skill with one model' in serialized;target=MARKER in serialized
            requests.append({'target_prompt':target,'expanded_command':'Load the skill with ID `striker`' in serialized,'skill_tool_available':'skill' in toolnames,'skill_content_seen':loaded})
            if target and not loaded and 'skill' in toolnames:
                msg={'role':'assistant','content':None,'tool_calls':[{'id':'call_striker_mock','type':'function','function':{'name':'skill','arguments':'{"id":"striker"}'}}]};reason='tool_calls'
            else:msg={'role':'assistant','content':'STRIKER_NATIVE_SMOKE_OK'};reason='stop'
            base={'id':'chatcmpl-mock','created':1,'model':q.get('model','echo')}
            if q.get('stream'):
                self.send_response(200);self.send_header('Content-Type','text/event-stream');self.send_header('Cache-Control','no-cache');self.end_headers()
                if 'tool_calls' in msg:msg={'role':'assistant','tool_calls':[dict(t,index=i) for i,t in enumerate(msg['tool_calls'])]}
                for delta,finish in [(msg,None),({},reason)]:
                    out={**base,'object':'chat.completion.chunk','choices':[{'index':0,'delta':delta,'finish_reason':finish}]};self.wfile.write(('data: '+json.dumps(out)+'\n\n').encode());self.wfile.flush()
                self.wfile.write(b'data: [DONE]\n\n');self.wfile.flush()
            else:self.send_json({**base,'object':'chat.completion','choices':[{'index':0,'message':msg,'finish_reason':reason}],'usage':{'prompt_tokens':1,'completion_tokens':1,'total_tokens':2}})
    mock=ThreadingHTTPServer(('127.0.0.1',0),Mock);thread=threading.Thread(target=mock.serve_forever,daemon=True);thread.start()
    config={'model':'smoke/echo','providers':{'smoke':{'name':'Local smoke','env':['STRIKER_SMOKE_KEY'],'package':'@opencode/ai/providers/openai-compatible','settings':{'baseURL':f'http://127.0.0.1:{mock.server_port}/v1'},'models':{'echo':{'name':'Echo'}}}},'permissions':[{'action':'skill','resource':'striker','effect':'allow'}]}
    (project/'opencode.json').write_text(json.dumps(config))
    password=secrets.token_urlsafe(24);env=dict(env,OPENCODE_PASSWORD=password,STRIKER_SMOKE_KEY='local-test-only');auth='Basic '+base64.b64encode(('opencode:'+password).encode()).decode()
    with socket.socket() as sock:sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
    proc=subprocess.Popen([binary,'serve','--hostname','127.0.0.1','--port',str(port)],cwd=project,env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    url=f'http://127.0.0.1:{port}';query=urllib.parse.urlencode({'location[directory]':str(project)})
    def request(path,payload=None):
        headers={'Authorization':auth};data=None
        if payload is not None:headers['Content-Type']='application/json';data=json.dumps(payload).encode()
        req=urllib.request.Request(url+'/api/'+path+'?'+query,headers=headers,data=data)
        try:
            with urllib.request.urlopen(req,timeout=15) as result:
                raw=result.read();return result.status,json.loads(raw) if raw else None
        except urllib.error.HTTPError as ex:return ex.code,ex.read().decode()[:2000]
    try:
        for _ in range(90):
            try:
                _,s=request('skill');_,c=request('command');ss=[x for x in s.get('data',[]) if x.get('id')=='striker'];cc=[x for x in c.get('data',[]) if x.get('name')=='striker']
                if len(ss)==len(cc)==1:break
            except Exception:pass
            time.sleep(.2)
        else:raise RuntimeError('OpenCode catalog not ready')
        assert ss[0]['content'].strip()==body.strip()
        status,session=request('session',{'title':'Striker local smoke'});assert status==200,session
        sid=session['data']['id']
        status,res=request(f'session/{sid}/command',{'name':'striker','text':MARKER+' Plan a read-only import feature.'});assert status==204,(status,res)
        for _ in range(100):
            if any(x['target_prompt'] and x['skill_content_seen'] for x in requests):break
            time.sleep(.2)
        result={'skill_count':len(ss),'command_count':len(cc),'exact_skill_body':True,'command_status':status,'expanded':any(x['target_prompt'] and x['expanded_command'] for x in requests),'skill_loaded':any(x['target_prompt'] and x['skill_content_seen'] for x in requests),'mock_requests':requests}
        assert result['expanded'] and result['skill_loaded'],result
        return result
    finally:stop(proc);mock.shutdown();mock.server_close()


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('installer',type=pathlib.Path);parser.add_argument('--codex',required=True);parser.add_argument('--opencode',required=True);parser.add_argument('--result',type=pathlib.Path,required=True);args=parser.parse_args()
    with tempfile.TemporaryDirectory(prefix='striker-native-',dir=args.result.resolve().parent) as tmp:
        root=pathlib.Path(tmp);home=root/'home';project=root/'project';unpacked=root/'package';home.mkdir();project.mkdir();unpacked.mkdir()
        with zipfile.ZipFile(args.installer) as z:
            for name in z.namelist():
                pp=pathlib.PurePosixPath(name);assert not pp.is_absolute() and '..' not in pp.parts
            z.extractall(unpacked)
        env=dict(os.environ,HOME=str(home),USERPROFILE=str(home),CODEX_HOME=str(home/'.codex-smoke'),XDG_CONFIG_HOME=str(home/'.config'),XDG_DATA_HOME=str(home/'.local/share'),XDG_CACHE_HOME=str(home/'.cache'),XDG_STATE_HOME=str(home/'.local/state'))
        # Never pass actual provider credentials to this smoke harness.
        pathlib.Path(env['CODEX_HOME']).mkdir(parents=True,exist_ok=True)
        for k in ['OPENAI_API_KEY','ANTHROPIC_API_KEY','OPENROUTER_API_KEY','GITHUB_TOKEN','OPENCODE_API_KEY','OPENCODE_SERVER_PASSWORD','OPENAI_API_BASE']:env.pop(k,None)
        subprocess.run(['git','init','-q',str(project)],check=True,env=env)
        subprocess.run(['sh',str(unpacked/'install.sh')],cwd=project,env=env,check=True)
        # Every bundled skill file must survive the real installer entrypoint.
        files=[f for f in (unpacked/'striker').rglob('*') if f.is_file()]
        installed=home/'.agents/skills/striker'
        assert all((installed/f.relative_to(unpacked/'striker')).read_bytes()==f.read_bytes() for f in files)
        body=(installed/'SKILL.md').read_text().split('---',2)[2].strip()
        out={'bundle_files':len(files),'codex':codex_smoke(args.codex,project,env),'opencode':opencode_smoke(args.opencode,project,env,body),'real_model_calls':0}
        args.result.write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out,indent=2))
if __name__=='__main__':main()
