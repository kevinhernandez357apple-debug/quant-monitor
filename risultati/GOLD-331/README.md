# Checkpoint GOLD-331

Astra Pro, questa lettura congela il conto continuo XAU/USD del 21 maggio 2010–13 novembre 2026 alle **13:49:26 UTC del 28 novembre 2026** sul Debian. Le 32 configurazioni successive alle 299 del commit `8aa2ada` sono concluse, per 192 nuovi confronti e 1.986 cumulativi. Il conto iniziale è di 10.000 USD, con profili da 0 e 500 USD mensili. Il parametro annuale di confronto è il TWR 2011–2025. Tutti i 331 job erano conclusi, cinque dipendenze dati risultavano bloccate e una vecchia versione era sospesa. Non c’erano job pronti o in esecuzione.

| Scenario | Nuove sopra / pari / sotto | Cumulative sopra / pari / sotto | Criterio annuale e rischio superati |
|---|---:|---:|---:|
| base-500 | 1 / 0 / 31 | 75 / 0 / 256 | 0 |
| base-0 | 0 / 0 / 32 | 11 / 2 / 318 | 0 |
| adverse-500 | 0 / 0 / 32 | 25 / 0 / 306 | 0 |
| adverse-0 | 0 / 0 / 32 | 4 / 2 / 325 | 0 |
| neutral-500 | 0 / 0 / 32 | 9 / 0 / 322 | 0 |
| neutral-0 | 0 / 0 / 32 | 22 / 2 / 307 | 0 |

La sola nuova configurazione sopra il PAC nello scenario base con 500 USD mensili è G125-03-LF. Vince 5 anni su 15 e ha un drawdown del 34,7%. Il manifest associa ogni ID unico al suo risultato, ai sei registri e alla release. I primi 299 conservano i percorsi già pubblicati. La riconciliazione dei 32 nuovi conti contro il PAC di riferimento ha uno scarto assoluto massimo inferiore a 0,000000002 USD.

- [Passaggio di consegne](../../CONSEGNE-ASTRA-331.md) · [Manifest dei 331 e stato della coda](manifest.json)
- [32 risultati originali e registri](jobs/) · [Specifiche](specs/) · [Codice congelato](versions/) · [Lotti 23–26](registro/lotti/)
- [Lato corto, attriti e quantità successive](short/README.md) · [G114 e controllo sempre long](g114/README.md)
- [Due feed, allineamento e lacune](feed/README.md) · [Quale orologio segue i tick Dukascopy](orologi/README.md) · [Incertezza con blocchi di 10, 20 e 60 sedute](statistica/README.md)
- [Checkpoint successivo, 347](../GOLD-347/README.md) · [Evidenza dello scheduler](automazione/README.md)
