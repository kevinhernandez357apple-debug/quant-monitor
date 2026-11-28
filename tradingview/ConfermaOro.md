# Impulse Marker e The Oracle su XAU/USD a 15 minuti

La regola selezionata perde in tutti gli 11 anni completi delle due verifiche. Il 2026 parziale chiude in positivo nel modello base. Ogni verifica parte da 10.000 USD, con reinvestimento e continuità tra gli anni interni alla finestra.

## Regola

Quando Impulse indica rialzo e il momentum di Oracle è positivo si valuta un acquisto. Per la vendita entrambi devono essere ribassisti. La durata di conferma scelta è una chiusura consecutiva. Si può entrare una volta sola per ciascuna fase di Impulse. Si esce al primo cambio di direzione di Impulse o se viene toccato lo stop a 2,5 ATR a 70 barre. L'ordine di mercato entra all'apertura seguente. I valori dei due indicatori sono ricostruiti dalle formule pubbliche di riferimento. Non è disponibile una serie originale completa per verificarne la corrispondenza sul feed OANDA.

## Selezione e verifica

Tre durate di conferma sono state fissate prima del test. La selezione nel 2014–2017, dopo il riscaldamento nel 2013, considera il numero di anni con almeno +15%, poi il peggior rendimento annuo, poi il saldo finale. Per ciascuna variante sono richieste 20 operazioni. Il prospetto mostra i rendimenti annuali con i costi base.

| Conferme M15 | 2014 | 2015 | 2016 | 2017 |
|---|---:|---:|---:|---:|
| 1 | 2,50% | -16,28% | -7,14% | 5,35% |
| 4 | -3,88% | -21,86% | -7,53% | -1,63% |
| 16 | -9,99% | -16,87% | -6,85% | -0,35% |

Il campione del 2010–2012 era rimasto estraneo allo sviluppo. È una verifica retrospettiva su anni precedenti. Novembre e dicembre 2009 inizializzano gli indicatori. Il periodo 2018–2026 era già stato studiato nel progetto. Il 2013 inizializza anche il calcolo dei segnali di questa seconda verifica, il cui conto parte a gennaio 2018. Il 2026 termina il 13 novembre alle 21:45 UTC.

| Periodo | Scenario | Operazioni | Saldo USD | Crescita annua composta | Calo massimo dal picco |
|---|---|---:|---:|---:|---:|
| 2010–2012 | Base | 1474 | 5.544,88 | -17,84% | 47,37% |
| 2010–2012 | Costi elevati | 1474 | 4.494,44 | -23,40% | 56,82% |
| 2018–13 nov 2026 | Base | 3960 | 5.449,57 | -6,62% | 53,91% |
| 2018–13 nov 2026 | Costi elevati | 3416 | 3.424,93 | -11,38% | 66,59% |

| Anno | Base | Costi elevati |
|---|---:|---:|
| 2010 | -28,42% | -34,39% |
| 2011 | -11,02% | -17,83% |
| 2012 | -12,94% | -16,64% |
| 2018 | -3,09% | -9,99% |
| 2019 | -5,85% | -10,86% |
| 2020 | -23,18% | -26,17% |
| 2021 | -15,32% | -18,16% |
| 2022 | -5,08% | -13,80% |
| 2023 | -3,62% | -5,68% |
| 2024 | -7,37% | -10,30% |
| 2025 | -2,21% | -3,13% |
| 2026 parziale | 10,76% | 0,00% |

## Costi, provenienza e limiti

La quantità è il minore fra il limite di controvalore dell’85% del patrimonio e la quantità che rischia lo 0,75% allo stop, arrotondata per difetto a once intere. I segnali si calcolano dalla chiusura bid. Si acquista su ask e si vende su bid. Al prezzo si aggiungono 0,05 USD per oncia per lato nel caso base. Lo stress applica 0,15 USD e addebita il 4% annualizzato sul controvalore detenuto oltre mezzanotte UTC. Con un patrimonio ridotto la quantità arrotondata può arrivare a zero. Lo stress recente non esegue operazioni nel 2026. Il drawdown misura le chiusure M15 e le uscite. Il Pine usa un costo fisso sostitutivo e le quotazioni del grafico OANDA. Il suo sorgente ha ricevuto una revisione statica. Il backtest documentato è stato eseguito in Python.

Lo storico usa quotazioni bid/ask HistData e dati Dukascopy distribuiti tramite il mirror Market-Data-Lab. Nel campione più antico alcune barre cadono in festivi o nei primi minuti del sabato UTC. Due operazioni del modello base hanno avuto un estremo il sabato o nelle ricorrenze controllate del 1° gennaio o del 25 dicembre e hanno reso complessivamente +17,40 USD. Il feed storico non misura la liquidità disponibile o lo slittamento effettivo presso il broker. [HistData](https://www.histdata.com/f-a-q/data-files-detailed-specification/) · [Revisione del mirror](https://github.com/kevingtlin/Market-Data-Lab/tree/9d19afba6e1a1c2f9c4fbe85cb2fcf2778584dc7)

Un secondo simulatore ha riprodotto entrata, uscita, quantità, motivo di chiusura, saldo e drawdown in entrambe le finestre a entrambi i livelli di costo, usando gli stessi segnali congelati. Sul periodo recente le 1.189 operazioni vincenti totalizzano 29.948,69 USD e le 2.771 perdenti −34.499,12 USD dopo i costi base. La perdita netta è 4.550,43 USD.

## Riproduzione

Eseguire nella directory estratta dell’archivio. Per una verifica candela per candela con il grafico, servono i valori o i segnali originali esportati su OANDA:XAUUSD a 15 minuti, con data, ora e fuso. TradingView documenta l’esportazione in CSV delle serie disegnate dagli indicatori. [Esportazione del grafico](https://www.tradingview.com/support/solutions/43000537255-how-to-export-chart-data/) · [Dati esportati dagli indicatori](https://www.tradingview.com/pine-script-docs/faq/indicators/#is-it-possible-to-export-indicator-data-to-a-file)

```bash
mkdir -p replica
python3 verifica_conferma.py selezione replica/scelta.json xauusd-2013-2021.json.gz
python3 verifica_conferma.py verifica replica/anteriore.json riscaldamento-2009.json.gz oro-pre2013.json.gz --scelta replica/scelta.json --anni 2010 2013
python3 verifica_conferma.py verifica replica/recente.json xauusd-2013-2021.json.gz aligned-2022-2026.json.gz --scelta replica/scelta.json --anni 2018 2027
```
