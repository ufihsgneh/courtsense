"""Train on explicitly named numeric CSVs, avoiding ambiguous combined labels."""
import concurrent.futures
import csv
import hashlib
import io
import json
import subprocess
import urllib.parse
from pathlib import Path

import numpy as np

ROOT=Path(__file__).resolve().parents[1]
REPO='boyleerock/Basketball-referees-foul-gesture-recognition-system'
FILES=[('none.csv',0),('blocking.csv',1),('holding.csv',2),('pushing.csv',3),('offensive foul.csv',4)]


def fetch(item):
    name,label=item;folder=ROOT/'generated'/'gesture-data';folder.mkdir(parents=True,exist_ok=True)
    path=folder/name
    if not path.exists() or path.stat().st_size<10000:
        url=f'https://api.github.com/repos/{REPO}/contents/foul_csv/'+urllib.parse.quote(name)
        temp=path.with_suffix('.part')
        subprocess.run(['curl','--http1.1','--compressed','-fLsS','--retry','3','--max-time','180',
            '-H','Accept: application/vnd.github.raw+json',url,'-o',str(temp)],check=True)
        temp.replace(path)
    rows=list(csv.DictReader(io.StringIO(path.read_text())))
    columns=[side+'_'+joint+'_'+axis for side in ['RIGHT','LEFT'] for joint in ['SHOULDER','ELBOW','WRIST'] for axis in ['x','y']]
    features=np.array([[float(row[c]) for c in columns] for row in rows],dtype=np.float32)
    if not np.isfinite(features).all():raise ValueError('Invalid training features')
    if set(int(row['target']) for row in rows)!={label}:raise ValueError('Unexpected label in named CSV')
    return features,np.full(len(rows),label,dtype=np.int32),{'file':name,'rows':len(rows),'sha256':hashlib.sha256(path.read_bytes()).hexdigest()}


def main():
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as executor:results=list(executor.map(fetch,FILES))
    np.savez_compressed(ROOT/'models'/'gesture-training.npz',features=np.concatenate([r[0] for r in results]),labels=np.concatenate([r[1] for r in results]))
    meta={'source':'https://github.com/'+REPO,'features':'12 normalized shoulder/elbow/wrist coordinates relative to nose, scaled by shoulder distance',
          'files':[r[2] for r in results],'labels':{'0':'neutral','1':'blocking','2':'holding','3':'pushing','4':'offensive_foul'}}
    (ROOT/'generated'/'gesture-training-source.json').write_text(json.dumps(meta,indent=2));print(meta,flush=True)


if __name__=='__main__':main()
