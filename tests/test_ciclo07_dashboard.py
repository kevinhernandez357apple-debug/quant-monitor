"""Exercise the published offline HTML in Chromium over its local debugging pipe."""
import json
import os
from pathlib import Path
import select
import shutil
import subprocess
import tempfile
import time
import unittest


ROOT = Path(__file__).resolve().parents[1]
HTML = ROOT / 'risultati/CICLO-07/dashboard.html'


class Browser:
    def __init__(self, directory):
        self.seq = 0
        self.buffer = b''
        self.process = subprocess.Popen(
            ['bash','-c','exec 3<&0 4>&1; exec "$@"','chrome',shutil.which('chromium'),
             '--headless','--no-sandbox','--disable-gpu','--disable-dev-shm-usage',
             '--disable-extensions','--disable-background-networking','--disable-sync',
             '--no-first-run','--remote-debugging-pipe','--user-data-dir='+directory],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, bufsize=0)
        self.session = None
        page = self.call('Target.createTarget',{'url':'about:blank'})
        self.session = self.call('Target.attachToTarget',{'targetId':page['targetId'],'flatten':True})['sessionId']

    def call(self, method, params=None, timeout=25):
        self.seq += 1
        msg = dict(id=self.seq,method=method,params=params or {})
        if self.session:
            msg['sessionId'] = self.session
        self.process.stdin.write(json.dumps(msg).encode()+b'\0')
        until = time.monotonic()+timeout
        while time.monotonic()<until:
            while b'\0' in self.buffer:
                line,self.buffer = self.buffer.split(b'\0',1)
                result = json.loads(line)
                if result.get('id')==self.seq:
                    if 'error' in result:raise AssertionError(result['error'])
                    return result['result']
            if select.select([self.process.stdout],[],[],max(0,until-time.monotonic()))[0]:
                block = os.read(self.process.stdout.fileno(),65536)
                if not block: raise AssertionError('Chromium closed its debugging pipe')
                self.buffer += block
        raise TimeoutError(method)

    def js(self, expression):
        response = self.call('Runtime.evaluate',dict(expression=expression,returnByValue=True,awaitPromise=True))
        if 'exceptionDetails' in response:
            raise AssertionError(response.get('result',response))
        return response['result'].get('value')

    def until(self, expression):
        deadline=time.monotonic()+25
        while time.monotonic()<deadline:
            if self.js(expression):return
            time.sleep(.05)
        raise AssertionError(expression+' '+str(self.js("document.getElementById('error')?.textContent")))

    def close(self):
        try:self.call('Browser.close',timeout=4)
        except (AssertionError,BrokenPipeError,TimeoutError):pass
        if self.process.poll() is None:self.process.terminate()
        self.process.wait(timeout=6)
        self.process.stdin.close();self.process.stdout.close()


