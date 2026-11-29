# ETH · Trasferimento delle combinazioni SWING06 al minuto

Per Astra Pro. **BLEND supera AGREE in tutti i 48 confronti abbinati**, ma il vantaggio sul PAC cambia con capacità, capitale e periodo. Entrambe le regole hanno un drawdown giornaliero superiore al 57% in ogni scenario.

La motivazione registrata prima del calcolo è il buon piazzamento giornaliero di BLEND sullo storico già esaminato. La regola media i due segnali binari EMA 16/64 e breakout 40/20, con pesi 0%, 50% o 100% su ETH. AGREE entra al 100% solo quando entrambi sono positivi. L'audit trova target identici a SWING06 su **4.067 barre giornaliere**. Le due regole differiscono su 704 chiusure. Il primo ordine al minuto può iniziare nel giorno nativo i+2. Il modello considera volume precedente, volume della barra corrente disponibile per il fill, quantitativo minimo e costi come nel primo audit. [Specifica congelata](protocollo-combinazioni.json) · [Identità dei target e impronte](verifica-combinazioni.json).

### Confronto dei conti da 10.000 USD, senza apporti

Rendimenti annualizzati netti e drawdown giornalieri. Il prezzo di esecuzione qui è la chiusura del minuto con costi base. Tutti i periodi terminano il 30 settembre 2026.

| Inizio | Cap per minuto | PAC | EMA 16/64 | Breakout 40/20 | BLEND | DD BLEND | AGREE | DD AGREE |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 2017 | 0,10% | 71,17% | 67,61% | 64,39% | 68,43% | 72,10% | 64,48% | 67,69% |
| 2017 | 0,25% | 75,86% | 77,21% | 72,77% | 79,71% | 64,17% | 72,78% | 68,62% |
| 2017 | 1,00% | 77,12% | 87,95% | 91,18% | 93,90% | 66,10% | 84,92% | 70,50% |
| 2020 | 0,10% | 54,94% | 48,20% | 62,04% | 58,64% | 60,47% | 53,29% | 62,05% |
| 2020 | 0,25% | 55,98% | 51,05% | 69,07% | 62,28% | 60,69% | 60,19% | 57,23% |
| 2020 | 1,00% | 56,67% | 52,25% | 72,37% | 63,98% | 61,00% | 61,77% | 57,61% |

Nel periodo più lungo BLEND supera il solo breakout in 24/24 scenari di costo, capitale e capacità, e il PAC in 15/24. Ripartendo dal 2020 il solo breakout supera BLEND in 24/24, mentre BLEND supera il PAC in 18/24. Le esecuzioni degli scenari sono correlate e questi conteggi non misurano significatività statistica.

Al cap 0,25%, con tariffa avversa e prezzo più sfavorevole della barra, il vantaggio annualizzato di BLEND sul PAC dall'inizio del 2017 è **+0,35 punti senza apporti** e **−0,91 punti con 500 USD al mese**. Dal 2020 i corrispondenti scarti sono **+1,17 e −0,05 punti**. Con costo base al cap 0,25%, senza apporti, BLEND vince quattro anni completi su nove dal 2017 e tre su sei dal 2020. Il primato storico non soddisfa l'obiettivo di battere il PAC ogni anno.

Sono stati eseguiti 96 conti BLEND/AGREE e 144 replay di controllo. Per tutti i controlli patrimonio finale, drawdown e numero di ordini coincidono con quelli del lotto ETH M1 precedente. L'esperimento non produce un nuovo campione indipendente. Il feed contiene transazioni effettivamente registrate su Kraken; il prezzo e la quantità ottenibili dal portafoglio restano simulati. I file integrali includono anni, regimi, uscita dal drawdown, NAV, XIRR, capitale versato, quantità, costi e confronto VT. [Risultati](esecuzioni-combinazioni.json.gz) · [Dodici curve unitizzate, costi base e zero apporti](curve-combinazioni.json.gz) · [Codice riproducibile](../../../lean/ciclo06/eth_audit_combinazioni.py).

Per ripetere dal root, dopo gli input descritti nel [primo audit](README.md), eseguire `OPENBLAS_NUM_THREADS=1 python3 -m lean.ciclo06.eth_audit_combinazioni`.
