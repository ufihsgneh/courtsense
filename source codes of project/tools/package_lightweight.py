"""Allowlisted playback release, excluding research data and GPU checkpoints by default."""
import argparse,json,sys,tarfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from backend.runtime import ROOT
from backend.answer_bank import bank_status

REQUIRED=['backend','frontend/dist','config','requirements-lightweight.txt','run.py',
          'LIGHTWEIGHT_DEPLOYMENT.md','VIEWING_METRICS.md',
          'tools/service_control.py','tools/export_viewing_metrics.py','tools/build_answer_library.py','tools/package_lightweight.py',
          'generated/catalog.json','generated/answers','generated/media','generated/hls',
          'generated/events','generated/gestures','generated/people-chunks','generated/evidence','generated/gesture-clips']

def release_files(legacy_people=False):
    paths=list(REQUIRED)+['models/faster-whisper-small']
    if legacy_people:paths.append('generated/people')
    files=[]
    for name in paths:
        path=ROOT/name
        if not path.exists():raise RuntimeError('Missing runtime asset: '+name)
        candidates=sorted(path.rglob('*')) if path.is_dir() else [path]
        for f in candidates:
            if not f.is_file():continue
            rel=f.relative_to(ROOT)
            if any(part in ('__pycache__','.cache') for part in rel.parts) or f.suffix in ('.pyc','.pyo'):continue
            files.append(f)
    return files

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output');p.add_argument('--dry-run',action='store_true');p.add_argument('--legacy-people',action='store_true');args=p.parse_args()
    if not bank_status().get('ready'):raise SystemExit('Build the current answer library before packaging.')
    # Never copy a live SQLite/WAL file with tar. Research logs have an independent backup/export workflow.
    files=release_files(legacy_people=args.legacy_people)
    report={'profile':'lightweight','file_count':len(files),'source_bytes':sum(f.stat().st_size for f in files),
            'speech_model':'Whisper small CPU/INT8','gpu_weights_included':False,'research_logs_included':False,
            'manifest':[str(f.relative_to(ROOT)) for f in files]}
    if args.dry_run:print(json.dumps({k:v for k,v in report.items() if k!='manifest'},indent=2));return
    if not args.output:raise SystemExit('--output is required unless --dry-run')
    target=Path(args.output).resolve()
    if target.exists():raise SystemExit('Refusing to overwrite '+str(target))
    target.parent.mkdir(parents=True,exist_ok=True)
    partial=target.with_suffix(target.suffix+'.partial')
    try:
        with tarfile.open(partial,'w:gz',compresslevel=1,dereference=True) as archive:
            for f in files:archive.add(f,arcname='courtsense-lightweight/'+str(f.relative_to(ROOT)),recursive=False)
        partial.replace(target)
        target.with_suffix(target.suffix+'.manifest.json').write_text(json.dumps(report,indent=2))
    except BaseException:
        partial.unlink(missing_ok=True);raise
    print(json.dumps({k:v for k,v in report.items() if k!='manifest'}|{'output':str(target),'archive_bytes':target.stat().st_size},indent=2))
if __name__=='__main__':main()
