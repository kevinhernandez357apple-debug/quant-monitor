'use strict';
const $=id=>document.getElementById(id);
const esc=x=>String(x??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const num=(v,d=2)=>v==null?'n.d.':Number(v).toLocaleString('it-IT',{minimumFractionDigits:d,maximumFractionDigits:d});
const usd=v=>v==null?'n.d.':num(v)+' $', pct=v=>v==null?'n.d.':num(v*100)+'%', pp=v=>v==null?'n.d.':num(v)+' pp';
const sections={multi:['Confronto multiasset','Tutti i mercati sulle stesse date, con il passivo del prodotto e il PAC globale VT.'],
 swing:['Swing','Strategie BTC ed ETH. Le campagne SWING-TIER applicano la tariffa Kraken al volume dei 30 giorni precedenti ogni eseguito.'],
 intraday:['Intraday','Strategie intraday su crypto spot e contratti OTC. La sede distingue le fonti dei prezzi.'],
 scalp:['Scalping','Regole di breve durata su EUR/USD e oro, con quantità minime, costi e latenza simulati.'],
 gold:['Oro M15','Replay su XAU/USD. La sede identifica la sorgente e la ricostruzione temporale del feed.'],
 pac:['PAC','Controlli passivi del ciclo e confronti ETF. Il lotto PAC-B include SGOV dal 2021.']};
const regionNames={bull:'Rialzo',bear:'Ribasso',sideways:'Laterale',side:'Laterale',unknown:'Regime ignoto',pre_session:'Prima seduta',change_5d:'5 giorni dal cambio',recovery_20d:'20 giorni di recupero',first_20_bull_sessions:'Prime 20 sedute rialziste',transition5:'5 giorni di transizione',bear_to_bull5:'5 giorni ribasso → rialzo',recovery5:'5 giorni di recupero',transition:'Transizione',early_recovery:'Primo recupero'};
const rowsById=new Map(),refByGroup=new Map(), colors=['#007768','#926722','#3e64a2'];
let db,rows,section='multi',page=0,selection=null,filtered=[],mode='nav',plotPromise,currentPlot,plotSeq=0,curveIds,rankPositions;
const period=r=>r.start+' → '+r.end;
const refKey=r=>[r.lane,r.asset,r.rule,r.venue,r.product,r.timeframe,r.start,r.end].join('\t');
const accountLabel=r=>usd(r.initial)+' iniziali · '+usd(r.monthly)+'/mese · '+r.cost+(r.cap==null?'':' · cap '+pct(r.cap));
const laneLabel=r=>r.lane+(r.replica?' · replica':'');
function allowed(r){return section==='multi'||(section==='swing'&&r.lane.startsWith('SWING'))||(section==='intraday'&&r.lane.startsWith('INTRADAY'))||(section==='scalp'&&r.lane.startsWith('SCALP'))||(section==='gold'&&r.lane.startsWith('GOLD'))||(section==='pac'&&(r.lane.startsWith('PAC')||r.is_passive));}
async function unpack(id){
 const node=$(id), raw=atob(node.textContent.trim()), bytes=new Uint8Array(raw.length);
 for(let i=0;i<raw.length;i++)bytes[i]=raw.charCodeAt(i);
 return new Response(new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'))).json();
}
function options(id,label,values,chosen){
 const wrap=document.createElement('label');wrap.append(document.createTextNode(label));
 const sel=document.createElement('select');sel.id=id;
 for(const [value,name] of values)sel.add(new Option(name,String(value)));
 sel.value=String(chosen);wrap.append(sel);$('filters').append(wrap);return sel;
}
function unique(xs){return [...new Set(xs)].sort();}
function drawFilters(){
 const prevs={};for(const s of $('filters').querySelectorAll('select'))prevs[s.id]=s.value;
 $('filters').replaceChildren();const inSection=rows.filter(allowed);
 const mk=(id,name,list,def)=>options(id,name,list,list.some(v=>String(v[0])===prevs[id])?prevs[id]:def);
 const lane=mk('lane','Campagna',[['all','Tutte'],...unique(inSection.map(r=>r.lane)).map(x=>[x,x])],'all');
 const inLane=inSection.filter(r=>lane.value==='all'||r.lane===lane.value);
 const periods=unique(inLane.map(period));
 const win=mk('period','Periodo',periods.map(x=>[x,x]),periods.includes(db.index.period.join(' → '))?db.index.period.join(' → '):periods[0]);
 const slice=inLane.filter(r=>period(r)===win.value);
 mk('asset','Mercato',[['all','Tutti'],...unique(slice.map(r=>r.asset)).map(x=>[x,x])],'all');
 mk('rule','Regola',[['all','Tutte'],...unique(slice.map(r=>r.rule)).map(x=>[x,x])],'all');
 mk('venue','Sede / feed',[['all','Tutti'],...unique(slice.map(r=>r.venue)).map(x=>[x,x])],'all');
 mk('capital','Capitale iniziale', [...new Set(slice.map(x=>x.initial))].sort((a,b)=>a-b).map(x=>[x,num(x,0)+' $']),10000);
 mk('flow','Versamento mensile',[...new Set(slice.map(x=>x.monthly))].sort((a,b)=>a-b).map(x=>[x,num(x,0)+' $']),0);
 mk('cost','Costi',unique(slice.map(x=>x.cost)).map(x=>[x,x==='base'?'Base':'Avversi']), 'base');
 mk('cap','Quota volume M1',[['ref','Riferimento'],['all','Tutte'],...unique(slice.filter(r=>r.cap!=null).map(x=>x.cap)).map(x=>[x,pct(x)])],'ref');
 mk('rank','Ordina per',[['net','Rendimento netto'],['risk','Rendimento con DD ≤ 35%'],['stability','Anni sopra il passivo']],'net');
 const common=win.value===db.index.period.join(' → ')&&$('capital').value==='10000'&&$('flow').value==='0'&&$('cost').value==='base'&&$('cap').value==='ref';
 if(section==='multi'&&common)mk('screen','Classifica pubblicata',[['execution','Filtro di eseguibilità'],['full','Tutte le ipotesi']],'execution');
 for(const el of $('filters').querySelectorAll('select'))el.onchange=()=>{page=0;selection=null;if(['lane','period','capital','flow','cost','cap'].includes(el.id))drawFilters();render();};
}
function render(){
 const a=$('asset').value,c=$('cap').value,t=$('rank').value;
 filtered=rows.filter(r=>allowed(r)&&($('lane').value==='all'||$('lane').value===r.lane)&&period(r)===$('period').value&&(a==='all'||r.asset===a)&&($('rule').value==='all'||r.rule===$('rule').value)&&($('venue').value==='all'||r.venue===$('venue').value)&&
 r.initial===+$('capital').value&&r.monthly===+$('flow').value&&r.cost===$('cost').value&&(c==='all'||(c==='ref'?(r.cap==null||r.cap===.0025):r.cap===+c))
 &&(t!=='risk'||r.dd<=.35)&&(t!=='stability'||(!r.is_passive&&r.won!=null&&r.worst!=null)));
 const official=$('period').value===db.index.period.join(' → ')&&$('capital').value==='10000'&&$('flow').value==='0'&&$('cost').value==='base'&&c==='ref';
 const positions=rankPositions[$('screen')?.value==='execution'?'execution':'full'][t];
 if(section==='multi'&&official)filtered=filtered.filter(r=>positions.has(r.global_id));
 filtered.sort((x,y)=>{
   if(official&&section==='multi')return positions.get(x.global_id)-positions.get(y.global_id);
   if(t==='stability')return y.won-x.won||y.worst-x.worst||y.excess_pp-x.excess_pp;
   return y.cagr-x.cagr||x.global_id.localeCompare(y.global_id);
 });
 if(!filtered.some(r=>r.global_id===selection))selection=filtered[0]?.global_id||null;
 const total=Math.ceil(filtered.length/8);page=Math.max(0,Math.min(page,total-1));
 $('n').textContent=num(filtered.length,0)+' conti · '+(section==='multi'&&official?'classifica dell’indice pubblicato':'scenari filtrati con indicazione del feed di replica');
 $('table').innerHTML=filtered.slice(page*8,page*8+8).map(r=>'<tr data-key="'+esc(r.global_id)+'" class="'+(r.global_id===selection?'sel':'')+'"><td><button>'+esc(r.asset+' · '+r.rule)+'</button><small>'+esc(laneLabel(r))+'</small></td><td>'+esc(r.venue+' · '+r.timeframe)+'</td><td>'+usd(r.final)+'</td><td>'+pct(r.cagr)+'</td><td>'+pct(r.own_cagr)+'</td><td>'+pct(r.vt_cagr)+'</td><td>'+pct(r.dd)+'</td></tr>').join('');
 for(const tr of $('table').rows)tr.onclick=()=>{selection=tr.dataset.key;render();};
 $('pg').textContent=total?'Pagina '+(page+1)+' di '+total:'Nessun conto';$('prev').disabled=page===0;$('next').disabled=page+1>=total;
 $('detail').hidden=!selection;$('csv').disabled=!filtered.length;
 if(selection)detail(rowsById.get(selection));
}
function tile(label,value){return '<div><small>'+esc(label)+'</small><strong>'+esc(value)+'</strong></div>';}
function dlCSV(name,head,data){
 const content='\ufeff'+[head,...data].map(row=>row.map(x=>'"'+String(x??'').replaceAll('"','""')+'"').join(',')).join('\r\n');
 const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([content],{type:'text/csv;charset=utf-8'}));a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000);
}
function detail(r){
 $('choice').textContent=r.asset+' · '+r.rule+' · '+r.timeframe;
 $('scen').textContent=[laneLabel(r),r.product,r.venue,period(r),accountLabel(r)].join('   /   ');
 const d=Object.fromEntries(db.dailyFields.map((k,i)=>[k,r.daily[i]]));
 $('kpis').innerHTML=[['Saldo finale',usd(r.final)],['Rendimento netto annuo',pct(r.cagr)],['Drawdown giornaliero',pct(r.dd)],['P&L medio / seduta',usd(d.mean_day_usd)]].map(x=>tile(...x)).join('');
 const hold=r.holding_minutes==null?'n.d.':r.holding_minutes>=1440?num(r.holding_minutes/1440)+' giorni':num(r.holding_minutes)+' min';
 let stats=[['Capitale versato',usd(r.deposited)],['Utile netto',usd(r.profit_usd)],['XIRR',pct(r.xirr_uniform_basis)],['Saldo PAC prodotto',usd(r.own_final)],['Scarto sul PAC',pp(r.excess_pp)],['Saldo PAC globale VT',usd(r.vt_final)],['Ordini / eseguiti riportati',num(r.orders,0)],['Operazioni complete',num(r.closed,0)],['Durata media operazione',hold],['Esposizione media',pct(r.exposure)],['Commissioni',usd(r.fees)],['Spread',usd(r.spread)],['Slippage',usd(r.slippage)],['Spread e slippage aggregati',usd(r.spread_slippage)],['Spread e impatto congiunti',usd(r.combined_spread_impact)],['Conversione valutaria',usd(r.fx_cost)],['Finanziamento',usd(r.financing)],['Costi addebitati',usd(r.charges_usd)],['Costo medio per eseguito',usd(r.charges_per_fill_usd)],['P&L realizzato',usd(r.realized_net)],['P&L aperto netto',usd(r.unrealized_net)],['Picco margine / patrimonio',pct(r.peak_margin)],['Riserva finale',usd(r.reserve??r.ending_reserve??r.terminal_reserve_usd)],['Anni sopra / sotto il PAC',r.won==null?'n.d.':r.won+' / '+r.lost],['Scarto annuale peggiore',pp(r.worst)],['Sopra il PAC ogni anno',r.perfect==null?'n.d.':r.perfect?'Sì':'No'],['Recupero DD (giorni)',num(r.dd_recovery_days??r.dd_peak_to_recovery_days??r.recovery_days,0)],['DD ancora aperto a fine periodo',(r.unrecovered_at_end??r.unrecovered??r.dd_unrecovered)==null?'n.d.':(r.unrecovered_at_end??r.unrecovered??r.dd_unrecovered)?'Sì':'No'],['DD infragiornaliero, limite stimato',pct(r.within_dd_upper??r.intraday_dd_upper??r.dd_intratrade_upper)],['Sedute positive / negative / piatte',[d.positive,d.negative,d.zero].map(v=>num(v,0)).join(' / ')],['Giorno solare medio',usd(d.mean_calendar_day_usd)],['Settimana media',usd(d.mean_week_usd)],['Mese medio',usd(d.mean_month_usd)],['Operazione chiusa media',usd(d.mean_closed_trade_usd)],['Seduta peggiore',usd(d.worst_day_usd)+' · '+(d.worst_day??'n.d.')],['Serie di sedute in perdita',num(d.max_losing_days,0)],['Scarto su VT',pp(r.vt_excess_pp)],['Scarto sul genitore',pp(r.excess_parent_pp)],['Scarto sul PAC, costi avversi',pp(r.stress_excess_pp)],['Scarto con cap stretto e costi avversi',pp(r.strict_excess_pp)],['Ordini sotto il minimo',num(r.excluded_minimum??r.skipped_under_minimum,0)]];
 if(r.lane.includes('TIER'))stats.push(['Fascia Kraken più alta',num(r.highest_tier,0)],['Commissione effettiva',num(r.effective_bp)+' bp'],['Massimo volume a 30 giorni',usd(r.max_prior30d)],['Saldo con tariffa fissa',usd(r.fixed_final)]);
 if(r.lane==='PAC-B')stats.push(['Saldo paniere di controllo',usd(r.mixed_passive_final)],['Saldo genitore',usd(r.parent_final)]);
 $('metrics').innerHTML=stats.map(x=>tile(...x)).join('');
 $('annual').innerHTML=Object.entries(r.annual).map(([k,v])=>'<div><span>'+esc(k)+'</span><b>'+pct(v)+'</b></div>').join('')||'n.d.';
 $('regimes').innerHTML=r.regimes.map(([name,days,pnl,ret,charges,fills,exp,held])=>'<div><span>'+esc(regionNames[name]??name)+' <small>· '+num(days,0)+' gg</small><small class="phasefoot">Costi '+usd(charges)+' · Eseguiti '+num(fills,0)+' · '+(held!=null?'Tempo in posizione '+pct(held):'Esp. '+pct(exp))+'</small></span><b>'+usd(pnl)+' <small>'+pct(ret)+'</small></b></div>').join('')||'n.d.';
 const links=db.files[r.lane]||[];
 $('evidenceNote').textContent=r.global_id+' · File nel percorso del repository. Il collegamento GitHub apre la cartella online.';
 $('files').innerHTML=links.map(x=>'<a href="'+esc(x)+'">'+esc(x.slice(x.indexOf('/')+1))+'</a>').join('')+'<a href="https://github.com/kevinhernandez357apple-debug/quant-monitor/tree/main/risultati/CICLO-07/'+encodeURIComponent(r.lane)+'">Cartella su GitHub ↗</a>';
 currentPlot=null;$('ref').replaceChildren();$('chartbox').hidden=true;$('curveCsv').disabled=true;plotSeq++;
 if(curveIds.has(r.global_id)){showCurve(r,false);return;}
 const refs=refByGroup.get(refKey(r))||[];
 if(!refs.length){$('ref').textContent='Serie giornaliera assente per questa regola, sede e finestra.';return;}
 const label=document.createElement('label');label.textContent='Curva assente per il conto selezionato. Per visualizzare un altro conto, scegli il riferimento.';
 const sel=document.createElement('select');sel.id='refChoice';sel.add(new Option('Seleziona un conto di riferimento',''));
 for(const ref of refs)sel.add(new Option(accountLabel(ref)+' · '+ref.venue,ref.global_id));
 sel.onchange=()=>{plotSeq++;currentPlot=null;$('chartbox').hidden=true;$('curveCsv').disabled=true;if(sel.value)showCurve(rowsById.get(sel.value),true);};label.append(sel);$('ref').append(label);
}
async function showCurve(r,fallback){
 const ticket=++plotSeq;
 try{
 const p=await (plotPromise??=unpack('plots'));if(ticket!==plotSeq)return;
 const [dateId,...keys]=p.paths[r.global_id],dates=p.dates[dateId],ff=new Set(db.flows[r.flows]),flows=dates.map(day=>ff.has(day)?r.monthly:0);
 const data=keys.map(k=>{let cents=0;return p.series[k].map(v=>(cents+=v)/100);});
 const pnl=data.map(arr=>arr.map((v,i)=>v-(i?arr[i-1]:r.initial)-flows[i]));
 const dd=data.map(arr=>{let units=1,peak=1;return arr.map((v,i)=>{units*=v/((i?arr[i-1]:r.initial)+flows[i]);peak=Math.max(peak,units);return (units/peak-1)*100;});});
 currentPlot={r,dates,flows,nav:data,pnl,dd};$('chartbox').hidden=false;$('curveCsv').disabled=false;
 $('chartnote').textContent=(fallback?'Curva del conto di riferimento · ':'Curva del conto selezionato · ')+accountLabel(r)+' · NAV giornaliero in centesimi di USD. P&L al netto dei versamenti. Il drawdown usa un indice depurato dai flussi.';
 drawChart();
 }catch(err){$('error').textContent='Impossibile leggere la curva. '+err.message;}
}
function drawChart(){
 if(!currentPlot)return;
 const p=currentPlot,series=p[mode],w=860,h=240,l=58,end=w-5,top=11,base=h-12;
 let lo=Infinity,hi=-Infinity;for(const arr of series)for(const v of arr){if(v<lo)lo=v;if(v>hi)hi=v;}
 if(lo===hi){lo-=1;hi+=1;}const x=i=>l+i/(p.dates.length-1)*(end-l),y=v=>base-(v-lo)/(hi-lo)*(base-top);
 $('legend').innerHTML=['Strategia / conto','PAC prodotto','PAC globale VT'].map((t,i)=>'<span style="color:'+colors[i]+'">● '+t+'</span>').join('');$('readout').textContent='';
 const unit=mode==='dd'?'%':' $',fg=mode==='pnl'?'P&L giornaliero':mode==='dd'?'Drawdown':'Patrimonio';
 $('chart').setAttribute('aria-label',fg+' del conto, passivo proprio e VT. '+p.dates[0]+' — '+p.dates.at(-1));
 let svg='';for(let k=0;k<=3;k++){const v=hi-(hi-lo)*k/3,py=y(v);svg+='<line x1="'+l+'" x2="'+end+'" y1="'+py+'" y2="'+py+'" stroke="#dce6e1"/><text x="'+(l-3)+'" y="'+(py+3)+'" text-anchor="end" fill="#526667" font-size="9">'+esc(new Intl.NumberFormat('it-IT',{notation:'compact',maximumFractionDigits:1}).format(v)+unit)+'</text>';}
 for(let j=2;j>=0;j--){let path='';for(let i=0;i<series[j].length;i++)path+=(i?'L':'M')+x(i).toFixed(1)+','+y(series[j][i]).toFixed(1);svg+='<path d="'+path+'" fill="none" stroke="'+colors[j]+'" stroke-width="'+(j===0?'1.8':'1.2')+'" opacity="'+(j===0?1:.8)+'"/>';}
 $('chart').innerHTML=svg+'<line id="cross" x1="0" x2="0" y1="8" y2="232" stroke="#567575" visibility="hidden"/>';
 $('chart').onpointermove=e=>{const b=$('chart').getBoundingClientRect(),pos=(e.clientX-b.left)/b.width*w;
 const i=Math.max(0,Math.min(p.dates.length-1,Math.round((pos-l)/(end-l)*(p.dates.length-1))));const line=$('cross');line.setAttribute('x1',x(i));line.setAttribute('x2',x(i));line.setAttribute('visibility','visible');
 $('readout').textContent=p.dates[i]+' · '+series.map(s=>num(s[i])+unit).join(' / ');};
 $('chart').onpointerleave=()=>{$('cross').setAttribute('visibility','hidden');$('readout').textContent='';};
 $('firstday').textContent=p.dates[0];$('lastday').textContent=p.dates.at(-1);
 for(const b of $('tabs').querySelectorAll('button'))b.classList.toggle('active',b.dataset.mode===mode);
}
function go(name){
 section=name;page=0;selection=null;$('filters').replaceChildren();$('title').textContent=sections[name][0];$('intro').textContent=sections[name][1];
 for(const b of $('nav').querySelectorAll('button'))b.setAttribute('aria-current',String(b.dataset.section===name));
 drawFilters();render();
}
async function start(){
 try{
 db=await unpack('book');curveIds=new Set(db.curveIds);
 rows=db.rows.map(vals=>Object.fromEntries(db.fields.map((k,i)=>[k,vals[i]])));db.rows=null;
 rankPositions=Object.fromEntries(Object.entries({full:db.index.rankings,execution:db.index.execution_screen}).map(([name,lists])=>[name,Object.fromEntries(Object.entries(lists).map(([k,ids])=>[k,new Map(ids.map((id,i)=>[id,i]))]))]));
 for(const r of rows){rowsById.set(r.global_id,r);if(curveIds.has(r.global_id)){const g=refKey(r);if(!refByGroup.has(g))refByGroup.set(g,[]);refByGroup.get(g).push(r);}}
 for(const name of Object.keys(sections)){const b=document.createElement('button');b.dataset.section=name;b.textContent=sections[name][0];b.onclick=()=>go(name);$('nav').append(b);}
 for(const b of $('tabs').querySelectorAll('button'))b.onclick=()=>{mode=b.dataset.mode;drawChart();};
 $('prev').onclick=()=>{page--;render();};$('next').onclick=()=>{page++;render();};
 $('csv').onclick=()=>{const cols=db.fields.filter(k=>!['daily','annual','regimes','flows'].includes(k));dlCSV('quant-monitor-conti.csv',cols,filtered.map(r=>cols.map(k=>r[k])));};
 $('curveCsv').onclick=()=>{const p=currentPlot;if(!p)return;dlCSV('quant-monitor-curva.csv',['conto','date','nav_usd','pac_prodotto_usd','vt_usd','versamento_usd','pnl_usd','drawdown_pct'],p.dates.map((d,i)=>[p.r.global_id,d,...p.nav.map(s=>s[i]),p.flows[i],Number(p.pnl[0][i].toFixed(2)),p.dd[0][i]]));};
 go('multi');document.documentElement.dataset.ready='yes';
 }catch(err){$('error').textContent='Caricamento non riuscito. '+err.message;}
}
start();
