"""Hash the locally releasable inputs, code and evidence; no private source archives."""
import argparse
import hashlib
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'risultati/CICLO-06'
MANIFEST=OUT/'impronte.json'


def files():
    code=[p for p in (ROOT/'lean/ciclo06').iterdir() if p.suffix in ('.py','.cpp')]
    reports=[p for p in OUT.rglob('*') if p.is_file() and p!=MANIFEST]
    tests=[*(ROOT/'tests').glob('test_ciclo06_*.py'),ROOT/'tests/test_swing06.py']
    units=list((ROOT/'ops').glob('*.service.d/z-ciclo06-*.conf'))
    return sorted(code+reports+tests+units)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--write',action='store_true')
    args=parser.parse_args()
    data={'parent':'d3cae13126918d859d894b14dc41bf3465f6fffb','sha256':{}}
    for p in files():
        data['sha256'][str(p.relative_to(ROOT))]=hashlib.sha256(p.read_bytes()).hexdigest()
    if args.write:
        MANIFEST.write_text(json.dumps(data,indent=2)+'\n')
    if json.loads(MANIFEST.read_bytes())!=data:raise ValueError('Manifest differs')
    print(len(data['sha256']),'verified files')


if __name__=='__main__':main()
