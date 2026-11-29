"""Offline explorer for CICLO-08. Run from repo root after lean.ciclo08.integrate."""
from __future__ import annotations
import argparse
import base64
import csv
import gzip
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import tempfile

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'risultati/CICLO-08'
UI=Path(__file__).parent
FIELDS='key lane version asset rule tf product venue start end initial cost cap is_control sample final cash_final own_final total_return_pct excess_own_usd dd dd_daily dd_intraday_bound dd_intratrade_upper within_dd_upper closed orders closed_day closed_week days weeks positive_days negative_days zero_days mean_day mean_win_day mean_loss_day worst_day net_per_trade exposure fees spread slippage financing fx_cost conversion_costs fx_conversion_initial fx_terminal_reserve realized unrealized charges standard_week_trades vt_final excess_vt_usd gross_mid effective_fee_bp turnover_usd turnover p_congiunta p_holm beats_both positive_expectancy_observed'.split()
EXTRA=['duration','reference','type','regimes']
def load(path):
    raw=path.read_bytes()
    return json.loads(gzip.decompress(raw) if path.suffix=='.gz' else raw)
def pack(obj):
    raw=json.dumps(obj,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode()
    return base64.b64encode(gzip.compress(raw,compresslevel=6,mtime=0)).decode()
def eligible(r):
    if r['lane']!='SWING':return True
    return bool(r.get('primary_cap')) and ((r['asset'] in ('BTC','ETH') and r['version']=='minimi-') or (r['asset']=='GOLD_ETC' and r['version']=='principale'))
def first(r,*keys):
    return next((r[k] for k in keys if r.get(k) is not None),None)
def compact(x):
    if isinstance(x,float):return round(x,8) if math.isfinite(x) else None
    return x
def duration(r):
    hold=first(r,'mean_duration_minutes')
    if hold is not None:return hold
    target=first(r,'duration_days','mean_hold_days')
    if target is not None:return target*1440
    if r.get('holding_hours') and r.get('closed') and not r.get('remaining_qty'):
        return 60*r['holding_hours']/r['closed']
    return None
def category(r):
    if 'SWING' in r['lane']:return 'Swing'
    if r['lane']=='CRYPTO' and r['rule']=='IMB1':return 'Scalping'
    return 'Intraday'
def build():
    idx=load(OUT/'indice.json');raw=load(OUT/'conti.json.gz')
    if idx['accounts']!=len(raw):raise ValueError('Regenerate the integrated index')
    rows=[r for r in raw if eligible(r)]
    with (OUT/'tabella-conti.csv').open() as f:
        published={r['key'] for r in csv.DictReader(f)}
    if published!={r['key'] for r in raw}:raise ValueError('Index and account CSV disagree')
    if len(published)!=len(raw):raise ValueError('Duplicate account')
    # Read the public canonical phase table. Never substitute a different account's phase buckets.
    visible={r['key']:r for r in rows};phases={}
    def val(r,*keys):
        for k in keys:
            if r.get(k) not in (None,''):return compact(float(r[k]))
        return None
    with (OUT/'regimi.csv').open() as f:
        for phase in csv.DictReader(f):
            k=phase['key']
            if k not in visible or phase['regime'] not in ('bull','bear','sideways','unknown','warmup'):continue
            phases.setdefault(k,[]).append([phase['regime'],val(phase,'days','eligible_days'),
                val(phase,'net','usd','net_usd','pnl'),val(phase,'closed'),val(phase,'fees_usd','fees'),val(phase,'spread'),val(phase,'slippage'),
                val(phase,'financing'),val(phase,'impact_or_fx_usd'),val(phase,'exposure')])
    # NAV uses ten-thousandths of one USD. Deduplication is lossless at that precision.
    dcache={};vcache={};date_arrays=[];series=[];traces={}
    def days(ds):
        key=tuple(ds)
        if key not in dcache:dcache[key]=len(date_arrays);date_arrays.append(ds)
        return dcache[key]
    def nums(values):
        prev=0;diff=[]
        for v in values:
            j=round(v*10000);diff.append(j-prev);prev=j
        fp=hashlib.sha256(json.dumps(diff,separators=(',',':')).encode()).digest()
        if fp not in vcache:vcache[fp]=len(series);series.append(diff)
        return vcache[fp]
    for rel,digest in idx['files'].items():
        if not rel.endswith('curves.json.gz'):continue
        lane,name=rel.split('/');ver=name[:-len('curves.json.gz')] or 'principale'
        if not any(r['lane']==lane and r['version']==ver for r in rows):continue
        f=OUT/rel
        if hashlib.sha256(f.read_bytes()).hexdigest()!=digest:raise ValueError(('Stale index',rel))
        for k,c in load(f).items():
            g='::'.join([lane,ver,k]);r=visible.get(g)
            if r is None:continue
            ds=c['dates'];nav=c['nav'];own=c['own_nav']
            if len(set(ds))!=len(ds) or ds!=sorted(ds) or len(ds)!=len(nav) or len(ds)!=len(own):raise ValueError(g)
            if abs(nav[-1]-r['final'])>.015 or abs(own[-1]-r['own_final'])>.015:raise ValueError(('Endpoint',g))
            traces[g]=[days(ds),nums(nav),nums(own)]
    accounts=[]
    for r in rows:
        accounts.append([compact(r.get(k)) for k in FIELDS]+[compact(duration(r)),r['key'] in traces,category(r),phases.get(r['key'],[])])
    shell=(UI/'view_shell.html').read_text();style=(ROOT/'lean/ciclo07/dashboard.css').read_text()+(UI/'view.css').read_text()
    supplements={
        'OTC':['README.md','fills.json.gz','verifica.json','attribuzione-precedente.json'],
        'EVENTI':['README.md','calendario-fed.json','fills.json.gz','controlli.json','verifica.json'],
        'CRYPTO':['README.md','verifica.json','costi-regimi.json.gz','ricevute.json'],
        'SWING':['README.md','cicli.json.gz','minimi-cicli.json.gz','minimi-controlli.json.gz','minimi-protocollo.json','minimi-ricevuta.json'],
        'ORO-SWING':['orders.json.gz','protocollo.json','verifica.json']}
    links={lane:[lane+'/'+name for name in names if (OUT/lane/name).is_file()] for lane,names in supplements.items()}
    shape=dict(accountCount=len(raw),shown=len(rows),curveCount=len(traces),lanes=idx['counts'],tested=idx['testable'],minAdjusted=idx['min_adjusted'],
               fields=FIELDS+EXTRA,rows=accounts,files=idx['files'],links=links)
    for a,b in [('__STYLE__',style),('__SCRIPT__',(UI/'view.js').read_text()),('__DB__',pack(shape)),('__NAV__',pack(dict(dates=date_arrays,series=series,traces=traces)))]:
        shell=shell.replace(a,b)
    dst=OUT/'dashboard.html';tmp=dst.with_suffix('.html.tmp');tmp.write_text(shell);tmp.replace(dst)
    return dict(all=len(raw),visible=len(rows),charts=len(traces),size=dst.stat().st_size)
def browser_test():
    spec=importlib.util.spec_from_file_location('offline_chromium',ROOT/'tests/test_ciclo07_dashboard.py')
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    with tempfile.TemporaryDirectory() as profile:
        b=module.Browser(profile)
        try:
            b.call('Network.enable');b.call('Network.emulateNetworkConditions',dict(offline=True,latency=0,downloadThroughput=0,uploadThroughput=0))
            b.call('Page.navigate',{'url':(OUT/'dashboard.html').as_uri()});b.until("document.documentElement?.dataset.ready==='yes'")
            result=b.js("""(async()=>{
              const test=(v,msg)=>{if(!v)throw Error(msg);};
              const set=(id,v)=>{const n=el(id);n.value=v;n.dispatchEvent(new Event('change'));};
              const wait=()=>new Promise(r=>setTimeout(r,30));
              for(const k of ['Intraday','Scalping','Swing','Tutti']){go(k);test(list.length>0,k);}
              go('Swing');test(list.every(r=>r.lane!=='SWING'||((r.asset==='GOLD_ETC'&&r.version==='principale')||(r.asset!=='GOLD_ETC'&&r.version==='minimi-'&&r.cap===.0025))),'primary sources');
              go('Scalping');test(list.every(r=>r.rule==='IMB1'),'scalp');set('initial','100');set('cost','stress');test(list.every(r=>r.initial===100&&r.cost==='stress'),'account filters');
              go('Intraday');set('lane','EVENTI');set('venue','Exness');set('initial','10000');
              const q=el('search');q.value='FOMC-1M';q.dispatchEvent(new Event('input'));test(list.length===1&&list[0].rule==='FOMC-1M','search and source');
              for(let i=0;i<100&&!chart;i++)await wait();
              test(chart&&Math.abs(chart.values[0].at(-1)-list[0].final)<.011,'NAV');
              el('dd').click();test(el('plot').getAttribute('aria-label').includes('Drawdown')&&el('plot').querySelectorAll('path').length===3,'drawdown');
              test(el('regimes').textContent.includes('Ribasso')&&el('detail').textContent.includes('Giorni senza variazione'),'stats');
              test(el('metrics').textContent.includes('Saldo VT'),'VT'); let blob;
              const orig=URL.createObjectURL,click=HTMLAnchorElement.prototype.click;
              URL.createObjectURL=o=>{blob=o;return 'blob:qa';};HTMLAnchorElement.prototype.click=()=>{};
              el('download').click();const csv=await blob.text();test(csv.includes('cash_usd')&&csv.includes(active.key),'CSV download');
              URL.createObjectURL=orig;HTMLAnchorElement.prototype.click=click;
              go('Swing');set('initial','1000');set('cost','stress');let missing=list.find(r=>!r.reference);
              if(missing){selectAccount(missing);test(el('chartpan').hidden&&el('chartmsg').textContent.includes('assente'),'missing NAV');}
              return [all.length,db.curveCount];
            })()""")
            b.call('Emulation.setDeviceMetricsOverride',dict(width=390,height=844,deviceScaleFactor=1,mobile=False))
            assert b.js("document.documentElement.scrollWidth<=innerWidth+1")
            return dict(offline=True,mobile=True,visible=result[0],charts=result[1])
        finally:b.close()
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--test',action='store_true');args=p.parse_args()
    print(json.dumps(browser_test() if args.test else build()))
