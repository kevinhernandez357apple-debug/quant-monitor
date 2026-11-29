"""Rerate fixed archived notionals; the rate at each order uses earlier turnover only."""
from bisect import bisect_right
from collections import deque
from datetime import datetime,timezone
from bs4 import BeautifulSoup
from lean.audit05.swing import portfolio,signal,source
from .eth_audit_ledger import put
from .eth_audit_data import LEGACY,PUBLIC,digest


def schedule(table):
    amounts=[];rates=[]
    for row in table.find_all('tr')[1:]:
        cells=[td.get_text(strip=True) for td in row.find_all('td')]
        text=cells[1].strip('$+');mult={'K':1e3,'M':1e6,'B':1e9}.get(text[-1],1.)
        amounts.append(float(text if mult==1 else text[:-1])*mult)
        rates.append(float(cells[5].strip('%'))/100)
    if len(rates)!=17 or not amounts==sorted(amounts) or rates[0]!=.008:raise ValueError('Unrecognized rate sheet')
    return amounts,rates


def run():
    path=LEGACY/'fees.html'
    doc=BeautifulSoup(path.read_bytes(),'html.parser')
    table,=[x for x in doc.find_all('table') if x.find('tr') and 'SPOTTAKER' in x.find('tr').get_text('').replace(' ','').upper() and len(x.find_all('tr'))==18]
    amounts,rates=schedule(table)
    bars=source('Kraken','ETH')['D1']
    _,orders=portfolio(bars,signal(bars)['EMA16C2STRENGTH'],'2017-01-01','2026-09-30','ETH',.005,0)
    keep=deque();total=gross=rolling=0.;years={}
    for stamp,q,px,*_ in orders:
        while keep and keep[0][0]<stamp-30*86400:
            rolling-=keep.popleft()[1]
        tier=max(0,bisect_right(amounts,max(0,rolling))-1)
        amount=abs(q)*px
        charge=amount*rates[tier]
        y=years.setdefault(str(datetime.fromtimestamp(stamp,timezone.utc).year),dict(volume_usd=0.,fee_usd=0.,orders=0))
        y['fee_usd']+=charge;y['volume_usd']+=amount;y['orders']+=1
        total+=charge;gross+=amount
        keep.append((stamp,amount));rolling+=amount
    out=dict(url='https://www.kraken.com/pro/fees',archived_html_sha256=digest(path),
             school='Generic 2026 spot taker tiers. Previous spot turnover only; other holdings, derivatives activity, account rebates and pair discounts omitted. Same hypothetical individual orders throughout, no reinvestment of differences. Historical 2017–2026 fees not identified.',
             gross_turnover=gross,orders=len(orders),static_base_exchange_fee=.004*gross,
             volume_tier_exchange_fee=total,effective_basis_points=10000*total/gross,combined_friction_at_historical_fixed_10bps=total+.001*gross,years=years)
    put(PUBLIC/'commissioni-per-volume.json',out)
    print(round(total,2),out['effective_basis_points'])


if __name__=='__main__':run()
