"""Source receipts for venue-native swing books; raw data remains private."""
from datetime import date,datetime,timezone
from pathlib import Path
import json, shutil, zipfile
import numpy as np
from lean.ciclo06.eth_audit_data import StreamArchive,LEGACY,CACHE as ETH_CACHE,digest
from lean.multi02.kraken_data import SUMS,CDN
from lean.swing05.inputs import STORE
CACHE=STORE/'ciclo07/swing'
OUT=Path(__file__).resolve().parents[2]/'risultati/CICLO-07/SWING-01'
BLOBS=STORE/'multi03/source-blobs'


def btc_minute():
    CACHE.mkdir(mode=0o700,parents=True,exist_ok=True)
    path=CACHE/'XBTUSD_1.csv';proof=CACHE/'btc-source.json'
    if path.is_file() and proof.is_file():
        meta=json.loads(proof.read_bytes())
        if digest(path)!=meta['sha256']:raise ValueError('BTC minute source drift')
        return path,meta
    manifest=LEGACY/SUMS
    if digest(manifest)!=json.loads((LEGACY/'receipt.json').read_bytes())['sha256'][SUMS]:
        raise ValueError('Kraken manifest mismatch')
    with zipfile.ZipFile(StreamArchive(manifest.read_bytes())) as archive:
        item=archive.getinfo(path.name)
        temp=path.with_suffix('.partial')
        with archive.open(item) as inp,temp.open('wb') as out:shutil.copyfileobj(inp,out,length=8_000_000)
        if temp.stat().st_size!=item.file_size:raise ValueError('Incomplete BTC minute archive')
        temp.replace(path)
    meta=dict(source=CDN+SUMS,manifest_sha256=digest(manifest),zip_member=item.filename,
        bytes=item.file_size,zip_crc32=f'{item.CRC:08x}',sha256=digest(path))
    proof.write_text(json.dumps(meta,indent=2)+'\n')
    return path,meta


if __name__=='__main__':print(btc_minute()[1],flush=True)


def source_receipts():
    paths={a:BLOBS/name for a,name in [('SPY','etf-SPY-yahoo.raw'),('QQQ','etf-QQQ-yahoo.raw'),('VT','etf-VT-yahoo.raw'),('GOLD_ETC','gold-xetr-daily.raw'),('EURUSD','ecb-USD.raw'),('QQQ-distributions','qqq-invesco-distributions.raw')]}
    paths.update({name:CACHE/name for name in ('spy.xlsx','vt-dates-chartexchange.html','vt-dates-recent.html','vt-issuer-2025.pdf','assetpairs.json','XBTUSD_1.csv')})
    paths['VT-third-party-crosscheck']=STORE/'campagna07/fonti/vt-hist'
    paths['ETHUSD_1.csv']=ETH_CACHE/'ETHUSD_1.csv'
    return {key:digest(path) for key,path in paths.items()}


def minute(asset):
    if asset=='ETH':
        from lean.ciclo06.eth_audit_matrix import native
        return native()
    path,meta=btc_minute();dest=CACHE/(meta['sha256']+'.npy')
    if not dest.exists():
        arr=np.loadtxt(path,delimiter=',',usecols=range(6))
        if np.any(np.diff(arr[:,0])<=0) or np.any(arr[:,0]%60) or np.any(arr[:,3]<=0) or np.any(arr[:,3]>arr[:,[1,4]].min(axis=1)) or np.any(arr[:,2]<arr[:,[1,4]].max(axis=1)):
            raise ValueError('Kraken BTC raw minute quality')
        arr=arr[arr[:,5]>0];np.save(dest,arr)
    return np.load(dest,mmap_mode='r')


def bars_from_minute(m,step):
    key=m[:,0].astype('int64')//step
    idx=np.r_[0,np.where(np.diff(key))[0]+1]
    final=np.r_[idx[1:]-1,len(m)-1]
    bars=np.column_stack((key[idx]*step,m[idx,1],np.maximum.reduceat(m[:,2],idx),np.minimum.reduceat(m[:,3],idx),
                         m[final,4],np.add.reduceat(m[:,5],idx)))
    return bars,idx


