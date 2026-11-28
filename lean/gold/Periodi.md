# Date utilizzate dalla ricerca GOLD

Registro del 28 novembre 2026. Le date civili indicate sono incluse, in UTC. Il calendario del broker per il finanziamento usa invece l’ora di New York.

| Dal | Al | Uso e stato |
|---|---|---|
| 1 gennaio 2004 | 31 dicembre 2008 | Finestra di calendario già pubblicata su Dukascopy nello studio XAU precedente. La porzione 2003 è servita anche alla preparazione e al confronto dei feed. Questi dati esulano dal benchmark GOLD corrente. |
| 1 gennaio 2005 | 13 novembre 2026 | Intervallo totale già confrontato nella precedente ricerca sul PAC, con sottoperiodi 01/01/2005–31/12/2010, 01/01/2011–31/12/2016, 01/01/2017–31/12/2021 e 01/01/2022–13/11/2026. I nomi assegnati allora alle finestre non ne ripristinano l’indipendenza. |
| 15 marzo 2009, 22:00 | 31 maggio 2009 | Inizio del feed H1 HistData, esaminato per qualità prima dell’avvio dei conti. |
| 1 giugno 2009 | 20 maggio 2010 | Warm-up comune. Le regole sviluppano lo storico iniziale e i conti attendono il primo giorno previsto dal protocollo. |
| 21 maggio 2010 | 31 dicembre 2016 | Sviluppo del conto continuo. Il 2010 è parziale, il primo anno intero valutato è il 2011. La selezione delle nuove ipotesi conosce i risultati di questo tratto. |
| 1 gennaio 2017 | 31 dicembre 2025 | Selezione storica ripetuta. Il bootstrap cumulativo usa questa finestra. I modelli che si ricalibrano impiegano solo le osservazioni maturate prima del rispettivo ordine. Cambiare parametri o famiglia dopo avere letto un risultato rende la finestra osservata dal ricercatore. |
| 1 gennaio 2026 | 13 novembre 2026, 22:00 | Tratto finale parziale mostrato nei saldi complessivi e già osservato. Ultima fine di barra verificata nel congelamento attuale. |
| 14 novembre 2026 | 31 dicembre 2026 | Fuori dallo snapshot. Nessuna prenotazione di questi giorni come test indipendente. Il progetto aveva anche osservato informazioni di mercato recenti in altri lavori; la disponibilità futura di ulteriori quotazioni, da sola, non crea un periodo cieco. |
| Nessuna finestra storica assegnata | — | Nessuna candidata congelata e nessuna verifica finale indipendente aperta. |
| 1 gennaio 2027 | 31 dicembre 2027 | Prima finestra **potenzialmente** utilizzabile per una prova prospettica annuale se una singola candidata, il feed, i costi e la procedura vengono congelati prima del 1 gennaio 2027 e i segnali vengono registrati prima del movimento. In mancanza del congelamento si passa al primo anno civile intero successivo. |

Il criterio economico copre tutti gli anni civili 2011–2025 sullo stesso conto. I due controlli nativi LEAN hanno osservato anche il 2022–2023. Restano archiviati il registro originale, le sue 107 configurazioni, i tentativi aggiunti e le prove pregresse su altre griglie. Configurazioni con curve comparabili entrano nello stesso bootstrap simultaneo per il periodo 2017–2025. Per il precedente confronto su 35 configurazioni senza curve omogenee si conserva il conteggio separato e il limite statistico.

[Periodi del precedente confronto PAC](../../tradingview/studio_pac.py) · [Ricerca oro su Dukascopy](../../tradingview/StudioOro.md) · [Protocollo e soglia di rischio](protocollo.json) · [Calcolo del bootstrap cumulativo](inference.py)

## Ciclo Astra del 28 novembre 2026

Le perturbazioni e i controlli G099–G110 riutilizzano le stesse 15 annualità 2011–2025 e il 2026 parziale già osservato. Le cinque tranche A–H e le due ripetizioni della famiglia G105 fanno parte del registro degli esperimenti. I controlli appaiati, le repliche M15 sullo stesso feed e i ritardi sondano la robustezza. La scelta del genitore delle conferme G107–G110 usa risultati storici già disponibili e ha quindi carattere esplorativo. La correzione cumulativa riguarda le curve confrontabili della campagna. Nessuna finestra è stata riservata retroattivamente. Le campagne parziali sul funding BVI e Giappone documentano convenzioni e periodi separati.

I due lotti G111–G114 e le prove di allocazione G115–G118 usano le stesse sedute già osservate. Il test temporale sui prefissi verifica che un ordine si possa calcolare con informazioni già disponibili. La valutazione di questi lotti resta esplorativa.

G119–G122 ripetono gli otto genitori del lotto 17 con ritardo di una o due ore. I 16 controlli condividono genitori, feed e periodo, e misurano soltanto la sensibilità al momento dell’esecuzione.

G123–G130 utilizzano il medesimo storico osservato per valutare quattro regole e il contributo delle posizioni corte. Le medesime annualità contribuiscono alla selezione delle famiglie e ai confronti esplorativi.

## Revisione GOLD-331 e GOLD-347

I 32 job 23–26 e i 16 job 27–28 usano sul conto continuo il periodo storico già esaminato. Le coppie con lato short, il controllo sempre long di G114, le dimensioni di lotto e le sensibilità ai tassi e ai blocchi statistici sono confronti retrospettivi. Il replay Exness su gennaio 2023–dicembre 2024 utilizza prezzi provenienti da un altro fornitore e un periodo già osservato. Nessuna finestra futura è assegnata a una candidata.
