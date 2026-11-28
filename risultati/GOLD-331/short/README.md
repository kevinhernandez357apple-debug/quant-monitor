# Quanto ha contribuito lo short nei lotti 23–26?

**Nessuna delle otto regole long/short chiude sopra la corrispondente long/flat in alcuno dei sei scenari.** Si tratta di 48 confronti sul conto continuo XAU/USD dal 21 maggio 2010 al 13 novembre 2026. Anche i 96 confronti delle strategie con short limitato al 25% o 50% contro le rispettive long/flat hanno un saldo differenziale negativo. Entrambi i membri di ciascuna coppia partono con 10.000 USD e ricevono i medesimi flussi previsti dal singolo scenario. [Differenze annuali nei sei scenari](annualita.md) · [Risultati monetari per coppia](confronti.json)

Rispetto al genitore **long/short senza riduzione del target**, il cap migliora il saldo in 95 confronti su 96. L’eccezione è G127-04-LS contro G123-04-LS nel caso base senza versamenti, con −19,08 USD. Un risultato può recuperare parte del costo dell’esposizione corta e restare sotto la versione long/flat della stessa regola.

## Le otto coppie nel caso base con 500 USD mensili

Tutti i dati monetari sono in USD. Le colonne nette di ciascun lato comprendono mercato, attriti di negoziazione imputati al lato e finanziamento. Per ottenere il differenziale finale va aggiunta la variazione firmata della riserva di liquidazione. Gli anni vinti confrontano i TWR fra LS e LF nelle 15 annualità complete. Il drawdown è quello del NAV unitizzato rilevato a fine giornata. Valori positivi dell’ultima colonna indicano peggioramento del drawdown.

| LS | LF | Lordo short | Netto short | Differenza netta long | Differenza di riserva | Differenza saldo | Anni LS sopra LF | Differenza DD (pp) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| G123-02-LS | G123-01-LF | -8.292,58 | -11.399,30 | +562,80 | -0,00 | -10.836,50 | 5 | +22,68 |
| G123-04-LS | G123-03-LF | -2.182,74 | -3.723,88 | +911,71 | -0,00 | -2.812,17 | 7 | +16,28 |
| G124-02-LS | G124-01-LF | +10.400,62 | -13.107,86 | +3.083,11 | -0,00 | -10.024,75 | 3 | +24,32 |
| G124-04-LS | G124-03-LF | +5.882,78 | -14.147,24 | +1.391,76 | -0,00 | -12.755,48 | 2 | +22,09 |
| G125-02-LS | G125-01-LF | -4.231,14 | -26.763,71 | -20.292,72 | +8,82 | -47.047,61 | 4 | +21,56 |
| G125-04-LS | G125-03-LF | +409,88 | -27.138,92 | -21.672,41 | -22,78 | -48.834,11 | 4 | +17,84 |
| G126-02-LS | G126-01-LF | -41.749,52 | -49.770,87 | -890,66 | -13,96 | -50.675,50 | 4 | +30,27 |
| G126-04-LS | G126-03-LF | -46.850,15 | -52.667,04 | -1.147,90 | -0,00 | -53.814,94 | 4 | +40,25 |

**G124-02-LS** guadagna 10.400,62 USD sui movimenti lordi del prezzo mentre è corta. Sul medesimo lato spende 15.623,88 USD di spread, 3.942,30 USD di commissioni e 3.942,30 USD di slippage. Nel caso base il registro riporta zero finanziamento short per questa regola intraday. Il netto corto è −13.107,86 USD. Il differente percorso della parte lunga recupera 3.083,11 USD.

**G125-04-LS** realizza 409,88 USD lordi sulle posizioni corte, sostiene 7.630,98 USD di finanziamento corto e perde anche 31.635,03 USD di P&L lordo sui lunghi rispetto alla LF. In media temporale detiene 2,47 once lunghe in meno. L’effetto del patrimonio disponibile sugli ordini futuri incide quindi anche durante l’esposizione lunga.

## Peso richiesto e rischio osservato

Il motore applica il limite all’ingresso e agli incrementi della posizione. Sulla stessa quantità, sia il prezzo dell’oro sia il NAV liquidabile cambiano mentre il conto detiene la posizione. Nel base con versamenti, tra le otto configurazioni per livello, i picchi corti osservati vanno dal 104,48% al 114,36% per il target massimo del 100%, dal 25,28% al 26,48% per il cap 25% e dal 50,81% al 55,10% per il cap 50%. La tabella riporta peso medio e massimo all’ingresso, media su tutto il periodo, media durante la detenzione corta, picco e frazione di detenzione sopra il cap. [Esposizione delle 24 strategie](esposizione.md)

