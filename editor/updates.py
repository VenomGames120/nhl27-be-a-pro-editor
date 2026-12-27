"""Public GitHub Releases. Manual only. Never run or extract a downloaded file."""
import json, re, urllib.request, urllib.error, hashlib, tempfile, os
from pathlib import Path

HOME=Path(__file__).resolve().parent
VERSION=(HOME/'VERSION').read_text().strip()
REPO=(HOME/'repository.txt').read_text().strip() if (HOME/'repository.txt').is_file() else ''
LIMIT=100*1024**2

def version(s):
    if not re.fullmatch(r'v?(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)',s):
        raise ValueError("Expected a stable release version.")
    return tuple(map(int,s.lstrip('v').split('.')))

def describe(data):
    tag=data.get('tag_name','')
    if data.get('draft') or data.get('prerelease'):raise ValueError("No stable release found.")
    new=version(tag)>version(VERSION)
    item={'version':VERSION,'latest':tag,'new':new,'notes':str(data.get('body') or '')[:3000]}
    if not new:return item
    name='NHL27-Be-a-Pro-Editor-'+tag.lstrip('v')+'-windows.zip'
    url=f'https://github.com/{REPO}/releases/download/{tag}/{name}'
    files=[a for a in data.get('assets',[]) if a.get('name')==name and a.get('browser_download_url')==url]
    if len(files)!=1 or not re.fullmatch(r'sha256:[0-9a-f]{64}',files[0].get('digest') or '') or not 0<files[0]['size']<=LIMIT:
        raise ValueError('The Windows download or its checksum is missing. Wait for the release to finish.')
    return dict(item,url=url,name=name,size=files[0]['size'],sha=files[0]['digest'][7:])

def latest():
    if not re.fullmatch(r'[A-Za-z0-9_-]+/[A-Za-z0-9_.-]+',REPO):
        return {'version':VERSION,'preview':True}
    req=urllib.request.Request(f'https://api.github.com/repos/{REPO}/releases/latest',headers={'User-Agent':'NHL27-Be-a-Pro-Editor/'+VERSION,'Accept':'application/vnd.github+json'})
    try:
        with urllib.request.urlopen(req,timeout=10) as r:return describe(json.loads(r.read(1024**2)))
    except urllib.error.HTTPError as ex:
        if ex.code==404:raise ValueError('No published release is available for this build.')
        raise ValueError('GitHub is unavailable. Try again later.')
    except OSError:raise ValueError('Could not reach GitHub. You can still edit offline.')

def download(info,directory,opener=urllib.request.urlopen):
    directory.mkdir(exist_ok=True,parents=True)
    dest=directory/info['name']
    if dest.exists():
        if dest.stat().st_size==info['size'] and hashlib.sha256(dest.read_bytes()).hexdigest()==info['sha']:return str(dest)
        raise ValueError('A different file already has that name. Move it first.')
    with tempfile.TemporaryDirectory(dir=directory) as tmp:
        part=Path(tmp)/'download.part'
        size=0
        h=hashlib.sha256()
        with opener(info['url'],timeout=20) as r,part.open('xb') as out:
            while block:=r.read(262144):
                size+=len(block)
                if size>info['size']:raise ValueError('Unexpected download size.')
                h.update(block)
                out.write(block)
        if size!=info['size'] or h.hexdigest()!=info['sha']:raise ValueError('Update verification failed. The download was discarded.')
        os.link(part,dest)
    return str(dest)
