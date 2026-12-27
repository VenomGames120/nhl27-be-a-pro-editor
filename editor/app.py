"""Offline career editor. One loopback session per window."""
import os,sys,ctypes,subprocess,webbrowser,argparse,time,threading,secrets,re,json
from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
import updates
from desk import HOME,Career,scan,backupdir,check,plain

PREFS=Path(os.environ.get('LOCALAPPDATA',Path.home()))/'NHL 27 Be a Pro Editor'
def normalize(p):
    p=Path(os.path.abspath(p))
    plain(p)
    if re.fullmatch('BeAPro[0-9]+',p.name):p=p.parent
    for sub in ('_SaveData/PPSA34063','PPSA34063'):
        if (p/sub).is_dir():p=p/sub;break
    plain(p)
    check(p.is_dir() and (p.name=='PPSA34063' or any(re.fullmatch(r'BeAPro\d+',f.name) for f in p.glob('BeAPro*'))),'Choose a Faceoff folder, PPSA34063 or a BeAPro slot.')
    check(not any(k.lower()=='editor backups' for k in p.parts),'Use Backups in the original career to restore a copy.')
    return p

def discover(base):
    for d in (base,*list(base.parents)[:4]):
        p=d/'_SaveData/PPSA34063'
        if p.is_dir():return normalize(p)
    return None

def startup_folder(base):
    """A deliberately chosen folder takes priority. Never silently switch installations."""
    try:
        last=(PREFS/'last-folder.txt').read_text(encoding='utf8').strip()
        if last:
            return normalize(last) if Path(last).is_absolute() else None
    except FileNotFoundError:
        pass
    except (OSError,ValueError):
        return None
    try:return discover(base)
    except (OSError,ValueError):return None

def folder_stamp(root):
    if not root:return ()
    plain(root)
    if not root.is_dir():return None
    rows=[]
    for q in sorted(root.glob('BeAPro*')):
        if not re.fullmatch('BeAPro[0-9]+',q.name):continue
        try:
            plain(q)
            info=[]
            for part in ('DATA','INDEX'):
                st=(q/part).stat(follow_symlinks=False)
                info.append((st.st_size,st.st_mtime_ns,st.st_ino))
            rows.append((q.name,*info))
        except (OSError,ValueError):rows.append((q.name,None))
    return tuple(rows)

def pick():
    import ctypes.wintypes as w
    class Info(ctypes.Structure):
        _fields_=[('owner',w.HWND),('root',ctypes.c_void_p),('name',w.LPWSTR),('title',w.LPCWSTR),('flags',w.UINT),('callback',ctypes.c_void_p),('param',w.LPARAM),('image',ctypes.c_int)]
    shell=ctypes.windll.shell32;ole=ctypes.windll.ole32
    buf=ctypes.create_unicode_buffer(32768)
    display=ctypes.create_unicode_buffer(260)
    shell.SHBrowseForFolderW.restype=ctypes.c_void_p
    info=Info(None,None,ctypes.cast(display,w.LPWSTR),'Choose your Faceoff or Be A Pro save folder',0x51,None,0,0)
    ole.OleInitialize(None)
    try:
        pid=ctypes.c_void_p(shell.SHBrowseForFolderW(ctypes.byref(info)))
        if not pid:return None
        try:return buf.value if shell.SHGetPathFromIDListW(pid,buf) else None
        finally:ole.CoTaskMemFree(pid)
    finally:ole.OleUninitialize()

