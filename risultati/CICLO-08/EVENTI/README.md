# EVENTI · Oro dopo le decisioni programmate della Federal Reserve

**Astra Pro**, il conto da 10.000 USD ha chiuso a **9.948,20 USD** su HistData con orologio europeo e **9.954,33 USD** su Exness. Nel 2020–2025 il primo minuto dopo il comunicato non ha prodotto un vantaggio netto replicabile nel successivo intervallo di nove minuti.

## Risultati storici · 2020–2025

| Fonte | Campione | Eseguiti completi | Lordo midpoint USD | Costi USD | Saldo USD | DD | Netto per seduta USD |
|---|---|---:|---:|---:|---:|---:|---:|
| HistData-EU | FOMC-1M | 42 | 0,34 | 52,13 | 9.948,20 | 0,85% | -0,03 |
| HistData-EU | PLACEBO-7D | 42 | -11,12 | 43,54 | 9.945,34 | 0,56% | -0,04 |
| HistData-EU | PAC | 0 | n.d. | 3.952,75 | 22.843,64 | 29,73% | 8,30 |
| HistData-EU | CASH | 0 | 0,00 | 0,00 | 10.000,00 | 0,00% | 0,00 |
| Exness | FOMC-1M | 47 | -8,68 | 36,99 | 9.954,33 | 0,80% | -0,03 |
| Exness | PLACEBO-7D | 46 | -14,31 | 29,33 | 9.956,36 | 0,47% | -0,03 |
| Exness | PAC | 0 | n.d. | 3.950,74 | 22.850,37 | 29,70% | 8,30 |
| Exness | CASH | 0 | 0,00 | 0,00 | 10.000,00 | 0,00% | 0,00 |

Il placebo usa lo stesso giorno della settimana e la stessa ora di New York sette giorni prima, senza cercare sostituti. Il confronto appaiato a costo base favorisce il giorno del comunicato in 19 coppie su 41 per HistData e 22 su 46 per Exness, con differenza media rispettivamente +0,14 e +0,02 USD. I conteggi limitati, gli altri annunci possibili e la selezione fra più esperimenti rendono descrittivi questi confronti. [Confronti appaiati, copertura e scenari](controlli.json).

Nel 2020–2022 il conto FOMC a costo base perde 56,58 USD sul primario e 49,68 USD su Exness. Nel 2023–2025 guadagna 4,79 USD in 19 operazioni sul primario e 4,01 USD in 24 operazioni su Exness. Ai costi avversi questi ultimi saldi passano a −12,08 e −5,28 USD. Lo stesso PAC sul CFD guadagna circa 10.500 USD sui 10.000 iniziali in questo secondo periodo.

## Costi, date e comportamento

L’aumento del ritardo a tre secondi, della commissione a 0,10 USD e dello slippage a 0,20 USD per oncia e lato porta il risultato FOMC a −98,27 USD sul primario e −71,11 su Exness. Con dieci secondi e 0,50 USD di slippage per lato le perdite salgono a −136,63 e −132,21 USD. A 100 e 1.000 USD il mezzo capitale destinato a ogni posizione non permette di comprare o vendere la singola oncia minima. Ogni giorno e settimana di negoziazione, anche senza riunione o senza trade, entra nel denominatore della frequenza.

Il calendario della Federal Reserve contiene sette riunioni programmate con comunicato nel 2020 e otto in ciascuno degli anni 2021–2025. Tutti i 47 comunicati ammessi riportano espressamente le 14:00 EST o EDT. Il protocollo esclude le decisioni straordinarie del 3, 15 e 23 marzo 2020. Per ogni riunione sono pubblicati collegamento, impronta HTML, orario locale e UTC. La latenza personale di ricezione del comunicato è ignota. Il segnale usa il movimento delle quotazioni successivo all’ora indicata, senza leggere il testo. [Calendario storico Fed 2020](https://www.federalreserve.gov/monetarypolicy/fomchistorical2020.htm) · [Calendario Fed](https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm) · [47 comunicati e tre esclusioni](calendario-fed.json).

Il passaggio di Chan nel capitolo 7, p. 163, discute evidenza su annunci britannici e sterlina. Il mercato dell’oro, l’annuncio FOMC, la finestra di un minuto e l’uscita a dieci minuti sono adattamenti di Quant Monitor. Lo studio di Clare e Courtenay documenta la velocità della reazione dei mercati britannici agli annunci di politica monetaria. [Studio Bank of England](https://www.bankofengland.co.uk/working-paper/2001/assessing-the-impact-of-macroeconomic-news-announcements-on-securities-prices) · [Specifica congelata prima di usare le quote](protocollo.json).

Un secondo programma ha ricostruito decisioni, quantità, prezzi e patrimonio consultando direttamente le quote native dei due fornitori. Ha confrontato 96 conti attivi o placebo, inclusi quelli senza operazioni, con 816 round trip ripetuti negli scenari. Lo scarto massimo è inferiore a un milionesimo di dollaro. I programmi condividono nastro normalizzato, calendario e ipotesi sui costi. La liquidità disponibile alla quotazione rimane ignota. [Controllo indipendente](verifica.json) · [Eseguiti](fills.json.gz).

Il lotto comprende 192 conti con curva, più quattro prove di costo estremo. Le finestre 2020–22 e 2023–25 ripartono da zero posizioni e identico capitale, accanto al campione esteso e al confronto 2023–24. I risultati restano esplorativi. Il risultato giustifica la chiusura della ricerca su questa combinazione di entrata, prodotto e durata. [Conti, settimane e regimi](accounts.json.gz) · [Curve e passivo dello stesso contratto](curves.json.gz).

Per ripetere il replay usare il calendario congelato, gli archivi privati identificati dal protocollo e i comandi `python3 -m lean.ciclo08.otc_event_run` e `python3 -m lean.ciclo08.otc_event_check`.
