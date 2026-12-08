"""Explicit loopback-only lifecycle. No automatic restart, no development web server."""
import argparse,json,os,signal,socket,subprocess,sys,time,urllib.request
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'generated';OUT.mkdir(exist_ok=True)
def processes():
    items=[]
    for entry in Path('/proc').iterdir():
        if not entry.name.isdigit():continue
        try:
            if Path(os.readlink(entry/'cwd')).resolve()!=ROOT:continue
            cmd=(entry/'cmdline').read_bytes().replace(b'\0',b' ').decode()
            if ' -m uvicorn backend.' not in cmd:continue
            items.append({'pid':int(entry.name),'command':cmd})
        except (OSError,PermissionError):pass
    return items
def stop():
    items=processes()
    for item in items:
        try:os.kill(item['pid'],signal.SIGTERM)
        except ProcessLookupError:pass
    deadline=time.monotonic()+12
    while processes() and time.monotonic()<deadline:time.sleep(.2)
    remaining=processes()
    if remaining:raise RuntimeError('Processes did not stop: '+str(remaining))
    (OUT/'service-state-v4.json').write_text(json.dumps({'running':False,'processes':[],'stopped_at':time.time()}))
    print(json.dumps({'running':False,'stopped':items}))
def start(args):
    if processes():raise RuntimeError('A project service is already running; inspect status first')
    use_models=args.profile=='full' and not args.without_model
    from backend.answer_bank import bank_status
    if not use_models and not bank_status().get('ready'):
        raise RuntimeError('Answer library is missing or stale. Run python tools/build_answer_library.py first.')
    ports=[args.port]+([8011] if use_models else [])
    for port in ports:
        with socket.socket() as sock:
            sock.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)
            sock.bind(('127.0.0.1',port))
    specs=[('backend','backend.main:app',args.port)]
    if use_models:specs.insert(0,('model','backend.model_server:app',8011))
    started=[]
    try:
        for name,app,port in specs:
            env=dict(os.environ,MODEL_URL='http://127.0.0.1:8011',SPEECH_GPU=args.speech_gpu if use_models else '0',WARM_SPEECH='1' if use_models else '0',COURTSENSE_PROFILE='full' if use_models else 'lightweight',HF_HUB_OFFLINE='1')
            if not use_models:
                env.update({key:'2' for key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS')})
            if name=='model':env['CUDA_VISIBLE_DEVICES']=args.vision_gpu
            nvidia=Path(sys.executable).resolve().parents[1]/'lib/python3.11/site-packages/nvidia'
            env['LD_LIBRARY_PATH']=os.pathsep.join([str(nvidia/'cublas/lib'),str(nvidia/'cudnn/lib'),env.get('LD_LIBRARY_PATH','')])
            with (OUT/f'{name}-v4.log').open('ab') as log:
                proc=subprocess.Popen([sys.executable,'-m','uvicorn',app,'--host','127.0.0.1','--port',str(port)],cwd=ROOT,env=env,stdout=log,stderr=log,stdin=subprocess.DEVNULL,start_new_session=True)
            started.append({'name':name,'pid':proc.pid,'port':port})
        (OUT/'service-state-v4.json').write_text(json.dumps({'running':True,'processes':started}))
        opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
        for _ in range(120):
            for p in started:os.kill(p['pid'],0)
            try:
                with opener.open(f'http://127.0.0.1:{args.port}/health',timeout=2) as r:health=json.load(r)
                if not use_models:print(json.dumps({'ready':True,'profile':'lightweight','answer_bank':health.get('answer_bank'),'speech':'lazy CPU/INT8 small','processes':started}));return
                with opener.open('http://127.0.0.1:8011/health',timeout=2) as r:model=json.load(r)
                if model.get('ready') and health.get('speech_loaded'):print(json.dumps({'ready':True,'processes':started}));return
            except Exception:pass
            time.sleep(1)
        raise RuntimeError('Startup timed out; inspect generated/*-v4.log')
    except BaseException:
        stop();raise
if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('command',choices=['start','stop','status']);parser.add_argument('--port',type=int,default=8010);parser.add_argument('--profile',choices=['lightweight','full'],default='lightweight');parser.add_argument('--without-model',action='store_true',help='Compatibility alias for lightweight playback');parser.add_argument('--vision-gpu',default='4');parser.add_argument('--speech-gpu',default='4');args=parser.parse_args()
    if args.command=='stop':stop()
    elif args.command=='start':start(args)
    else:print(json.dumps({'running':bool(processes()),'processes':processes()}))