class Session:
    def __init__(self,root=None,remember=False):
        self.root=normalize(root) if root else None
        self.watched=folder_stamp(self.root);self.pending=False
        self.ids={};self.skip=[];self.current=None;self.remember=remember
        self.update=None
    def call(self,cmd,arg=None):
        try:return dict(ok=True,data=self.dispatch(cmd,arg))
        except Exception as ex:return dict(ok=False,error=str(ex) or 'Could not read this career.')
    def dispatch(self,cmd,arg):
        if cmd=='measure':
            check(arg in ('imperial','metric'),'Choose Imperial or Metric.')
            PREFS.mkdir(parents=True,exist_ok=True)
            (PREFS/'metric').touch() if arg=='metric' else (PREFS/'metric').unlink(missing_ok=True)
            return arg
        if cmd=='preferences':
            return {'units':'metric' if (PREFS/'metric').is_file() else 'imperial','auto':(PREFS/'check-releases').is_file() and bool(updates.REPO),'connected':bool(updates.REPO),'version':updates.VERSION}
        if cmd=='auto':
            check(type(arg)==bool and updates.REPO,'No public feed for this build.')
            PREFS.mkdir(parents=True,exist_ok=True)
            if arg:(PREFS/'check-releases').touch()
            else:(PREFS/'check-releases').unlink(missing_ok=True)
            return arg
        if cmd=='updates':
            self.update=None
            try:self.update=updates.latest()
            except (ValueError,OSError) as ex:
                return {'version':updates.VERSION,'unavailable':str(ex)}
            return self.update
        if cmd=='download':
            check(self.update and self.update.get('new') and arg==self.update['latest'],'Check for updates again.')
            return updates.download(self.update,Path.home()/'Downloads')
        if cmd=='watch':
            if not self.root:return {}
            stamp=folder_stamp(self.root)
            if stamp is None:
                self.pending=False
                return {'missing':True}
            if stamp==self.watched:
                self.pending=False
                return {}
            if stamp!=self.pending:
                self.pending=stamp
                return {}
            lib=scan(self.root)
            if stamp!=folder_stamp(self.root):return {}
            self.watched=stamp;self.pending=False
            ids={s['id']:s['revision'] for s in lib['slots']}
            if self.ids==ids and self.skip==lib['skip']:return {}
            self.ids=ids;self.skip=lib['skip']
            return {'folder':lib}
        if cmd=='scan':
            root=self.root
            if arg=='pick':
                path=pick()
                if not path:return {'cancelled':True}
                root=normalize(path)
            stamp=folder_stamp(root)
            check(stamp is not None,'Save folder unavailable. Choose your save folder again.')
            result=scan(root) if root and root.is_dir() else dict(path=str(root or ''),slots=[],skip=[])
            if arg=='pick' and self.remember:
                PREFS.mkdir(parents=True,exist_ok=True)
                (PREFS/'last-folder.txt').write_text(str(root),encoding='utf8')
            self.watched=stamp;self.pending=False
            self.root=root;self.ids={s['id']:s['revision'] for s in result['slots']};self.skip=result['skip'];self.current=None
            return result
        if cmd=='refresh':
            check(self.root,'Choose your save folder first.')
            s=Session(self.root);lib=s.dispatch('scan',None)
            check(not lib['skip'],'Some slots could not be read. Open the career list and select a readable save.')
            check(lib['slots'],'No regular saves found.')
            newest=max(lib['slots'],key=lambda x:x['stamp'])
            check(sum(x['stamp']==newest['stamp'] for x in lib['slots'])==1,'Several slots share the latest save time. Choose one in the career list.')
            loaded=s.dispatch('load',newest['id'])
            check(scan(self.root)==lib,'NHL saved during refresh. Try again.')
            self.watched=s.watched;self.pending=False;self.skip=s.skip
            self.current=s.current;self.ids=s.ids;self.revision=s.revision
            return dict(folder=lib,id=newest['id'],loaded=loaded)
        if cmd=='load':
            check(arg in self.ids,'Scan this folder first.')
            z=Career(self.root/arg)
            check(z.guard['INDEX']+z.guard['DATA']==self.ids[arg],'NHL updated this slot after scanning. Refresh and choose it again.')
            result=dict(market=z.trade_market(),boards=z.boards,junior=z.junior,contract=z.contract,injured=z.injured,report=z.report(),presets=z.preset('list'),world=z.world,picks=z.picks,fields=z.fields,people=z.people,me=z.me,teams=z.teams,team=z.teams.get(z.p[z.I[z.me]+217],''),original=z.original(z.me),history=z.history(),summaries=z.summaries(),folder=str(backupdir(z.q)),day=z.m['SeasonYear'])
            self.current=z
            self.revision=secrets.token_hex(16)
            result['revision']=self.revision
            return result
        z=self.current;check(z is not None,'Select a career.')
        if cmd=='uniform':
            import base64
            i,side=arg
            check(type(i)==int and (i in z.teams or i==z.world) and side in ('home','away'),'Unknown uniform.')
            file=PREFS/'uniforms'/f'{i}-{side}.png'
            if file.is_file() and file.stat().st_size<2**20:
                raw=file.read_bytes()
                if raw.startswith(b'\x89PNG\r\n\x1a\n'):return 'data:image/png;base64,'+base64.b64encode(raw).decode()
            return None
        if cmd=='checkpoint':return dict(history=z.checkpoint(),summaries=z.summaries())
        if cmd in ('store','read'):return z.preset(cmd,arg)
        if cmd=='player':
            check(type(arg)==int and any(a[0]==arg for a in z.people),'Unknown player.')
            z.player(arg)
            return {k:v for k,v in z.fields.items() if k.startswith(f'p{arg}.')}
        if cmd=='folder':
            path=backupdir(z.q)
            if path.is_dir():os.startfile(path)
            return
        if cmd in ('save','restore'):
            check(arg.get('revision')==self.revision and arg['id']==z.q.name and arg['confirm'] is True,'Select your save again.')
            if cmd=='restore':check(arg.get('backup') in z.history(),'Choose a backup.')
            result=z.commit(changes=arg['edits']) if cmd=='save' else z.commit(restore=arg['backup'])
            self.current=None
            return result
        raise ValueError('Unknown action.')

