"""Review the completed quarterly branch against its preregistered monthly parent."""
from datetime import date
from . import inference
from .report import read,OUT,annual,common,score,LABELS
from lean.multi03.core import save


def main():
    monthly=read('CICLO-05/relativa/conti.json.gz')
    quarterly=read('CICLO-05/trimestrale/conti.json.gz')
    key=lambda r:(r['asset'],r['venue'],tuple(r['period']),r['cost'],r['deposit'])
    controls={key(r):r for r in monthly}
    matched=[]
    for r in quarterly:
        k=key(r)
        if k not in controls:continue  # Native warm-up differs across month/quarter starts.
        before=controls[k]
        for rule in ('REL','ABS'):
            b=r['books'][rule];own=r['books']['PAC'];parent=before['books'][rule];vt=r['vt']
            if abs(own['cagr']-before['books']['PAC']['cagr'])>1e-10:raise ValueError('Passive control mismatch')
            row=common(r,'Trimestrale',LABELS[r['asset']],rule+'-Q','ETF · total return' if r['asset'] in ('NASDAQ100','SP500') else 'Spot · '+r['venue'],b,k[2],own,vt,parent)
            row.update(venue=r['venue'],delta_parent_pp=100*(b['cagr']-parent['cagr']))
            matched.append(score(row,annual(own),annual(vt),annual(parent)))
    save(OUT/'trimestrale/confronto.json.gz',matched)
    periods=[]
    traces=read('CICLO-05/trimestrale/curve.json.gz')
    for year in (2017,2020):
        c=inference.PortfolioSet(date(year,1,1))
        inference.swing(c);inference.scalp(c);inference.relatives(c);inference.previous(c)
        if year==2020:inference.derivatives(c)
        for name,values in traces.items():
            asset,venue,rule,lo,hi,cost,flow=name.split('|')
            if (lo!=str(c.start) or hi!=str(inference.END) or venue!='PRIMARY' or cost!='base' or flow!='0' or rule=='PAC'):continue
            label='Quarterly/'+asset+'/'+rule
            c.register(label,values)
            c.add(label,'Relative/'+asset+'/PAC','Relative/'+asset+'/'+rule)
        outcome=inference.evaluate(c)
        periods.append(outcome)
    save(OUT/'trimestrale/inferenza-estesa.json.gz',dict(periods=periods,repeats=inference.REPEATS,seed=inference.SEED,block=inference.LENGTH))


if __name__=='__main__':main()
