# Prosecuzione GOLD · lotti 23–26

La base al momento del disegno comprende 299 configurazioni. Otto prevedono posizioni ribassiste. I lotti 23–24 confrontano il medesimo segnale nei due casi long/flat e long/short. Ogni lotto contiene due configurazioni per ciascuna delle quattro famiglie.

| Famiglia | Meccanismo | Variabile osservata prima della decisione |
|---|---|---|
| G123 | Rientro parziale dopo uno shock | Escursione rispetto ai rendimenti precedenti e recupero osservato |
| G124 | Direzione intraday | Asimmetria delle semivarianze delle ore 08–14 UTC |
| G125 | Stagionalità condizionata | Mediane per giorno della settimana e segno della vigilia, con embargo |
| G126 | Rischio di coda | Asimmetria delle code dei residui di un AR(1) stimato sui dati precedenti |

I successivi 16 controlli G127–G130 misurano due limiti prefissati all’esposizione short (25% e 50%) sugli otto genitori long/short. L’ammontare degli apporti è assente dalla generazione dei segnali. Entrambi i conti seguono la contabilità, i prezzi e i sei scenari GOLD. Il preparatore registra e rilascia i lotti successivi quando la scorta è sotto 16 e il lotto propedeutico ha una revisione archiviata. Il file di piano contiene le 32 definizioni, il confronto dei calendari con lo storico disponibile e gli hash del codice. La data del piano precede il primo backtest dei nuovi lotti.

[Specifiche e verifiche su due prefissi](piano.json) · [Implementazione](../../lean/gold/wave_next_research.py) · [Test](../../tests/test_gold_wave_next_research.py) · [Base di 299 configurazioni](../GOLD-01-CONTROLLI-21-22/tabella-esiti.md)
