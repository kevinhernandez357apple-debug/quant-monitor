# Sensibilità della stima simultanea

Astra Pro, le **331** configurazioni condividono 2.348 chiusure feriali nello scenario base con 500 USD mensili dal 2017 al 2025. Per ciascuna lunghezza abbiamo usato gli stessi dati, lo stesso insieme di configurazioni, 999 repliche e seed 28112026. Gli indici di ciascuna replica sono comuni alle strategie. La statistica controlla il massimo errore centrato delle medie di rendimento log giornaliero relativo al PAC.

| Sedute per blocco | Limiti inferiori simultanei positivi su 331 | Migliore limite inferiore annuo, log ×252 | Configurazione |
|---:|---:|---:|---|
| 10 | 0 | −12,75% | G114-04-LF |
| 20 | 0 | −12,71% | G114-04-LF |
| 60 | 0 | −13,63% | G114-04-LF |

La persistenza del risultato sui tre blocchi riguarda l'incertezza esplorativa della media sullo storico già osservato. Il criterio economico verifica i TWR di ciascun anno 2011–2025 e il drawdown EOD. [Preregistrazione](prereg.json) · [Tutte le chiavi e i tre esiti](confronto.json) · [Riferimento precedente alla modifica](originale-331-blocco20.json)

Le chiavi contengono metodo, lunghezza, numero di repliche, seed, scenario, estremi della finestra e versione di NumPy. Il singolo file di cache dipende anche dagli SHA-256 del ledger e del risultato. La chiave dell'analisi totale combina disegno e impronte ordinate dei 331 job. Il test sintetico scambia due curve mantenendo dimensione del file e mtime e verifica che scatti un nuovo calcolo. Tutte le 331 righe del caso a 20 coincidono col riferimento precedente, così come il gruppo e la frontiera. [Implementazione](../../../lean/gold/inference.py) · [Test](../../../tests/test_gold_331.py)

Per riprodurre i limiti dai ledger pubblici del repository, eseguire dalla radice con Python 3 e NumPy:

```bash
OPENBLAS_NUM_THREADS=1 python3 risultati/GOLD-331/statistica/replica_indipendente.py .
```

Il controllo ricostruisce il rapporto fra le due curve unitarie e pesa i rendimenti per la frequenza di ricampionamento di ciascuna seduta. Per ciascun blocco stampa sessioni, scarti massimi su valore critico, limite inferiore, media e quantili marginali e numero di limiti positivi. [Esito della replica](riscontro-indipendente.txt) · [10 sedute](blocco-10.json) · [20 sedute](blocco-20.json) · [60 sedute](blocco-60.json)
