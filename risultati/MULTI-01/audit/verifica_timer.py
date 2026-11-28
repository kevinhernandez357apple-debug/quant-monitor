"""Verifica offline della prima invocazione del timer MULTI-01, usando solo Python."""
import argparse
from collections import Counter
from datetime import datetime, timedelta
import gzip
import hashlib
import json
import math
from pathlib import Path


def raw(path):
    if path.is_file():
        return path.read_bytes()
    return gzip.decompress(Path(str(path)+'.gz').read_bytes())


def read(path):
    return json.loads(raw(path))


def sha(path):
    return hashlib.sha256(raw(path)).hexdigest()


def canonical(value):
    body=json.dumps(value,sort_keys=True,ensure_ascii=False,allow_nan=False,separators=(',',':')).encode()
    return hashlib.sha256(body).hexdigest()


def check(value, reason):
    if not value:
        raise ValueError(reason)


def checked(path):
    obj=read(path)
    check(canonical({k:v for k,v in obj.items() if k!='sha256'})==obj['sha256'],str(path.name)+' checksum')
    return obj


def ts(value):
    parsed=datetime.fromisoformat(value)
    check(parsed.tzinfo is not None,'Timezone assente')
    return parsed


def ordered(*values):
    times=list(map(ts,values))
    check(times==sorted(times),'Sequenza temporale invertita: '+' > '.join(values))


def train(row):
    values={}
    for tariff in ('base','stress'):
        win=row['scenarios'][tariff]['train']
        s=win['strategy']
        values[tariff]=dict(fees=s['fees'],orders=s['orders'],dd=abs(s['max_dd']),
                            delta_own=win['delta_own'],delta_global=win['delta_global'])
    return values


def signature(spec):
    return canonical({k:spec[k] for k in ('asset','method','params')} |
                     {k:spec.get(k,v) for k,v in [('weight_cap',1.),('confirm_days',1),('rebalance_band',0.)]})


def choice(parent,q,cfg):
    prop=dict(parent)
    if q=='risk':
        prop['weight_cap']=cfg['weight_cap']
    elif parent['method'] in ('consensus','vol_budget'):
        prop['rebalance_band']=cfg['weight_band']
    else:
        prop['confirm_days']=cfg['confirmation_sessions']
    return prop


def meets(q,old,new):
    if new['delta_own']+500<old['delta_own']:
        return False
    if q=='risk':
        return new['dd']<=old['dd']-.03
    return new['fees']<=.9*old['fees']


def select(batch,specs,registry,history,known,policy):
    # Independent replay of the fixed priority, tie breaker, rank and out-of-grid gate.
    expected=[]
    seen={signature(p) for p in known.values()}
    used=set()
    for question in ('turnover','risk'):
        cfg=policy[question];candidates=[]
        for spec in specs:
            cid=spec['id']
            if cid in registry:
                parent,q,g=registry[cid]
                if q==question or g>=policy['generation_limit']:
                    continue
                if not all(meets(q,history[parent][t],history[cid][t]) for t in ('base','stress')):
                    continue
            m=history[cid]['base']
            if question=='risk' and m['dd']<cfg['min_drawdown']:
                continue
            if question=='turnover' and (m['orders']<cfg['min_orders'] or m['fees']<cfg['min_cost_usd']):
                continue
            child=choice(spec,question,cfg)
            if signature(child) in seen:
                continue
            value=m['dd'] if question=='risk' else m['fees']
            candidates.append((cid in used,-value,cid,child))
        if candidates:
            _,_,cid,child=min(candidates)
            b=batch+policy['initial_batches']
            child.update(id=f'M{b:02d}-{question}-{cid}',batch=b)
            generation=registry[cid][2]+1 if cid in registry else 1
            expected.append((question,cid,child,generation))
            seen.add(signature(child));used.add(cid)
    return expected


