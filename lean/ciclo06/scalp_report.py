"""Render the registered scalping diagnostic from verified dollar and timing components."""
from .scalp import CONFIG, PUBLIC, paths


def number(x, digits=2):
    return format(x,f',.{digits}f').replace(',','@').replace('.',',').replace('@','.')


def render():
    results=paths.read(PUBLIC/'conti.json.gz')
    records={(r['venue'],r['asset'],r['rule'],r['period'],r['cost'],r['deposit']):r for r in results}
    main=[r for r in results if r['period']=='common' and r['cost']=='base' and not r['deposit']]
    receipt=paths.read(PUBLIC/'ricevuta.json')
    text = ['# Perché le dodici regole di scalping hanno perso',
            '',
            'Astra Pro, tra gennaio 2017 e settembre 2026 otto regole hanno avuto un utile lordo ai midpoint negli istanti effettivi del replay. Tutte e dodici hanno chiuso in perdita dopo i costi. I due esempi con più margine lordo in dollari sono il breakout EUR/USD a cinque minuti e il ritorno alla media sull’oro a trenta minuti. Il primo richiederebbe di ridurre i costi dell’86,7% per pareggiare agli stessi orari e quantità, il secondo del 93,8%. Con la stessa strategia le quantità cambiano al variare del capitale. Queste soglie valgono sulla sequenza di operazioni osservata. [Specifica registrata prima della stima](protocollo.json) · [Segnali e scenari originali](../../SCALP-05/README.md)',
            '',
            '## Conto da 10.000 USD senza apporti, costi base',
            '',
            'Il lordo è il movimento del midpoint fra ingresso e uscita, nel verso della posizione, moltiplicato per la quantità realmente ammessa nel simulatore. Spread, commissioni e slippage in tabella sono spese in USD da sottrarre. Il finanziamento è zero su tutti i trade osservati. Il 2026 entra nei totali fino al 30 settembre; la colonna «anni lordi positivi» comprende i nove anni interi 2017–2025. Un anno senza trade non conta come positivo.',
            '',
            '| Mercato | Segnale | Trade | Lordo USD | Spread USD | Commissioni USD | Slippage USD | Netto USD | Anni lordi positivi |',
            '|---|---|---:|---:|---:|---:|---:|---:|---:|']
    for r in main:
        text.append('| '+' | '.join([r['asset'],r['rule'],number(r['n'],0),
                   *(number(r[k]) for k in ('gross_mid','spread','fees','slippage','net')),
                   f"{r['positive_complete_gross_years']}/9"])+' |')
    text += ['',
        'Su EUR/USD BO5 il lordo è positivo in ciascuno dei nove anni completi, ma nel 2026 parziale perde 25,51 USD già prima dei costi. Nei nove anni completi il netto è negativo ogni anno. Il costo attribuito maggiore è la commissione, 721,90 USD. Su XAU/USD MR30 il costo maggiore è lo spread, 1.654,58 USD. Il suo lordo è positivo soltanto in quattro anni completi; il 2025 contribuisce per 106,15 USD ai 158,14 USD complessivi. Tolti i tre migliori trade, il lordo EUR/USD BO5 scende a 132,05 USD e quello XAU/USD MR30 a 106,74 USD. [Conti, attribuzione per anno e concentrazione per trade](conti.json.gz)',
        '',
        '## Costo di pareggio e sensibilità al feed',
        '',
        'La soglia per lato è espressa in punti base di controvalore complessivamente negoziato in entrata e uscita. Un valore negativo indica che, con questa sequenza, anche eliminare tutti i costi lascerebbe una perdita. Le quattro colonne sul 2023–2024 riavviano entrambi i conti con 10.000 USD e applicano le stesse tariffe a ciascun feed. I diversi bid e ask incidono sia sulla tempistica dei trigger sia sul costo dello spread.',
        '',
        '| Mercato e regola | Pareggio per lato, bp | Costo osservato per lato, bp | 2023–24 lordo HistData | Lordo Exness | Netto HistData | Netto Exness |',
        '|---|---:|---:|---:|---:|---:|---:|']
    for r in main:
        h,e=[records[v,r['asset'],r['rule'],'audit23','base',0] for v in ('HistData','Exness')]
        text.append('| '+' | '.join([r['asset']+' '+r['rule'],number(r['break_even_one_way_bps'],3),
                                     number(r['observed_one_way_cost_bps'],3),number(h['gross_mid']),number(e['gross_mid']),
                                     number(h['net']),number(e['net'])])+' |')
    text += ['',
        'Su EUR/USD BO5 il lordo 2023–2024 rimane positivo su entrambi i feed e scende da 33,30 a 18,22 USD su Exness. Il netto scende da −185,97 a −307,43 USD. Su XAU/USD MR30 il cambio di feed inverte il segno lordo. QI5 sui due anni completa **un trade EUR/USD su HistData e cinque su Exness**, per un saldo netto di +0,22 e +2,95 USD. Sull’oro sono rispettivamente zero e un trade. Sul periodo comune i soli 15 trade EUR/USD e quattro su oro rendono il lordo di QI5 dipendente da pochissime osservazioni. [Verifica indipendente dei due feed](../../AUDIT-05/README.md)',
        '',
        '## Cambiando i costi cambiano anche i trade',
        '',
        'A quantità e orari fissati il maggior costo diretto del passaggio a stress su EUR/USD BO5 vale 1.272,94 USD. Poi il ritardo passa da uno a tre secondi (−4,84 USD), il nuovo slippage cambia il livello da cui sono ancorati stop e target (+10,44 USD) e si ricalcola la quantità sul conto stressato (+189,43 USD). L’ultimo contributo positivo riflette una minore esposizione dopo le perdite. Su XAU/USD BO5 le quattro differenze sono −1.822,80, +1,83, −40,86 e +720,88 USD. L’attribuzione è sequenziale. Se si cambia l’ordine, gli effetti che interagiscono possono ripartirsi diversamente. Ogni tabella riporta anche opportunità mancate, nuove date, cambi del motivo di uscita e del timestamp. [Passaggi e dimensionamento su entrambe le ipotesi di apporto](percorsi.json.gz)',
        '',
        'Ricalcolando invece da capo anche gli stop e i target a midpoint, con ritardo e costi zero e quantità endogene, EUR/USD BO5 produrrebbe +251,01 USD e XAU/USD MR30 +121,28 USD. Sono esiti teorici di un mercato senza attriti. Il midpoint indicativo non garantisce che si potesse eseguire la quantità richiesta. Commissione, slippage e assenza di profondità restano ipotesi di simulazione. Le osservazioni dello stesso anno, le regole che condividono il segnale e le finestre sovrapposte sono dipendenti.',
        '',
        '## Decisione e riproduzione',
        '',
        'Archiviare le dodici regole alle condizioni testate. Il caso con l’evidenza lorda più regolare è EUR/USD BO5, ma il suo vantaggio è appena 0,077 punti base per lato rispetto a 0,580 di costo osservato. Anche lo spread da solo supera il lordo su questa regola e su XAU/USD MR30. La riapertura richiede nuovi dati di quantità eseguibile e un costo realmente documentato sotto la soglia sulla stessa sede. [Criterio di riapertura già congelato](../../SCALP-05/prosecuzione.json)',
        '',
        f"Sono stati riconciliati tutti i {receipt['original_accounts']} conti precedenti, 240 HistData e 48 Exness. Le 24 simulazioni aggiuntive sono controlli al midpoint. Gli scarti massimi sono inferiori a un milionesimo di USD per singolo trade e per saldo. Ogni registro copre anche gli importi versati. Per gli scenari HistData i risultati riproducono i singoli eseguiti congelati; su Exness sono confrontati separatamente conteggio e saldo per ognuno dei 48 conti. [Ricevuta e impronte](ricevuta.json) · [Attribuzione per singolo trade, periodo comune base e campione Exness](trade.json.gz) · [Codice](../../../lean/ciclo06/scalp.py)",
        '',
        'Dalla radice del repository, con gli archivi locali ai digest dichiarati, usare:',
        '',
        '```sh',
        'OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 -m lean.ciclo06.scalp',
        'python3 -m lean.ciclo06.scalp_report',
        "python3 -m unittest discover -s tests -p 'test_ciclo06_scalp.py'",
        '```','']
    (PUBLIC/'README.md').write_text('\n'.join(text))


if __name__=='__main__':
    render()
