"""Verifica pacchetto e, con --dati, ripete i quattro scenari sullo snapshot."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

root = Path(__file__).resolve().parent
p = argparse.ArgumentParser()
p.add_argument('--dati', type=Path, help='cartella contenente GLOBAL.csv e NASDAQ100.csv')
args = p.parse_args()
receipt = json.loads((root / 'ricevuta.json').read_text())
for name, expected in receipt['portable_sha256'].items():
    if hashlib.sha256((root / name).read_bytes()).hexdigest() != expected:
        sys.exit(f'Integrità fallita per {name}')
results = json.loads((root / 'risultati.json').read_text())
if args.dati:
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        for name in ('studio.py', 'proposal.json'):
            shutil.copyfile(root / name, folder / name)
        spec = json.loads((root / 'prereg.json').read_text())
        spec['dati'] = str(args.dati.resolve())
        (folder / 'prereg.json').write_text(json.dumps(spec))
        run = json.loads(subprocess.check_output([sys.executable, 'studio.py'], cwd=folder))
        if run['scenari'] != results['scenari'] or run['verdetto'] != results['verdetto']:
            sys.exit('Risultati diversi dal pacchetto')
        print('Replica economica verificata per tutti e quattro gli scenari.')
print('Integrità verificata.')
