"""Install pinned browser gaze assets; verify every model/runtime file by SHA-256."""
import hashlib,io,json,tarfile,urllib.request
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];PUBLIC=ROOT/'frontend/public'
config=json.loads((ROOT/'config/gaze-model.json').read_text());files=config['sha256']
def valid(path,digest):return path.exists() and hashlib.sha256(path.read_bytes()).hexdigest()==digest
def save(path,data,digest):
    if hashlib.sha256(data).hexdigest()!=digest:raise ValueError('Checksum mismatch: '+str(path))
    path.parent.mkdir(parents=True,exist_ok=True);temp=path.with_suffix(path.suffix+'.partial');temp.write_bytes(data);temp.replace(path)
needed=[name for name,digest in files.items() if not valid(PUBLIC/name,digest)]
if any('/ort/' in name for name in needed):
    with urllib.request.urlopen('https://registry.npmjs.org/onnxruntime-web/-/onnxruntime-web-1.22.0.tgz',timeout=120) as response:archive=tarfile.open(fileobj=io.BytesIO(response.read()),mode='r:gz')
    for name in needed:
        if '/ort/' in name:save(PUBLIC/name,archive.extractfile('package/dist/'+Path(name).name).read(),files[name])
for name in needed:
    if '/gaze/' in name:
        with urllib.request.urlopen(config['model_source'],timeout=120) as response:save(PUBLIC/name,response.read(),files[name])
print('Verified',len(files),'browser gaze assets')
