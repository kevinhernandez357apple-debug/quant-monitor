"""Pin eligible FOMC statement release timestamps from the Board's two official calendars."""
from concurrent.futures import ThreadPoolExecutor
from datetime import date,datetime,time,timedelta,timezone
from pathlib import Path
from urllib.parse import urljoin,urlparse
from zoneinfo import ZoneInfo
import json,re,sys
from hashlib import sha256
from bs4 import BeautifulSoup
import requests
from lean.ciclo08.otc_plan import OUT,sha,save,load
DEST=OUT.parent/'EVENTI';STORE=Path.home()/'.local/share/quant-monitor/ciclo08/fed'
BASE='https://www.federalreserve.gov/'
CALENDAR=urljoin(BASE,'monetarypolicy/fomccalendars.htm');HIST=urljoin(BASE,'monetarypolicy/fomchistorical2020.htm')
NY=ZoneInfo('America/New_York')
PAPER='https://www.bankofengland.co.uk/working-paper/2001/assessing-the-impact-of-macroeconomic-news-announcements-on-securities-prices'
def fetch(url):
    if urlparse(url).hostname!='www.federalreserve.gov':raise ValueError('Unexpected calendar link')
    STORE.mkdir(parents=True,exist_ok=True,mode=0o700);fn=STORE/urlparse(url).path.rsplit('/',1)[-1]
    if not fn.exists():
        resp=requests.get(url,timeout=12);resp.raise_for_status()
        dest=fn.with_suffix('.part');dest.write_bytes(resp.content);dest.replace(fn)
    return BeautifulSoup(fn.read_bytes(),'html.parser'),sha(fn)
def links():
    upcoming,f1=fetch(CALENDAR);hist,f2=fetch(HIST);result={}
    for meeting in upcoming.select('div.fomc-meeting'):
        link=next((a['href'] for a in meeting.select('a[href]') if re.search(r'/monetary202[1-5]\d{4}[a-z]\.htm$',a['href']) and a.find_parent('div').get_text(' ',strip=True).startswith('Statement:')),None)
        if link:result[urljoin(BASE,link)]=(meeting.get_text(' ',strip=True).split('Statement:')[0],CALENDAR)
    for link in hist.select('a[href]'):
        if link.get_text(' ',strip=True)!='Statement' or not re.search(r'/monetary2020\d{4}[a-z]\.htm$',link['href']):continue
        title=link.find_previous(['h4','h5','h6']).get_text(' ',strip=True)
        result[urljoin(BASE,link['href'])]=(title,HIST)
    return result,{CALENDAR:f1,HIST:f2}
def exact(item):
    url,(label,index)=item;day=datetime.strptime(re.search(r'monetary(\d{8})',url)[1],'%Y%m%d').date()
    d=dict(date=str(day),url=url,meeting_calendar=index,calendar_label=label)
    if re.search(r'unscheduled|notation vote|conference call|cancelled|canceled',label,re.I):
        return dict(**d,excluded='unscheduled/cancelled/vote')
    soup,dig=fetch(url);d['html_sha256']=dig;text=soup.get_text(' ',strip=True)
    stamp=re.search(r'For release at\s+(\d{1,2})(?::(\d{2}))?\s*([ap])\.?m\.?\s*(E[SD]T)\b',text,re.I)
    if not stamp:return dict(**d,excluded='No verified official release time')
    h=int(stamp[1])%12+(12 if stamp[3].lower()=='p' else 0);m=int(stamp[2] or 0)
    release=datetime.combine(day,time(h,m),NY)
    if release.tzname()!=stamp[4].upper():raise ValueError(('DST mismatch',url))
    if h!=14 or m:return dict(**d,excluded='Nonstandard scheduled release hour',local_time=release.isoformat())
    return dict(**d,published_release_time=stamp[0],utc=release.astimezone(timezone.utc).isoformat())
def freeze():
    DEST.mkdir(exist_ok=True,parents=True)
    if (DEST/'protocollo.json').exists():raise ValueError('Protocol already frozen')
    urls,hashes=links()
    with ThreadPoolExecutor(max_workers=2) as pool:rows=sorted(pool.map(exact,urls.items()),key=lambda r:r['date'])
    if not set(range(2020,2026))=={int(r['date'][:4]) for r in rows if 'utc' in r}:raise ValueError('Some years absent')
    blocked={r['date'] for r in rows}
    for r in rows:
        if 'utc' not in r:continue
        plus=date.fromisoformat(r['date'])-timedelta(days=7)
        if str(plus) in blocked:r['placebo_excluded']='Other FOMC meeting statement'
        else:r['placebo_utc']=datetime.combine(plus,time(14),NY).astimezone(timezone.utc).isoformat()
    save(DEST/'calendario-fed.json',dict(sources=hashes,rows=rows))
    save(DEST/'protocollo.json',dict(utc=datetime.now(timezone.utc).isoformat(),id='OTC-08-B-FOMC',parent='OTC-08-A results 0/10 after costs',
        calendar_sha=sha(DEST/'calendario-fed.json'),sources=dict(official_calendar=CALENDAR,historical_2020=HIST,
            original='Ernest Chan, Algorithmic Trading, ch.7 p.163: UK policy/macro announcement momentum had historically persisted briefly on GBP/USD. Read local passage. Clare & Courtenay (BoE WP 125), abstract, UK contracts/exchange rates reacting at increasing speed; not a tested gold strategy.',working_paper=PAPER),
        hypothesis='Official US rate statement may induce short-lived gold price adjustment. Single signal/holding horizon set before examining any quote at the events. Same clock and same day of preceding week as placebo to compare ordinary intraday movement, not control for every other news item.',
        sample='Only scheduled 14:00 New York FOMC statement with explicit official release hour and EDT/EST consistent with calendar. Use price movement only after published release time. Cash benchmark, passive same OTC gold contract. No-text no-surprise signal, no portfolio real orders.',
        rule='r=log(mid at last native tick strictly before release+60s / last native mid strictly before release). Both marks no older than 5s and only if all 3 half-open 20s bins from release to +60s contain a quote. Buy positive, sell negative, no trade on tie. Decision release+60s. Time exit release+10min. Apply first BBO after 1/3s legs with 30s entry expiry; no stop/tp. No binding fills on single raw quote expected; no order book. Closing order may fill later on native tick.',
        placebo='Exactly 7 calendar days earlier at 14:00 New York, excluding all known FOMC statement dates non-overlapping with other tests. No search for substitutes. Other data releases not excluded. Keep unmatched records; paired check only both cohorts filled.',
        scenario='XAUUSD 100/1k/10k, 50% notional, whole ounce, cost and collateral from OTC-08-A. Because spreads and depth around announcements can change quickly, model native BBO and add independent diagnostic stress-10s delay and $0.50/oz slippage per side at 10k (base/stress main tables). No direct receipt evidence; posted time is not measured feed delay.',
        comparison='2020–2025 on both native HistData-EU and Exness. Chronological 2020–22 and 2023–25 restarted. Previous history exploratory. Report counts including zero days/weeks, net after costs, matched date placebo, phase and raw number of news events. Paired confidence via exact/binomial sign test, descriptive only; multiple prior research attempts. No retuning.',
        input_feed_hashes={n:sha(OUT.parents[1]/'CICLO-07/GOLD-M15-RETEST-01'/('feed-'+n+'.json')) for n in ('HistData-EU','Exness')},
        source_lot=sha(OUT/'verifica.json'),resources='No more than two cores. Frozen before any FOMC execution.'))
    print(len(rows),sum('utc' in r for r in rows))
if __name__=='__main__':freeze()
