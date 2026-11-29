# SWING-TIER · Ricalcolo con commissioni Kraken per volume

Fra il 1° gennaio 2020 e il 31 dicembre 2025 il momentum a dodici mesi su BTC porta 10.000 USD a **154.833,68 USD**, contro **119.760,03 USD** del PAC BTC. Su ETH il PAC porta lo stesso capitale a **220.627,14 USD**, contro **196.675,96 USD** della media fra EMA e breakout. I conti hanno zero apporti e usano il cap dello 0,25% del volume M1.

| Prodotto e regola | Netto annuo | PAC | DD giornaliero | Commissione effettiva sul negoziato | USD medi al giorno | Peggior giorno USD |
|---|---:|---:|---:|---:|---:|---:|
| ETH D1, combinazione | 64,28% | 67,45% | 65,78% | 32,64 bp | 85,16 | −40.164,56 |
| ETH D1, EMA con volatilità controllata | 28,21% | 67,45% | 29,02% | 45,04 bp | 15,70 | −2.339,71 |
| ETH H4, EMA con volatilità controllata | 20,97% | 67,45% | 30,27% | 35,35 bp | 9,74 | −1.474,24 |
| BTC D1, momentum 12 mesi | 57,86% | 51,24% | 53,23% | 35,85 bp | 66,07 | −15.018,01 |
| BTC D1, EMA con volatilità controllata | 17,87% | 51,24% | 32,71% | 44,13 bp | 7,68 | −1.626,69 |

La soglia di volume è ricalcolata prima di ogni eseguito sui soli ordini dei trenta giorni precedenti dello stesso conto. Il blend ETH a 10.000 USD raggiunge il sesto livello con 241.294 USD di volume mobile massimo. Il momentum BTC raggiunge il sesto con 143.808 USD. I due PAC arrivano al secondo livello. A 1.000 USD i due segnali sostengono in media **57,07** e **63,33 bp**. Il motore modifica anche i volumi, le disponibilità per l'ordine successivo e il costo stimato di liquidazione. I 17 livelli correnti sono applicati per ipotesi agli anni precedenti; il tariffario effettivo storico del singolo conto e gli eventuali sconti per patrimonio restano sconosciuti. [Tariffario ufficiale](https://www.kraken.com/pro/fees)

I 384 conti coprono le cinque strategie selezionate e tre riferimenti passivi su entrambe le finestre. I passivi ETH D1 e H4 danno lo stesso risultato; i loro ID mantengono esplicito il timeframe abbinato. Ogni capitale è ricalcolato a zero e 500 USD mensili con tariffe per volume. Lo scenario base aggiunge dieci punti base per lato e usa il prezzo di chiusura della prima barra M1 eleggibile; lo scenario avverso aggiunge 25 punti base e usa il massimo per acquistare e il minimo per vendere. Queste ipotesi e i limiti di volume non verificano la quantità disponibile nello storico del book.

Le 384 repliche con tariffa costante restituiscono lo stesso saldo dei conti SWING-01. Per le 192 simulazioni D1 già eseguite anche dal motore separato, la differenza massima di patrimonio è inferiore a un miliardesimo di USD. Entrambi condividono segnali, barre e convenzioni. Per ogni tariffa, conto di riferimento a 10.000 USD e prodotto sono disponibili NAV e relativo PAC. La graduatoria di tutte le regole crypto nel caso 10.000 USD/zero apporti aggiunge i risultati del [completamento della matrice](../SWING-TIER-ALL/README.md).

[Scelta delle candidate congelata](prereg.json) · [Conti](accounts.json.gz) · [Curve](curves.json.gz) · [Ricevuta di riconciliazione](ricevuta.json). Per riprodurre i risultati eseguire `python3 -m lean.ciclo07.swing_tier_full` dalla radice del progetto, con gli archivi del [lotto genitore](../SWING-01/README.md).

### Costi per fase

I [registri giornalieri aggregati per regime](costi-regimi.json.gz) coprono ogni curva esportata. Per ogni fase sono riportati eseguiti, controvalore, commissioni, costo di esecuzione simulato o conversione, custodia, scarto firmato rispetto al prezzo di riferimento e variazione della riserva di liquidazione. I primi costi sono addebiti effettivi del modello. Lo scarto di prezzo è già incorporato negli eseguiti e la riserva è una stima per chiudere il conto. I costi di tutte le fasi si riconciliano con quelli dell’intero conto, con scarto inferiore a 0,000001 USD. Riproduzione con `python3 -m lean.ciclo07.swing_regime_costs`.

Sul conto comune da 10.000 USD, il blend ETH addebita 5.958,48 USD nei rialzi, 4.082,58 USD nei ribassi e 2.203,20 USD nel laterale. Le tre somme del momentum BTC sono 855,20 USD, 1.308,23 USD e 144,41 USD.
