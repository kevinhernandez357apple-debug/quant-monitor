"""Refresh published local views once per changed input set on the existing research timer."""
from datetime import datetime, timezone
import fcntl
import hashlib
import json
import os
from pathlib import Path
import tempfile

from lean.ciclo07 import dashboard, etf, integrate, report, registry
from lean.multi03.core import save,sha

ROOT=etf.ROOT
OUT=integrate.OUT
LOCAL=etf.DATA/'campagna07/indice'
FILES=('inferenza.json.gz','walk-forward.json','indice.json','conti.json.gz','conti-e-profitti.csv',
       'registro.json','obiettivi.json','obiettivi.md','classifiche.md','dashboard.html')


def inputs():
    paths=[OUT/'protocollo.json',*sorted(Path(__file__).parent.glob('dashboard*')),
           *[Path(m.__file__) for m in (etf,integrate,report,registry)],Path(__file__)]
    for lane in integrate.LANES:
        paths.extend(p for p in sorted((OUT/lane).iterdir()) if p.is_file())
    return {str(p.relative_to(ROOT)):sha(p) for p in sorted(set(paths))}


def main():
    LOCAL.mkdir(mode=0o700,parents=True,exist_ok=True)
    with (LOCAL/'lock').open('a') as handle:
        fcntl.flock(handle,fcntl.LOCK_EX)
        digest=hashlib.sha256(json.dumps(inputs(),sort_keys=True).encode()).hexdigest()
        receipt=LOCAL/'ricevuta.json'
        if receipt.exists():
            prior=json.loads(receipt.read_bytes())
            if (prior['inputs']==digest and all(p.is_file() and sha(p)==prior['outputs'][p.name] for p in map(lambda n:OUT/n,FILES))):
                return
        started=datetime.now(timezone.utc).isoformat()
        with tempfile.TemporaryDirectory(dir=OUT,prefix='.rebuild-') as tmp:
            stage=Path(tmp)
            for lane in integrate.LANES:(stage/lane).symlink_to(OUT/lane,target_is_directory=True)
            integrate.OUT=report.OUT=stage
            try:
                integrate.run()
                report.run()
                registry.build(stage)
                sizes=dashboard.build(stage)
            finally:
                integrate.OUT=report.OUT=OUT
            if digest!=hashlib.sha256(json.dumps(inputs(),sort_keys=True).encode()).hexdigest():
                raise RuntimeError('Input changed during build')
            outputs={name:sha(stage/name) for name in FILES}
            for name in FILES:os.replace(stage/name,OUT/name)
        save(receipt,dict(inputs=digest,outputs=outputs,started=started,finished=datetime.now(timezone.utc).isoformat(),
                          invocation=os.getenv('INVOCATION_ID','interactive'),**sizes))


if __name__=='__main__':main()