def serve(session):
    token=secrets.token_hex(24)
    lock=threading.Lock()
    class Bridge(BaseHTTPRequestHandler):
        def log_message(self,*a):pass
        def send(self,data,mime):
            self.send_response(200)
            for k,v in [('Content-Type',mime),('Cache-Control','no-store'),('X-Frame-Options','DENY'),('Referrer-Policy','no-referrer'),('X-Content-Type-Options','nosniff'),('Content-Length',str(len(data)))]:self.send_header(k,v)
            self.end_headers();self.wfile.write(data)
        def do_GET(self):
            if self.headers.get('Host')!=host or self.path!='/'+token:return self.send_error(404)
            server.last=time.monotonic()
            self.send((HOME/'index.html').read_bytes(),'text/html; charset=utf-8')
        def do_POST(self):
            if self.path!='/'+token or self.headers.get('Host')!=host or self.headers.get('Origin')!=origin or self.headers.get('Content-Type')!='application/json':return self.send_error(403)
            try:
                n=int(self.headers['Content-Length'])
                if not 0<n<512000:raise ValueError()
                cmd,arg=json.loads(self.rfile.read(n))
            except Exception:return self.send_error(400)
            server.last=time.monotonic()
            if cmd in ('ping','close'):response={'ok':True}
            else:
                with lock:response=session.call(cmd,arg)
            server.last=time.monotonic()-(174 if cmd=='close' else 0)
            self.send(json.dumps(response).encode(),'application/json')
    server=ThreadingHTTPServer(('127.0.0.1',0),Bridge)
    server.daemon_threads=False
    host='127.0.0.1:'+str(server.server_port)
    origin='http://'+host
    server.last=time.monotonic();server.timeout=2
    return server,origin+'/'+token

def main():
    parser=argparse.ArgumentParser()
    group=parser.add_mutually_exclusive_group()
    group.add_argument('--save-dir',type=Path)
    group.add_argument('--faceoff-dir',type=Path)
    parser.add_argument('--self-test',action='store_true')
    args=parser.parse_args()
    root=args.save_dir or args.faceoff_dir
    if args.self_test:
        s=Session(root)
        lib=s.dispatch('scan',None)
        if root and (lib['skip'] or not lib['slots']):raise ValueError('Missing or unreadable test slot.')
        for row in lib['slots']:s.dispatch('load',row['id'])
        assert (HOME/'index.html').exists()
        return
    if not root:root=startup_folder(HOME)
    server,url=serve(Session(root,True))
    with server:
        for var in ('ProgramFiles(x86)','ProgramFiles','LOCALAPPDATA'):
            edge=Path(os.environ.get(var,'C:/Program Files'))/'Microsoft/Edge/Application/msedge.exe'
            if edge.is_file():
                subprocess.Popen([str(edge),'--app='+url,'--window-size=1320,860'])
                break
        else:webbrowser.open(url)
        while time.monotonic()-server.last<180:server.handle_request()

if __name__=='__main__':
    try:main()
    except Exception as ex:
        if '--self-test' in sys.argv:raise
        ctypes.windll.user32.MessageBoxW(0,str(ex),'NHL 27 Be a Pro Editor',16)