def verify(root, proof):
    journal=read(proof)
    timer,service=journal['units']['timer'],journal['units']['service']
    inv=service['InvocationID'];events=journal['journal_events']
    check(timer['Triggers']==service['Id'] and service['TriggeredBy']==timer['Id'],'Associazione timer–servizio')
    check(service['ExecMainStatus']=='0' and service['Result']=='success','Terminazione servizio')
    master={r['event']:r['utc'] for r in events if r['event']!='result'}
    ordered(master['timer_active'],timer['LastTriggerUSec'],service['ExecMainStartTimestamp'],service['ExecMainExitTimestamp'],master['service_done'])
    check(ts(service['ExecMainStartTimestamp'])-ts(timer['LastTriggerUSec'])<timedelta(seconds=1),'Avvio distante dal timer')
    records={r['result_sha256']:r for r in events if r['event']=='result'}
    check(all(x.get('invocation_id',inv)==inv for x in events),'Invocazioni journal miste')
    # This proof is scoped to one invocation. Subsequent forward receipts are a separate run.
    pr=root/'prereg'
    policy_path=pr/'policy.json';policy_record=read(policy_path);policy=policy_record['policy']
    initial=checked(pr/'effective-96-v2.json')
    ordered(initial['registered_utc'],timer['LastTriggerUSec'])
    ordered(policy_record['registered_utc'],timer['LastTriggerUSec'])
    data=root/'receipts/data.json'
    initial_count=len(initial['configs']);pby={};parent_by={};active={};history={};registry={};links=[];seen_logs=set()
    for b in range(1,policy['initial_batches']+1):
        pby[b]=initial
    for event in [e for e in events if e['event']=='result']:
        n=event['batch'];fid=f'{n:03d}'
        if n==1 and active:  # run calendar-2026, verificato a parte
            continue
        d=pby.pop(n)
        dispatch_p=root/f'receipts/{fid}-dispatch.json'
        receipt=read(dispatch_p)
        finish=read(root/f'receipts/{fid}-completed.json')
        result_p=root/f'batches/{fid}.json'
        result=checked(result_p)
        specs=[c for c in d['configs'] if c['batch']==n]
        ids=sorted(c['id'] for c in specs)
        check(sorted(x['id'] for x in result['configs'])==ids==receipt['ids'],'Registrazione/esiti '+fid)
        check(not set(ids)&active.keys() and len(set(ids))==len(ids),'ID ripetuti '+fid)
        active.update((c['id'],c) for c in specs)
        check(result['design_sha256']==receipt['design_sha']==d['sha256'],'SHA piano '+fid)
        check(event['result_sha256']==result['sha256'] and event['count']==len(ids) and
              event['engine_finished_utc']==result['finished_utc'],'SHA journal '+fid)
        seen_logs.add(event['result_sha256'])
        check(finish['dispatch_sha256']==sha(dispatch_p) and finish['result_sha256']==sha(result_p),'File SHA '+fid)
        check(sha(data)==receipt['dataset_receipt'] and all(read(data)['sha256'][a]==h for a,h in result['input_sha256'].items()),
              'Impronte serie dati '+fid)
        check(receipt['invocation']==inv and receipt['origin']=='systemd-service','Origine '+fid)
        check(result['run_key']==canonical({'plan':d['sha256'],'inputs':result['input_sha256'],'versions':result['source_sha256'],'batch':n}),'Chiave motore '+fid)
        ordered(master['service_start'],receipt['utc'],result['started_utc'],result['finished_utc'],event['utc'],finish['utc'])
        ordered(d['registered_utc'],receipt['utc'])
        rv_path=root/f'reviews/{fid}.json';rv=read(rv_path)
        check(rv['invocation']==inv and rv['origin']=='systemd-service' and rv['parent_result_sha256']==sha(result_p)
              and rv['policy_sha256']==sha(policy_path),'Impronte revisione '+fid)
        ordered(finish['utc'],rv['utc'],service['ExecMainExitTimestamp'])
        for row in result['configs']:
            check(set(row['scenarios'])=={'base','stress'},'Scenario incompleto '+row['id'])
            for tariff, windows in row['scenarios'].items():
                check(set(windows)=={'train','holdout','full'},'Finestra mancante '+row['id'])
                for w in windows.values():
                    nav=w['strategy']['end_nav']
                    check(math.isfinite(nav) and all(abs((nav-w[bench]['end_nav'])-w['delta_'+bench])<1e-7
                          for bench in ('own','global')),'Delta economico discordante '+row['id'])
            check(all(row[k]==active[row['id']][k] for k in active[row['id']]),'Regola eseguita diversa')
            history[row['id']]=train(row)
        selection=select(n,specs,registry,history,active,policy)
        reasons=[x for x in rv['reasons'] if x['decision']=='preregister']
        check(len(selection)==len(reasons) and len(rv['reasons'])==2,'Scelte della policy '+fid)
        if selection:
            nextfile=pr/f'after-{fid}.json';nextplan=checked(nextfile);children=[]
            for (q,parent,c,g),record in zip(selection,reasons,strict=True):
                check((record['question'],record['parent'],record['child'],record['generation'],record['evidence'])==
                      (q,parent,c['id'],g,history[parent]),'Rigenerazione figlia '+fid)
                check(record['criterion']==policy[q]['continuation'] and record['hypothesis']==policy[q]['question'],'Ipotesi o stop')
                registry[c['id']]=(parent,q,g)
                children.append(c)
            check(nextplan['configs']==children and nextplan['protocol']==initial['protocol'] and
                  nextplan['extra']=={'source_batch':n,'review_sha256':sha(rv_path),'source':'systemd-service'},'Piano generato '+fid)
            ordered(finish['utc'],rv['utc'],nextplan['registered_utc'],service['ExecMainExitTimestamp'])
            child_batch=children[0]['batch'];pby[child_batch]=nextplan
            parent_by[child_batch]=n
            links.append({'parent_batch':n,'parent_finished_utc':finish['utc'],'review_utc':rv['utc'],
                'registered_utc':nextplan['registered_utc'],'child_batch':child_batch,'child_ids':[c['id'] for c in children],
                'plan_sha256':nextplan['sha256']})
    check(not pby and set(registry).issubset(active),'Figli senza esito')
    for link in links:
        b=link['child_batch'];e=read(root/f'receipts/{b:03d}-completed.json')
        link['child_completed_utc']=e['utc'];link['result_file_sha256']=e['result_sha256']
    folders=[v.parent for v in (root/'monitor/calendar-2026').glob('*/verified.json') if read(v)['invocation']==inv]
    check(len(folders)==1,'Verifica calendario assente/duplicata')
    mon=folders[0]
    decision=read(root/'monitor/selection.json')
    monitor_run=checked(mon/'batches/001.json');verified=read(mon/'verified.json')
    monitor_log=records[monitor_run['sha256']]
    check(verified['result_sha256']==sha(mon/'batches/001.json') and verified['design_sha256']==sha(mon/'plan.json'),
          'Riscontro separato sette monitor')
    choice_ids=sorted(row['id'] for row in decision['candidates'])
    check(choice_ids==sorted(row['id'] for row in monitor_run['configs']), 'Sette monitor su altri alias')
    check(ts(decision['utc'])>=max(ts(read(root/f'receipts/{n:03d}-completed.json')['utc'])
          for n in set(c['batch'] for c in active.values())),'Selezione anticipata')
    check(monitor_log['count']==len(decision['candidates'])==7 and verified['results']==7,'Numero monitor')
    ordered(links[-1]['registered_utc'],decision['utc'],checked(mon/'plan.json')['registered_utc'],monitor_run['started_utc'],
            monitor_run['finished_utc'],monitor_log['utc'],verified['utc'],master['service_summary'],master['service_done'])
    check(len(seen_logs|{monitor_run['sha256']})==len(records),'Evento journal senza esito')
    return {'invocation_id':inv,'research_batches':len([e for e in events if e['event']=='result'])-1,
            'initial':initial_count,'generated':len(registry),'unique_completed':len(active),
            'first_generation':sum(g==1 for _,_,g in registry.values()),
            'second_generation':sum(g==2 for _,_,g in registry.values()),
            'registered_plans':len(links),'outcome_windows_per_tariff':['train','holdout','full'],
            'tariffs':['base','stress'],'monitor_2026_separate':7,'links':links}


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root',type=Path,default=Path(__file__).resolve().parents[1])
    p.add_argument('--proof',type=Path,default=Path(__file__).with_name('timer.json'))
    p.add_argument('--chain',action='store_true',help='Mostra anche gli ID e i digest delle figlie')
    a=p.parse_args()
    result=verify(a.root,a.proof)
    if not a.chain:
        result.pop('links')
    print(json.dumps(result,indent=2,ensure_ascii=False))
