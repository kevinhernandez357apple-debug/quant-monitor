'use strict';
const el=id=>document.getElementById(id);
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const n=(v,dp=2)=>v==null?'n.d.':Number(v).toLocaleString('it-IT',{minimumFractionDigits:dp,maximumFractionDigits:dp});
const money=v=>v==null?'n.d.':n(v)+' $',pct=v=>v==null?'n.d.':n(100*v)+'%',unique=xs=>[...new Set(xs)].sort();
const dates=r=>r.start+' → '+r.end;
const explanations={'Tutti':'Confronto con la liquidità USD e il passivo dello stesso prodotto, sulla finestra selezionata.',
  'Swing':'Crypto con minimi di sede e cap primario, oro tramite ETC Xetra e CFD con finanziamento. I controlli orari compaiono tra le alternative.',
  'Intraday':'Operazioni in giornata su crypto, Forex e oro, inclusa l’analisi delle decisioni FOMC. Ogni periodo riparte dal capitale selezionato.',
  'Scalping':'Microstruttura crypto: IMB1 osserva lo sbilanciamento al miglior bid/ask su M1 con uscita dopo cinque minuti.'};
const labels={bull:'Rialzo',bear:'Ribasso',sideways:'Laterale',warmup:'Warm-up',unknown:'Non classificato'};
const color=['#007768','#926722','#3e64a2'];
let db,all=[],sector='Tutti',list=[],page=0,active=null,mode='nav',seriesPromise=null,chart=null,ticket=0;
async function unpack(id){const raw=atob(el(id).textContent.trim()),buf=new Uint8Array(raw.length);for(let i=0;i<raw.length;i++)buf[i]=raw.charCodeAt(i);return new Response(new Blob([buf]).stream().pipeThrough(new DecompressionStream('gzip'))).json();}
function opt(id,label,values,preferred){
 const tag=document.createElement('label');tag.textContent=label;const sel=document.createElement('select');sel.id=id;values.forEach(([v,l])=>sel.add(new Option(l,v)));
 sel.value=values.some(x=>String(x[0])===String(preferred))?String(preferred):String(values[0]?.[0]??'');tag.append(sel);el('filters').append(tag);return sel;
}
function menuOpts(values){return [['*','Tutti'],...unique(values).map(x=>[x,x])];}
function filters(){
 const prev=Object.fromEntries(Array.from(el('filters').querySelectorAll('select'),s=>[s.id,s.value]));
 el('filters').replaceChildren();let pool=all.filter(r=>sector==='Tutti'||r.type===sector);
 const lane=opt('lane','Campagna',menuOpts(pool.map(r=>r.lane)),prev.lane??'*').value;pool=pool.filter(r=>lane==='*'||r.lane===lane);
 const venue=opt('venue','Sede / feed',menuOpts(pool.map(r=>r.venue)),prev.venue??'*').value;pool=pool.filter(r=>venue==='*'||r.venue===venue);
 const a=opt('asset','Mercato',menuOpts(pool.map(r=>r.asset)),prev.asset??'*').value;pool=pool.filter(r=>a==='*'||r.asset===a);
 const wins=unique(pool.map(dates));const pref=sector==='Scalping'?'2026-02-01 → 2026-02-21':'2020-01-01 → 2025-12-31';const chosen=wins.includes(prev.period)?prev.period:(wins.includes(pref)?pref:wins.sort((a,b)=>b.localeCompare(a))[0]);
 opt('period','Periodo',wins.map(x=>[x,x]),chosen);
 opt('initial','Capitale iniziale',[100,1000,10000].map(x=>[x,n(x,0)+' $']),prev.initial??'1000');
 opt('cost','Costi',[['base','Base'],['stress','Avversi']],prev.cost??'base');
 opt('scope','Tipo di conto',[['all','Strategie e controlli'],['strategy','Solo strategie'],['control','Solo controlli']],prev.scope??'all');
 opt('rank','Ordina per',[['net','Rendimento totale'],['edge','Scarto sul passivo'],['freq','Operazioni / seduta'],['dd','Drawdown crescente']],prev.rank??'net');
 for(const s of el('filters').querySelectorAll('select'))s.onchange=()=>{page=0;active=null;if(['lane','venue','asset'].includes(s.id))filters();render();};
}
function go(name){
 sector=name;active=null;page=0;el('search').value='';el('filters').replaceChildren();filters();
 el('title').textContent=name==='Tutti'?'Strategie attive':name;el('caption').textContent=explanations[name];
 for(const b of el('menu').querySelectorAll('button'))b.setAttribute('aria-current',String(b.dataset.type===name));
 render();
}
function render(){
 const raw=el('search').value.toLowerCase().trim(),scope=el('scope').value;
 list=all.filter(r=>(sector==='Tutti'||r.type===sector)&&(el('lane').value==='*'||r.lane===el('lane').value)&&(el('venue').value==='*'||r.venue===el('venue').value)
  &&(el('asset').value==='*'||r.asset===el('asset').value)&&r.initial===+el('initial').value&&r.cost===el('cost').value&&dates(r)===el('period').value
  &&(scope==='all'||(scope==='control')===r.is_control)&&(!raw||[r.asset,r.venue,r.product,r.rule,r.key].join(' ').toLowerCase().includes(raw)));
 const col={net:'total_return_pct',edge:'excess_own_usd',freq:'closed_day',dd:'dd'}[el('rank').value];
 list.sort((a,b)=>(el('rank').value==='dd'?1:-1)*(a[col]-b[col])||a.key.localeCompare(b.key));
 const pages=Math.ceil(list.length/8);page=Math.max(0,Math.min(page,pages-1));if(!list.some(r=>r===active))active=list[0]||null;
 el('n').textContent=n(list.length,0)+' conti per lo scenario selezionato · '+n(db.shown,0)+' conti consultabili su '+n(db.accountCount,0)+' registrati';
 el('table').innerHTML=list.slice(page*8,page*8+8).map((r,i)=>'<tr data-i="'+(page*8+i)+'" class="'+(r===active?'sel':'')+'"><td><button>'+esc(r.asset+' · '+r.rule)+'</button><small>'+esc(r.lane+' · '+r.tf+(r.is_control?' · controllo':''))+'</small></td><td>'+esc(r.venue)+'</td><td>'+n(r.final)+'</td><td>'+n(r.total_return_pct)+'%</td><td>'+n(r.own_final)+'</td><td>'+n(r.excess_own_usd)+'</td><td>'+pct(r.dd)+'</td><td>'+n(r.closed_week)+'</td></tr>').join('');
 for(const tr of el('table').rows)tr.onclick=()=>{active=list[+tr.dataset.i];render();};
 el('page').textContent=pages?'Pagina '+(page+1)+' di '+pages:'Nessun conto';el('prev').disabled=page===0;el('next').disabled=page+1>=pages;el('detail').hidden=!active;
 if(active)selectAccount(active);
}
function tile(k,v){return '<div><small>'+esc(k)+'</small><strong>'+esc(v)+'</strong></div>';}
function selectAccount(r){
 active=r;++ticket;chart=null;el('chartpan').hidden=true;el('download').disabled=true;el('chartmsg').textContent='';
 el('selected').textContent=r.asset+' · '+r.rule+' · '+r.tf;
 el('meta').textContent=[r.lane,r.product,r.venue,dates(r),money(r.initial),r.cost==='base'?'costo base':'costo avverso',r.sample].filter(Boolean).join(' / ');
 el('kpis').innerHTML=[['Saldo netto finale',money(r.final)],['Utile rispetto alla liquidità',money(r.final-r.cash_final)],['Scarto sul PAC',money(r.excess_own_usd)],['Drawdown del motore',pct(r.dd)]].map(k=>tile(...k)).join('');
 const stats=[['Capitale iniziale / liquidità',money(r.cash_final)],['Saldo PAC prodotto',money(r.own_final)],['Saldo VT',money(r.vt_final)],['Scarto su VT',money(r.excess_vt_usd)],['Rendimento totale',n(r.total_return_pct)+'%'],['Utile su entrambi i controlli',r.beats_both?'Sì':'No'],
 ['Round trip completi',n(r.closed,0)],['Ordini / eseguiti registrati',n(r.orders,0)],['Round trip per seduta',n(r.closed_day,3)],['Round trip per settimana del campione',n(r.closed_week,3)],['Round trip per settimana standard',n(r.standard_week_trades,3)],['Durata media round trip',r.duration==null?'n.d.':r.duration>=1440?n(r.duration/1440)+' giorni':n(r.duration)+' min'],
 ['Sedute comprese',n(r.days,0)],['Settimane comprese',n(r.weeks,0)],['Giorni positivi',n(r.positive_days,0)],['Giorni negativi',n(r.negative_days,0)],['Giorni senza variazione',n(r.zero_days,0)],['Utile medio per seduta',money(r.mean_day)],['Seduta positiva media',money(r.mean_win_day)],['Seduta negativa media',money(r.mean_loss_day)],['Seduta peggiore',money(r.worst_day)],['Utile medio per round trip',money(r.net_per_trade)],['Esposizione',pct(r.exposure)],['P&L realizzato',money(r.realized)],['P&L aperto netto',money(r.unrealized)],['Lordo ai midpoint',money(r.gross_mid)],['Volume negoziato',money(r.turnover_usd??r.turnover)],['Commissioni',money(r.fees)],['Tariffa effettiva, bp',n(r.effective_fee_bp)],['Spread',money(r.spread)],['Slippage',money(r.slippage)],['Finanziamento',money(r.financing)],['Cambio addebitato',money(r.fx_cost??r.conversion_costs??r.fx_conversion_initial)],['Riserva uscita cambio',money(r.fx_terminal_reserve)],['Costo totale riportato',money(r.charges)],['DD giornaliero riportato',pct(r.dd_daily)],['Limite DD intratrade',pct(r.dd_intraday_bound??r.dd_intratrade_upper??r.within_dd_upper)],['p corretta di Holm',r.p_holm==null?'n.d.':n(r.p_holm,4)]];
 el('metrics').innerHTML=stats.map(a=>tile(...a)).join('');
 el('regimes').innerHTML=r.regimes.map(a=>'<tr><td>'+esc(labels[a[0]]??a[0])+'</td>'+a.slice(1).map((v,i)=>'<td>'+(i===8?pct(v):n(v,[0,2].includes(i)?0:2))+'</td>').join('')+'</tr>').join('')||'<tr><td colspan="10">Dati per regime assenti</td></tr>';
 el('ident').textContent=r.key;
 const names=Object.keys(db.files).filter(k=>k.startsWith(r.lane+'/')&&k.includes(r.version==='principale'?'':r.version));
 const selectedLinks=(db.links[r.lane]??[]).filter(k=>r.lane!=='SWING'||(r.version==='minimi-'?k.endsWith('/README.md')||k.includes('/minimi-'):!k.includes('/minimi-')));
 const paths=[...selectedLinks,...names.filter(x=>r.lane!=='SWING'||(r.version==='minimi-'?x.includes('/minimi-'):x==='SWING/accounts.json.gz'||x==='SWING/curves.json.gz'))];
 el('files').innerHTML=unique(paths).map(x=>'<a href="'+esc(x)+'">'+esc(x.split('/').at(-1))+'</a>').join('');
 if(r.reference){plot(r);return;}
 el('chartmsg').textContent='Curva giornaliera assente per questo conto. Le metriche qui sopra si riferiscono al capitale e alla finestra selezionati.';
 const other=all.find(s=>s.reference&&s.lane===r.lane&&s.version===r.version&&s.rule===r.rule&&s.product===r.product&&s.asset===r.asset&&s.tf===r.tf&&s.venue===r.venue&&s.start===r.start&&s.end===r.end);
 if(other){const btn=document.createElement('button');btn.className='refbtn';btn.textContent='Visualizza riferimento '+money(other.initial)+' · '+other.cost;btn.onclick=()=>plot(other,true);el('chartmsg').append(btn);}
}
async function plot(r,reference=false){
 const serial=++ticket;
 try{
 const data=await(seriesPromise??=unpack('series'));if(serial!==ticket)return;
 const [di,si,pi]=data.traces[r.key],ds=data.dates[di];
 const decode=k=>{let q=0;return data.series[k].map(v=>(q+=v)/10000);};const vals=[decode(si),decode(pi),ds.map(()=>r.cash_final)];
 chart={values:vals,dd:vals.map(a=>{let peak=r.initial;return a.map(x=>{peak=Math.max(x,peak);return 100*(x/peak-1);});}),dates:ds,r};
 el('chartpan').hidden=false;el('download').disabled=false;
 el('chartmsg').textContent=(reference?'Curva di un altro conto di riferimento · ':'Curva del conto selezionato · ')+money(r.initial)+' iniziali · '+r.cost+' · '+r.venue+' · '+dates(r);
 draw();
 }catch(e){el('error').textContent='Errore nella curva. '+e.message;}
}
function draw(){
 if(!chart)return;const p=chart,s=mode==='nav'?p.values:p.dd;
 const lo0=Math.min(...s.map(x=>Math.min(...x))),hi0=Math.max(...s.map(x=>Math.max(...x)));
 const lo=hi0===lo0?lo0-1:lo0,hi=hi0===lo0?hi0+1:hi0,l=62,end=890,top=12,base=230,X=i=>l+(end-l)*i/Math.max(1,p.dates.length-1),Y=v=>base-(base-top)*(v-lo)/(hi-lo);
 const unit=mode==='nav'?' $':'%',tip=mode==='nav'?'Patrimonio':'Drawdown';let svg='';
 for(let k=0;k<4;k++){const v=hi-(hi-lo)*k/3;svg+='<line x1="'+l+'" y1="'+Y(v)+'" x2="'+end+'" y2="'+Y(v)+'" stroke="#d8e5df"/><text x="'+(l-3)+'" y="'+(Y(v)+3)+'" font-size="10" text-anchor="end" fill="#526667">'+esc(new Intl.NumberFormat('it-IT',{notation:'compact'}).format(v)+unit)+'</text>';}
 for(let j=2;j>=0;j--){const line=s[j].map((v,i)=>(i?'L':'M')+X(i).toFixed(1)+','+Y(v).toFixed(1)).join('');svg+='<path d="'+line+'" fill="none" stroke="'+color[j]+'" stroke-width="'+(j===0?'1.8':'1.25')+'"/>';if(s[j].length===1)svg+='<circle cx="'+l+'" cy="'+Y(s[j][0])+'" r="3" fill="'+color[j]+'"/>';}
 el('plot').innerHTML=svg;el('plot').setAttribute('aria-label',tip+' giornaliero per strategia, PAC e liquidità');
 el('plot').onpointermove=e=>{const box=el('plot').getBoundingClientRect();const i=Math.max(0,Math.min(p.dates.length-1,Math.round(((e.clientX-box.left)/box.width*900-l)/(end-l)*(p.dates.length-1))));el('hover').textContent=p.dates[i]+' · '+s.map(v=>n(v[i])+unit).join(' / ');};
 el('plot').onpointerleave=()=>el('hover').textContent='';el('hover').textContent='';
 el('day0').textContent=p.dates[0];el('day1').textContent=p.dates.at(-1);el('nav').classList.toggle('active',mode==='nav');el('dd').classList.toggle('active',mode==='dd');
}
function csv(){
 if(!chart)return;const p=chart;const head='conto,data,nav_usd,pac_usd,cash_usd,drawdown_pct';const text=[head,...p.dates.map((v,i)=>[p.r.key,v,...p.values.map(a=>a[i]),p.dd[0][i]].join(','))].join('\r\n');
 const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([text],{type:'text/csv;charset=utf-8'}));a.download='quant-monitor-ciclo08-curva.csv';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000);
}
async function start(){
 try{
 db=await unpack('database');all=db.rows.map(vals=>Object.fromEntries(db.fields.map((k,i)=>[k,vals[i]])));db.rows=null;
 for(const k of Object.keys(explanations)){const btn=document.createElement('button');btn.dataset.type=k;btn.textContent=k==='Tutti'?'Tutti i mercati':k;btn.onclick=()=>go(k);el('menu').append(btn);}
 el('prev').onclick=()=>{page--;render();};el('next').onclick=()=>{page++;render();};el('search').oninput=()=>{page=0;active=null;render();};el('download').onclick=csv;
 el('nav').onclick=()=>{mode='nav';draw();};el('dd').onclick=()=>{mode='dd';draw();};go('Tutti');document.documentElement.dataset.ready='yes';
 }catch(err){el('error').textContent='Caricamento non riuscito. '+err.message;}
}
start();
