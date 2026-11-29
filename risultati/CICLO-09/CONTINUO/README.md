# Replica successiva di PULL60 sul medesimo book

Il criterio di scelta della data è stato fissato prima di acquisire gli archivi. L’ultimo giorno della seconda finestra C08 era il 21 febbraio 2026. Da quello successivo abbiamo analizzato due blocchi consecutivi di 21 giorni. Ogni capitale riparte da zero esposizione e dal proprio saldo iniziale in ciascun blocco. Fra le 12 combinazioni dei tre capitali, due periodi e due costi, **zero chiudono sopra la liquidità**. [Preregistrazione](protocollo.json) · [Saldi, passivi e curve](conti.json.gz)

| Periodo | Capitale USD | Saldo base | Saldo stress | Passivo base | P&L su cicli chiusi base | Cicli base / stress |
|---|---:|---:|---:|---:|---:|---:|
| 22 feb–14 mar | 100 | 77,16 | 78,58 | 105,60 | −22,80 | 64 / 65 |
| 22 feb–14 mar | 1.000 | 832,97 | 900,19 | 1.056,24 | −165,78 | 64 / 65 |
| 22 feb–14 mar | 10.000 | 9.693,24 | 9.815,59 | 10.560,18 | −275,08 | 64 / 65 |
| 15 mar–4 apr | 100 | 83,45 | 83,30 | 97,89 | −15,97 | 71 / 69 |
| 15 mar–4 apr | 1.000 | 846,95 | 946,05 | 978,85 | −147,81 | 71 / 69 |
| 15 mar–4 apr | 10.000 | 9.697,85 | 9.852,89 | 9.800,12 | −256,67 | 71 / 69 |

Sono state mantenute le regole originarie su spot ETH/USDT Bybit Globale, inclusi quantità, vincoli sui primi livelli, cambio Kraken USDT/USD, riserva di conversione, ritardi di 1/3 secondi e patrimonio al netto dei costi stimati di chiusura. Dal solo prezzo medio del periodo sarebbe impossibile riprodurre questo risultato. Sotto stress alcuni portafogli perdono meno perché il vincolo sulla quantità impedisce di prendere la stessa esposizione. L’accessibilità per un cliente italiano è trattata separatamente nel filone Kraken spot USD. I due blocchi erano storici al congelamento.

I 44 archivi pubblici, inclusi preriscaldamento e confini, contengono **23.794.571** messaggi L2. Tutti i minuti delle finestre sono coperti. I 24 portafogli includono i passivi. Un controllo indipendente ricalcola le 2.188 esecuzioni e i saldi terminali, con scarto massimo zero al confronto; quantità, prezzi e orari sono stati verificati anche su 24 quotazioni lette da zero negli archivi ai confini. Il programma contabile indipendente del filone PULL60 confronta anche i singoli ordini e i NAV giornalieri delle 12 strategie con il primo motore. [Ricevuta, impronte](ricevuta.json) · [Archivi pubblici identificati](archivi.json) · [Registro giornaliero e ponti contabili](giorni.json.gz) · [P&L realizzati e capitale impegnato](utili-chiusi.json.gz)

Per riprodurre le finestre con le cache del ciclo 08 e le fonti pubbliche eseguire `OPENBLAS_NUM_THREADS=1 python3 -m lean.ciclo09.holdout`. La prima esecuzione ha incontrato un errore nella serializzazione JSON dei contatori NumPy. Il ricalcolo completo ha salvato i contatori interi nativi, verificato i risultati e prodotto la ricevuta collegata sopra.