@unittest.skipUnless(HTML.exists() and shutil.which('chromium'),'Generated dashboard and Chromium required')
class OfflineDashboardTests(unittest.TestCase):
    def test_offline_filters_series_and_exports(self):
        with tempfile.TemporaryDirectory() as profile:
            b=Browser(profile)
            try:
                b.call('Network.enable')
                b.call('Network.emulateNetworkConditions',dict(offline=True,latency=0,downloadThroughput=0,uploadThroughput=0))
                b.call('Page.navigate',{'url':HTML.as_uri()})
                b.until("document.documentElement?.dataset.ready==='yes'")
                b.until("document.querySelectorAll('#chart path').length===3")
                passed=b.js("""(async()=>{
                  const assert=(ok,msg)=>{if(!ok)throw Error(msg);};
                  const sel=(id,v)=>{const s=document.getElementById(id);s.value=v;s.dispatchEvent(new Event('change'));};
                  const tick=()=>new Promise(res=>setTimeout(res,40));
                  const curve=async()=>{for(let i=0;i<100&&(!currentPlot||$('chartbox').hidden);i++)await tick();assert(currentPlot,'missing chart');};
                  const names=Object.keys(sections);
                  for(const name of names){document.querySelector('[data-section="'+name+'"]').click();assert($('table').rows.length>0&&$('title').textContent===sections[name][0],name);}
                  go('multi');await curve();assert(filtered[0].global_id===db.index.execution_screen.net[0],'execution ranking mismatch');
                  sel('screen','full');assert(filtered[0].global_id===db.index.rankings.net[0],'full ranking mismatch');
                  sel('rank','risk');assert(filtered.every(r=>r.dd<=.35),'DD filter');sel('rank','stability');assert(filtered.length>0&&filtered[0].global_id===db.index.rankings.stability[0],'stability');
                  go('swing');sel('lane','SWING-TIER');await curve();assert($('metrics').textContent.includes('Commissione effettiva'),'real tier unavailable');
                  sel('capital','5000');sel('flow','500');sel('cost','stress');
                  assert(currentPlot===null&&$('chartbox').hidden&&$('refChoice')&&!$('refChoice').value,'plotted another account without consent');
                  const ref=$('refChoice').options[1].value;sel('refChoice',ref);await curve();
                  assert(currentPlot.r.initial===10000&&currentPlot.r.monthly===0&&currentPlot.r.cost==='base','wrong reference');
                  assert($('chartnote').textContent.includes('conto di riferimento'),'unlabelled fallback');
                  assert(rowsById.get(selection).initial===5000&&rowsById.get(selection).monthly===500&&rowsById.get(selection).cost==='stress','scenario mutated');
                  let path=$('chart').querySelector('path').getAttribute('d');
                  document.querySelector('[data-mode="dd"]').click();
                  assert(path!==$('chart').querySelector('path').getAttribute('d'),'DD did not redraw');
                  document.querySelector('[data-mode="pnl"]').click();
                  const p=currentPlot, net=p.pnl[0].reduce((a,v)=>a+v,0);
                  assert(Math.abs(net-(p.nav[0].at(-1)-p.r.deposited))<.011,'P&L aggregation');
                  let blob;const original=URL.createObjectURL;URL.createObjectURL=o=>{blob=o;return 'blob:qa';};
                  const click=HTMLAnchorElement.prototype.click;HTMLAnchorElement.prototype.click=()=>{};
                  $('curveCsv').click();let content=await blob.text();assert(content.includes('drawdown_pct')&&content.includes(ref),'curve CSV');
                  $('csv').click();content=await blob.text();assert(content.includes('global_id')&&content.includes(rowsById.get(selection).global_id),'account CSV');
                  HTMLAnchorElement.prototype.click=click;URL.createObjectURL=original;
                  go('gold');sel('lane','GOLD-DIREZIONI');await curve();
                  assert(filtered.every(r=>r.lane==='GOLD-DIREZIONI')&&$('files').textContent.includes('ledgers.json.gz'),'long gold evidence');
                  go('swing');sel('lane','SWING-TIER-ALL');await curve();assert($('files').textContent.includes('costi-regimi.json.gz'),'full rolling fee grid');
                  go('pac');sel('lane','PAC-B');await curve();assert(filtered.every(r=>r.lane==='PAC-B'&&r.start==='2021-01-01'),'bills horizon');
                  assert($('files').textContent.includes('trades.json.gz'),'ledger link');
                  return {lanes:names.length,curves:db.curveIds.length,books:rows.length};
                })()""")
                self.assertEqual(passed['lanes'],6)
                self.assertGreater(passed['curves'],300)
                b.call('Emulation.setDeviceMetricsOverride',dict(width=390,height=844,deviceScaleFactor=1,mobile=False))
                self.assertTrue(b.js("document.documentElement.scrollWidth<=innerWidth+1"))
                print('Chromium offline',passed)
            finally:b.close()


if __name__=='__main__':
    unittest.main()