Le osservazioni comprendono le aperture prima e dopo versamenti ed eseguiti, le chiusure H1 e i rollover. I rapporti usano il nozionale al midpoint diviso per il NAV liquidabile. La media temporale mantiene l’ultimo valore osservato fino all’evento successivo, weekend compresi. Il confronto con la media lorda ufficiale ricostruisce la stessa convenzione. La massima escursione tra due quotazioni rimane sconosciuta.

## Riconciliazione e significato dell’arrotondamento

1. Ciascun movimento del midpoint viene moltiplicato per l’inventario già presente prima dell’osservazione. Il segno dell’inventario assegna il profitto lordo alla parte lunga o corta. Un’inversione paga spread, commissioni e slippage su tutte le once negoziate. La quota imputata a ciascun lato dipende dalle once chiuse e aperte. Gli addebiti per rollover sono attribuiti alla posizione presente all’ora dell’addebito.
2. Il conto in cassa parte da 10.000 USD. Versamenti, controvalori dei fill, commissioni, slippage e addebiti di finanziamento ne ricostruiscono il percorso. Il saldo di liquidazione è cassa più inventario al midpoint meno riserva. Il tasso sulla liquidità è zero. Le differenze di cassa a fine segmento sono esposte come saldi patrimoniali. Sommarle nuovamente al P&L conterebbe due volte gli stessi movimenti.
3. A ogni revisione ammissibile, comprese le revisioni senza fill, si calcola il target frazionario sul **NAV effettivo prima dell’ordine**. Si applica separatamente il limite di rischio 1× dopo gli attriti usando il medesimo inventario iniziale del conto reale, quindi il troncamento a once intere. Il replay verifica che il risultato intero coincida con tutte le posizioni post-revisione. La posizione frazionaria di riferimento resta fissa sino alla prossima revisione. Il P&L lordo di ciascun lato si scompone così in target teorico, variazione per limite di rischio e variazione per troncamento intero. Queste tre voci **sommano al lordo effettivo**. Il calcolo misura l’effetto locale della granularità lungo il conto realmente simulato. Una simulazione frazionaria autofinanziata svilupperebbe un altro NAV e altri ordini.
4. Per ogni coppia e segmento la variazione di profitto riconcilia le sei componenti di mercato (tre per lato), le differenze di spread osservato, maggiorazione dello spread, commissioni, slippage, finanziamento lungo e corto e variazione della riserva. Il segno positivo indica un contributo al vantaggio del candidato. Le voci di *by_side_usd* forniscono una seconda lettura degli stessi termini. Il profitto di segmento è netto dei flussi. La somma delle differenze di profitto nei 17 segmenti è uguale alla differenza di saldo finale. I differenziali annuali di TWR utilizzano invece la serie unitizzata e sono espressi in punti percentuali.

Nel medesimo scenario i calendari, le scadenze, i target comuni, le date e gli importi dei versamenti coincidono per le due strategie. Le 32 configurazioni corrispondono a 192 conti attivi già archiviati. Gli otto confronti LS–LF e i sedici confronti sulle due diverse basi (cap–LS e cap–LF) producono **240 confronti appaiati**, ciascuno sul periodo intero e nei 17 segmenti annuali. Il 2010 e il 2026 sono parziali. Nessuno dei 192 conti ha registrato NAV negativo o chiusura al margine. La massima discrepanza tra ricostruzione dei conti e registri originali è 2,70 × 10⁻⁹ USD. Il massimo residuo della scomposizione differenziale è 2,42 × 10⁻⁹ USD.

## Come riprodurre il controllo

I due archivi JSON compressi conservano i dati non arrotondati. *conti.json.gz* segue l’ordine alias → scenario → anno oppure *total*. Include cassa, saldo, inventario, esposizioni, spread e altri costi, TWR e drawdown di strategia e riferimenti PAC. Ogni riga di *contributi-annuali.json.gz* identifica candidato, riferimento e scenario. Il campo *periods* contiene il dettaglio annuale delle componenti USD. Gli addebiti dei sei casi GOLD sono simulati. Questa attribuzione utilizza soltanto i relativi registri. [Conti](conti.json.gz) · [Contributi annuali e globali](contributi-annuali.json.gz) · [Job, release, hash di sorgente, esiti e registri](manifest.json)

Sul Debian con lo storico H1 congelato e l’archivio GOLD, dalla radice del progetto si usano questi comandi. Il primo verifica le impronte degli input e rigenera i risultati in una cartella separata. Il secondo verifica casi sintetici di inversione, finanziamento, arrotondamento senza fill e attraversamento del confine annuale.

~~~bash
OPENBLAS_NUM_THREADS=1 /usr/bin/python3 -m lean.gold.short_contribution --output /tmp/gold-short-verifica
/usr/bin/python3 -m unittest tests.test_gold_short_contribution -v
~~~

[Implementazione](../../../lean/gold/short_contribution.py) · [Test sintetici](../../../tests/test_gold_short_contribution.py)
