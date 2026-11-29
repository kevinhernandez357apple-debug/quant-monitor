"""Index studies separately from wallets, replicas, fee assumptions and prior vintages."""
from .integrate import OUT,load
from lean.multi03.core import save,sha

KINDS={
 'SWING-01':'Eight instrument/timeframe groups, ten active families each. Parents and passive controls included.',
 'SWING-TIER':'Fee and sizing reruns for the crypto finalists; same signal identities as SWING-01.',
 'SWING-TIER-ALL':'Other crypto signal identities transferred from SWING-01, plus matched PAC controls.',
 'PAC':'Physical ETF controls, monthly relative performance and past realized variance.',
 'PAC-B':'Single change to the defensive sleeve, one delayed-execution scenario and parent/passive controls.',
 'INTRADAY-01':'Three timing rules on four products; fee scenarios and venue replicas are distinct account rows.',
 'SCALP-01':'Twelve inherited rules; four sizes, matched feeds, fee attribution and negative controls.',
 'GOLD-M15-RETEST-01':'Four causal long/short rules from the picture and stated retest specifications; three clocks, two original feeds.',
 'GOLD-DIREZIONI':'Four buy-only versions on independently re-sized wallets; same gold signals, opposite side disabled.'}


def build(out=OUT):
    study=load(out/'indice.json')
    rows=load(out/'conti.json.gz')
    bins={}
    for lane,metadata in study['campaigns'].items():
        group=[r for r in rows if r['lane']==lane]
        signatures=sorted({(r['asset'],r['timeframe'],r['rule'],bool(r['is_passive'])) for r in group})
        candidates=sorted([*(out/lane).glob('*protocollo*.json'),*(out/lane).glob('*prereg*.json')])
        bins[lane]=dict(interpretation=KINDS[lane],wallets=metadata['accounts'],curves=metadata['curve_count'],
            signals_plus_controls=signatures,protocols={p.name:sha(p) for p in candidates},
            periods=sorted({(r['start'],r['end']) for r in group}),input_sha=study['sources'][lane])
    save(out/'registro.json',dict(base=load(OUT/'protocollo.json')['local_base'],previous='../CICLO-06/README.md',
         previous_public_checkpoint='d3cae13126918d859d894b14dc41bf3465f6fffb',
         frozen_before_execution=sha(OUT/'protocollo.json'),scenario_rows=len(rows),series=sum(x['curves'] for x in bins.values()),
         studies=bins,next='LOTTO-SUCCESSIVO/protocollo.json',future_accounts='PROSPETTICO/README.md'))


if __name__=='__main__':build()
