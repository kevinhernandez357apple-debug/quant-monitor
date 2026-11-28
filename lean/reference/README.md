# Tasso USD per le statistiche di LEAN

`interest-rate.csv` riporta il tasso primario di sconto della Federal Reserve per il distretto di St. Louis, espresso in percentuale annua, nella convenzione del provider di LEAN. La serie storica contiene solo i cambi di tasso. Le righe fino al 27 luglio 2023 provengono dalla revisione del motore impiegata nel progetto. Le successive sette date e i valori sono stati confrontati con la serie PCREDIT8 il 27 novembre 2026. La fonte pubblica i valori effettivi e la piattaforma li mantiene fino alla modifica seguente. Per test successivi alla data di verifica occorre aggiornare la serie o dichiarare quale tasso si assume. [Fonte Board of Governors tramite FRED](https://fred.stlouisfed.org/data/PCREDIT8) · [Serie fornita da LEAN](https://github.com/QuantConnect/Lean/blob/c1c7ef32ed2cbcf65c7b81ad73d7f70bce97a3fb/Data/alternative/interest-rate/usa/interest-rate.csv)

I comunicati della Federal Reserve hanno annunciato ciascuna delle sette variazioni il giorno precedente alla decorrenza. Il file applica il tasso dalla decorrenza. Le note in tabella documentano l’informazione disponibile in quelle date.

| Annuncio | Decorrenza | Tasso | Fonte |
|---|---|---:|---|
| 18 settembre 2024 | 19 settembre 2024 | 5,00% | [Federal Reserve](https://www.federalreserve.gov/newsevents/pressreleases/monetary20240918a1.htm) |
| 7 novembre 2024 | 8 novembre 2024 | 4,75% | [Federal Reserve](https://www.federalreserve.gov/newsevents/pressreleases/monetary20241107a1.htm) |
| 18 dicembre 2024 | 19 dicembre 2024 | 4,50% | [Federal Reserve](https://www.federalreserve.gov/newsevents/pressreleases/monetary20241218a1.htm) |
| 17 settembre 2025 | 18 settembre 2025 | 4,25% | [Federal Reserve](https://www.federalreserve.gov/newsevents/pressreleases/monetary20250917a1.htm) |
| 29 ottobre 2025 | 30 ottobre 2025 | 4,00% | [Federal Reserve](https://www.federalreserve.gov/newsevents/pressreleases/monetary20251029a1.htm) |
| 10 dicembre 2025 | 11 dicembre 2025 | 3,75% | [Federal Reserve](https://www.federalreserve.gov/newsevents/pressreleases/monetary20251210a1.htm) |
| 16 settembre 2026 | 17 settembre 2026 | 4,00% | [Federal Reserve](https://www.federalreserve.gov/newsevents/pressreleases/monetary20260916a1.htm) |

Il motore usa il tasso per le statistiche che lo richiedono. I segnali di Quant Monitor usano le quotazioni. Per i dati di questa tabella la fonte istituzionale è il Board of Governors della Federal Reserve. [Policy sui contenuti della Federal Reserve](https://www.federalreserve.gov/disclaimer.htm)
