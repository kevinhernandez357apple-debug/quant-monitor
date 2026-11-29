"""Append-only daily observations and dated paper targets for the newly locked candidates."""
from datetime import datetime, timezone,timedelta
import csv,hashlib,io,json,os,sqlite3
from pathlib import Path
import numpy as np
from lean.multiasset import data as source
from .core import DATA,OUT,STOP,signals,file_for,save,date,sha

def latest(a,end):
    if a=='JPYUSD':
        records={}
        for currency in ('USD','JPY'):
            key='D.'+currency+'.EUR.SP00.A'
            url=f'https://data-api.ecb.europa.eu/service/data/EXR/{key}?startPeriod={STOP.isoformat()}&endPeriod={end.isoformat()}&format=csvdata'
            raw=source.fetch(url);digest=hashlib.sha256(raw).hexdigest()
            rates={date.fromisoformat(r['TIME_PERIOD']):float(r['OBS_VALUE']) for r in csv.DictReader(io.StringIO(raw.decode('utf-8-sig'))) if r['KEY']=='EXR.'+key and r['OBS_STATUS']=='A'}
            records[currency]=rates,digest
        dates=sorted(records['USD'][0].keys() & records['JPY'][0].keys())
        return [(d,records['USD'][0][d]/records['JPY'][0][d]) for d in dates],records['USD'][1]+':'+records['JPY'][1]
    url=source.source_urls(end)[a];raw=source.fetch(url)
    s=source.crypto(raw,a) if a=='ETH' else source.equity(raw,source.ETF[a])
    return [(d,float(s[d])) for d in sorted(s) if STOP<=d<=end],hashlib.sha256(raw).hexdigest()

def run():
    folder=DATA/'forward';folder.mkdir(mode=0o700,exist_ok=True)
    doc=json.loads((OUT/'leader-selezionati.json').read_text())
    path=folder/'receipts.sqlite3'
    with sqlite3.connect(path) as db:
        db.execute('CREATE TABLE IF NOT EXISTS marks(asset,day,first_received,price,hash,PRIMARY KEY(asset,day))')
        db.execute('CREATE TABLE IF NOT EXISTS decisions(asset,rule,day,received,weight,lock_hash,PRIMARY KEY(asset,rule,day))')
        db.execute('CREATE TABLE IF NOT EXISTS valuations(asset,rule,decision_day,priced_day,received,price,PRIMARY KEY(asset,rule,decision_day))')
        db.execute('CREATE TABLE IF NOT EXISTS revisions(asset,day,received,price,hash,UNIQUE(asset,day,price))')
        errors={}
        for a,rule in [*doc['choices']['parents'],['GLOBAL','PAC']]:
            try:
                now=datetime.now(timezone.utc);last_day=now.date()-timedelta(days=1)
                observations,h=latest(a,last_day)
                day,px=observations[-1]
                received=datetime.now(timezone.utc).isoformat()
                with db:
                    for observed_day,price in observations:
                        old=db.execute('select price from marks where asset=? and day=?',(a,str(observed_day))).fetchone()
                        if old and old[0]!=price:
                            db.execute('insert or ignore into revisions values(?,?,?,?,?)',(a,str(observed_day),received,price,h))
                        db.execute('insert or ignore into marks values(?,?,?,?,?)',(a,str(observed_day),received,price,h))
                    px=db.execute('select price from marks where asset=? and day=?',(a,str(day))).fetchone()[0]
                    with file_for(a).open() as f:
                        history={date.fromisoformat(r['date']):float(r['close']) for r in csv.DictReader(f)}
                    history.update({date.fromisoformat(d):v for d,v in db.execute('select day,price from marks where asset=? and day>?',(a,str(STOP)))})
                    dates=sorted(d for d in history if d<=day); raw,_=signals(dates,np.array([history[d] for d in dates]),rule)
                    w=float(raw[-1]);prior=0.
                    for i in range(1,len(raw)):
                        if raw[i]==raw[i-1]:prior=raw[i]
                    for label,weight in [(rule,w)]+([] if rule=='PAC' else [(rule+'-cap75',min(.75,w)),(rule+'-confirm2',float(prior))]):
                        # A later fetched historical close cannot fill a decision backdated to that close.
                        for mark_day,mark_price in observations:
                            if mark_day<=STOP:
                                continue
                            decision=db.execute('select day from decisions where asset=? and rule=? and substr(received,1,10)<? order by received desc limit 1',(a,label,str(mark_day))).fetchone()
                            if decision:
                                first_mark=db.execute('select price from marks where asset=? and day=?',(a,str(mark_day))).fetchone()[0]
                                db.execute('insert or ignore into valuations values(?,?,?,?,?,?)',(a,label,decision[0],str(mark_day),received,first_mark))
                        db.execute('insert or ignore into decisions values(?,?,?,?,?,?)',(a,label,str(day),received,weight,sha(OUT/'leader-selezionati.json')))
            except Exception as e:errors[a]=type(e).__name__+': '+str(e)[:130]
        status=dict(utc=datetime.now(timezone.utc).isoformat(),original_freeze=doc['utc'],marks=db.execute('select asset,max(day) from marks group by asset').fetchall(),dated_target_records=db.execute('select count(*) from decisions').fetchone()[0],observed_later_marks=db.execute('select count(*) from valuations').fetchone()[0],errors=errors,semantics='Targets from first observed mark; later revisions recorded separately. Next mark must be dated strictly after UTC receipt day. Only latest eligible prior instruction used when multiple downloads are missed. Research observation, no brokerage executions.')
        save(folder/'status.json',status)
        print(json.dumps(status))
        if errors:raise SystemExit(1)
if __name__=='__main__':run()
