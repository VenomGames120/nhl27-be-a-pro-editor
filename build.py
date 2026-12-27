"""Build the portable Windows x64 release using CPython 3.12 and python-lz4."""
import hashlib, os, platform, re, shutil, subprocess, sys, tempfile, zipfile
from pathlib import Path
from importlib.metadata import distribution
import lz4
root=Path(__file__).resolve().parent
app=root/'editor'
version=(app/'VERSION').read_text().strip()
repo=os.environ.get('GITHUB_REPOSITORY','')
if repo and not re.fullmatch(r'[\w.-]+/[\w.-]+',repo):raise ValueError('Invalid repository.')
assert sys.platform=='win32' and sys.version_info[:2]==(3,12) and sys.maxsize>2**32 and lz4.__version__=='4.4.5'
assert re.fullmatch(r'\d+\.\d+\.\d+',version)
if os.getenv('GITHUB_REF_TYPE')=='tag':assert os.getenv('GITHUB_REF_NAME')=='v'+version
prefix=Path(sys.base_prefix)
output=root/'dist';output.mkdir(exist_ok=True)
zipfile_name=output/f'NHL27-Be-a-Pro-Editor-{version}-windows.zip'
def put(src,dst):
    dst.parent.mkdir(exist_ok=True,parents=True)
    shutil.copyfile(src,dst)
with tempfile.TemporaryDirectory() as d:
    work=Path(d);base=work/'app';rt=base/'runtime'
    for n in ['app.py','desk.py','league.py','slot.py','updates.py','index.html','faces.json','settings.json','layout.json','VERSION']:
        put(app/n,base/'editor'/n)
    (base/'editor/repository.txt').write_text(repo)
    put(root/'README.md',base/'README.txt')
    put(root/'LICENSE-LZ4.txt',base/'licenses/LZ4.txt')
    put(prefix/'LICENSE.txt',base/'licenses/Python.txt')
    for n in ['python312.dll','python3.dll','pythonw.exe','vcruntime140.dll','vcruntime140_1.dll']:
        if (prefix/n).is_file():put(prefix/n,rt/n)
    for n in ['_bz2.pyd','_ctypes.pyd','_decimal.pyd','_hashlib.pyd','_lzma.pyd','_queue.pyd','_socket.pyd','_ssl.pyd','_uuid.pyd','libcrypto-3.dll','libffi-8.dll','libssl-3.dll','pyexpat.pyd','select.pyd','unicodedata.pyd']:
        put(prefix/'DLLs'/n,rt/n)
    lib=prefix/'Lib'
    with zipfile.ZipFile(rt/'stdlib.zip','w',compression=zipfile.ZIP_DEFLATED) as z:
        for p in lib.iterdir():
            if p.suffix=='.py':z.write(p,p.name)
            elif p.name in {'encodings','collections','email','html','http','importlib','json','logging','urllib','xml','ctypes','re','zipfile','tomllib','concurrent','unittest'}:
                for f in p.rglob('*.py'):
                    if 'test' not in f.parts:z.write(f,f.relative_to(lib))
    (rt/'python312._pth').write_text('stdlib.zip\n.\n..\\editor\n',encoding='ascii')
    pkg=Path(lz4.__file__).parent
    for f in pkg.rglob('*'):
        if f.suffix in ('.py','.pyd') and 'block' not in f.parts:put(f,rt/'lz4'/f.relative_to(pkg))
    dist=distribution('lz4')
    license_file=next(f for f in dist.files if str(f).lower().endswith('/license'))
    put(dist.locate_file(license_file),base/'licenses/python-lz4.txt')
    launcher=work/'Launcher.cs'
    launcher.write_text((root/'Launcher.cs').read_text().replace('"1.0.0.0"','"'+version+'.0"'))
    exe=base/'NHL27-Be-a-Pro-Editor.exe'
    icon=work/'editor.ico'
    csc=Path(os.environ['SystemRoot'])/'Microsoft.NET/Framework64/v4.0.30319/csc.exe'
    builder=work/'IconBuilder.exe'
    subprocess.run([str(csc),'/nologo','/reference:System.Drawing.dll','/out:'+str(builder),str(root/'Icon.cs')],check=True)
    subprocess.run([str(builder),str(icon)],check=True)
    subprocess.run([str(csc),'/nologo','/target:winexe','/win32icon:'+str(icon),'/platform:x64','/reference:System.Windows.Forms.dll','/out:'+str(exe),str(launcher)],check=True)
    subprocess.run([str(exe),'--self-test'],check=True,timeout=30,cwd=work)
    with zipfile.ZipFile(zipfile_name,'w',compression=zipfile.ZIP_DEFLATED) as z:
        for f in sorted(base.rglob('*')):
            if f.is_file():z.write(f,f.relative_to(base))
digest=hashlib.sha256(zipfile_name.read_bytes()).hexdigest()
Path(str(zipfile_name)+'.sha256').write_text(digest+'  '+zipfile_name.name+'\n',encoding='ascii')
print(zipfile_name.name,zipfile_name.stat().st_size,digest)