def raw_etf(a):
    filename='gold-xetr-daily' if a=='GOLD_ETC' else 'etf-'+a+'-yahoo'
    d=json.loads((BLOBS/(filename+'.raw')).read_bytes())['chart']['result'][0]
    ts=np.array(d['timestamp']); quote=d['indicators']['quote'][0]
    cols=np.array([quote[k] for k in ('open','high','low','close','volume')],float).T
    valid=np.isfinite(cols).all(axis=1)&(cols[:,:4].min(axis=1)>0)&(cols[:,4]>0)
    data=np.column_stack(((ts//86400)*86400,cols))[valid]
    if np.any(np.diff(data[:,0])<=0):raise ValueError('ETF timestamps')
    if any(ev['date']>=1483228800 for ev in d.get('events',{}).get('splits',{}).values()):
        raise ValueError(('Unhandled ETF split',a))
    return data,{datetime.fromtimestamp(r['date'],timezone.utc).date():r['amount'] for r in d.get('events',{}).get('dividends',{}).values()}


def dividends(a):
    from bs4 import BeautifulSoup
    from xml.etree import ElementTree as ET
    raw=raw_etf(a)[1]
    if a=='GOLD_ETC':
        if raw:raise ValueError('Unexpected ETC income')
        return {},{}
    official={}
    if a=='QQQ':
        for r in json.loads((BLOBS/'qqq-invesco-distributions.raw').read_bytes())['distributions']:
            ex=date.fromisoformat(r['exDate']);pay=date.fromisoformat(r['payDate'])
            official[ex]=(pay,float(r['distributionAmountPerUnit'])+official.get(ex,(None,0))[1])
    if a=='SPY':
        with zipfile.ZipFile(CACHE/'spy.xlsx') as z:
            ss=[''.join(v.itertext()) for v in ET.fromstring(z.read('xl/sharedStrings.xml'))]
            for row in ET.fromstring(z.read('xl/worksheets/sheet1.xml')).findall('.//{*}row'):
                vals={}
                for c in row:
                    v=c.find('{*}v')
                    if v is not None:vals[''.join(ch for ch in c.get('r') if ch.isalpha())]=ss[int(v.text)] if c.get('t')=='s' else v.text
                if vals.get('B')!='SPY':continue
                ex,pay=[datetime.strptime(vals[k],'%m/%d/%Y').date() for k in ('D','F')]
                official[ex]=(pay,float(vals['G'])+official.get(ex,(None,0))[1])
    if a=='VT':
        for name,fmt in [('vt-dates-chartexchange.html','%Y-%m-%d'),('vt-dates-recent.html','%b %d, %Y')]:
            soup=BeautifulSoup((CACHE/name).read_bytes(),'html.parser')
            for row in soup.select_one('table').select('tr')[1:]:
                cells=[v.get_text(' ',strip=True) for v in row.select('td')]
                ex=datetime.strptime(cells[0],fmt).date()
                pay=datetime.strptime(cells[-1],fmt).date()
                if ex in official and official[ex][0]!=pay:raise ValueError(('VT date conflict',ex))
                official[ex]=(pay,float(cells[1].replace('$','').replace(' ','')))
        history=BeautifulSoup((STORE/'campagna07/fonti/vt-hist').read_bytes(),'html.parser')
        for row in history.select('table')[0].select('tr'):
            cells=[v.get_text(' ',strip=True) for v in row.select('td')]
            if len(cells)<4 or 'estimated' in cells[3].lower():continue
            ex=date.fromisoformat(cells[0])
            if ex in raw and ex not in official:
                official[ex]=(date.fromisoformat(cells[1]),float(cells[2].replace('$','')))
        # Raw ETF events disambiguate historical ex-dates in the secondary tables.
        official={d:(pay,raw[d]) for d,(pay,v) in official.items() if d in raw and abs(v-raw[d])<.005}
        for ex,pay in [('2025-03-21','2025-03-25'),('2025-06-20','2025-06-24'),('2025-09-19','2025-09-23'),('2025-12-19','2025-12-23')]:
            if official[date.fromisoformat(ex)][0]!=date.fromisoformat(pay):raise ValueError('Vanguard issuer payable mismatch')
    start,end=date(2017,1,1),date(2026,9,30)
    relevant={d:(pay,amount) for d,(pay,amount) in official.items() if start<=d<=end}
    unmatched=[str(d) for d in raw if start<=d<=end and d not in relevant]
    if unmatched:raise ValueError(('Unknown ETF distribution event',a,unmatched))
    if any(pay<ex or amount<0 for ex,(pay,amount) in relevant.items()):raise ValueError(a)
    diffs=[abs(raw[d]-v[1]) for d,v in relevant.items() if d in raw]
    if max(diffs,default=0.)>.005:raise ValueError(('Amount mismatch',a,max(diffs)))
    return relevant,dict(events=len(relevant),issuer_only=[str(d) for d in relevant if d not in raw],
        max_amount_diff=max(diffs,default=0),sources={'QQQ':'Invesco issuer', 'SPY':'State Street issuer','VT':'ChartExchange and StockAnalysis, with four 2025 pay dates verified against Vanguard issuer schedule'}[a])
