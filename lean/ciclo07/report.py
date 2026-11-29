"""Build human-readable research tables from the exact integrated registers."""
from datetime import date
from math import expm1
from .integrate import OUT,load
from lean.multi03.core import save


def num(value,digits=2):
    return f'{value:,.{digits}f}'.replace(',','@').replace('.',',').replace('@','.')


def book_table(rows,header):
    lines=[header,'','| Mercato | Regola | Iniziali USD | Periodo | Versati USD | Finale USD | Utile netto USD | TWR cumulato | TWR annuo | PAC proprio USD | Eccesso USD | VT USD | DD |',
           '|---|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    for r in rows:
        values=[r['asset'],r['rule']+' '+r['timeframe'],num(r['initial'],0),r['start']+' / '+r['end'],num(r['deposited']),num(r['final']),num(r['profit_usd']),
                num(100*((1+r['cagr'])**(((date.fromisoformat(r['end'])-date.fromisoformat(r['start'])).days+1)/365.25)-1))+'%',
                num(100*r['cagr'])+'%',num(r['own_final']),num(r['excess_usd']),num(r['vt_final']),num(100*r['dd'])+'%']
        lines.append('| '+' | '.join(values)+' |')
    return lines


def targets():
    cases=[dict(initial=c,days=n,net_per_day=aim,net_per_year=n*aim,required_percent=100*n*aim/c)
           for n in (252,365) for c in (1000,5000,10000,25000) for aim in (20,50,100)]
    save(OUT/'obiettivi.json',cases)
    lines=['# Obiettivi monetari','',
           'Utile netto annuo richiesto in percentuale del capitale iniziale, assumendo capitale fisso, nessun versamento e prelievo degli utili. Il calcolo è obiettivo giornaliero × giornate ÷ capitale. Le sedute effettive dei singoli conti sono nel registro.','',
           '| Capitale USD | Giornate | 20 USD/giorno | 50 USD/giorno | 100 USD/giorno |','|---:|---:|---:|---:|---:|']
    for c in (1000,5000,10000,25000):
        for n in (252,365):
            group=[i for i in cases if i['initial']==c and i['days']==n]
            lines.append('| '+' | '.join([num(c,0),str(n),*[num(x['required_percent'])+'%' for x in group]])+' |')
    (OUT/'obiettivi.md').write_text('\n'.join(lines)+'\n')


def run():
    targets()
    rows=load(OUT/'conti.json.gz');index=load(OUT/'indice.json');by_id={r['global_id']:r for r in rows}
    ranks=index['execution_screen']
    def scenario(lane,asset,rule):
        return next(r for r in rows if r['lane']==lane and r['asset']==asset and r['rule']==rule and r['timeframe']=='D1'
                    and r['initial']==10000 and not r['monthly'] and r['cost']=='base' and r.get('cap') in (.0025,None)
                    and r['start']==index['period'][0])
    winners=[]
    for group in ('net','risk','stable_profitable','stability'):
        seen=set()
        for key in ranks[group]:
            r=by_id[key]
            signature=(r['asset'],r['rule'],round(r['final'],4))
            if signature in seen:continue
            seen.add(signature);winners.append((group,r))
            if len(seen)==4:break
    body=['# Classifiche e conti monetari','',
          'Confronto comune dal 1º gennaio 2020 al 31 dicembre 2025. Concorrono anche i passivi. Per le crypto entrano qui i conti ricostruiti con le fasce commissionali Kraken e cap dello 0,25% per minuto. I risultati fissi sono disponibili nella classifica integrale. Il limite di rischio si applica alle chiusure giornaliere. La colonna sul rischio infragiornaliero, dove presente, è documentata nelle campagne. Le righe economicamente identiche sono accorpate in questa vista. Un mercato in USD con cassa remunerata a zero può superare un CFD passivo che paga il finanziamento.','']
    desc={'net':'Massimo rendimento netto','risk':'Massimo rendimento con DD giornaliero entro 35%','stable_profitable':'Conti con utile e vantaggio positivo su PAC anche a costi avversi e, per le crypto, cap più stretto','stability':'Stabilità relativa secondo il criterio preregistrato, anche in presenza di una perdita assoluta'}
    for g,title in desc.items():
        body+=book_table([r for name,r in winners if g==name],'## '+title)+['']
    body+=['## Frequenza dei profitti','',
           '| Mercato e regola | Positive / negative / zero | USD/giorno | Media se positivo / negativo USD | USD/settimana | Peggior giorno / settimana / mese USD | Perdite giornaliere consecutive | Operazioni chiuse | USD per trade chiuso |',
           '|---|---:|---:|---:|---:|---:|---:|---:|---:|']
    featured=[scenario('SWING-TIER','ETH','PAC'),scenario('SWING-TIER','ETH','BLEND'),scenario('SWING-TIER','BTC','MOM12'),scenario('SWING-TIER','ETH','EMAVOL'),scenario('PAC','QQQ','REL')]
    for r in featured:
        d=r['daily']
        body.append('| '+' | '.join([r['asset']+' '+r['rule'],' / '.join(str(d[x]) for x in ('positive','negative','zero')),num(d['mean_day_usd']),
            ' / '.join(num(d[x]) for x in ('avg_win_usd','avg_loss_usd')),num(d['mean_week_usd']),' / '.join(num(d[x]) for x in ('worst_day_usd','worst_week_usd','worst_month_usd')),
            str(d['max_losing_days']),str(r['closed']),num(d['mean_closed_trade_usd']) if d['mean_closed_trade_usd'] is not None else '—'])+' |')
    body+=['','Si sommano al P&L le variazioni della posizione aperta. La media sul capitale cresciuto lungo tutto il percorso può differire molto dalle prime settimane. Nel CSV si trovano anche i giorni eleggibili, le settimane negative e a zero, il P&L realizzato e aperto, il margine, i costi e i saldi con apporti.','',
           '## Profitti per regime','',
           '| Regola | Bull USD | Bear USD | Laterale USD | Durante transizioni USD | Primi recuperi USD |','|---|---:|---:|---:|---:|---:|']
    def pnl(r,*names):
        for n in names:
            if n in r:
                b=r[n]
                return num(next(b[x] for x in ('usd','pnl','net_usd','pnl_usd') if x in b))
        return '—'
    for r in featured:
        b=r['regimes'];body.append('| '+' | '.join([r['asset']+' '+r['rule'],pnl(b,'bull'),pnl(b,'bear'),pnl(b,'sideways'),pnl(b,'change_5d','transition'),pnl(b,'recovery_20d','early_recovery')])+' |')
    body+=['','Le finestre di transizione e recupero si sovrappongono ai tre regimi. Frequenza e definizioni per campagna sono nei protocolli. Per la percentuale composta di ciascun regime swing si usa exp(log_return) − 1.','',
           '## Effetto del capitale e dei lotti','']
    siblings=[r for r in rows if r['lane']=='SWING-TIER' and r['asset']=='BTC' and r['rule']=='MOM12' and r['timeframe']=='D1' and r['start']==index['period'][0] and r['cost']=='base' and r['cap']==.0025]
    body+=book_table(sorted(siblings,key=lambda r:(r['monthly'],r['initial'])),'Tutti i capitali BTC sul periodo comune, prima senza apporti e poi con 500 USD mensili.');body+=['','Il [CSV di tutti i conti](conti-e-profitti.csv) consente lo stesso confronto per le altre regole. Unità: cagr, twr, dd, xirr e exposure sono frazioni; i suffissi pp sono punti percentuali. charges_usd somma gli addebiti economici senza aggiungere nuovamente lo spostamento firmato dei prezzi di esecuzione. Le imposte personali sono escluse.']
    (OUT/'classifiche.md').write_text('\n'.join(body)+'\n')


if __name__=='__main__':run()
