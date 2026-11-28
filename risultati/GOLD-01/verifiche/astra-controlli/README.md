# Equivalenza G088 e deduplicazione G097

Controlli eseguiti sul conto continuo XAU/USD dal 21 maggio 2010 al 13 novembre 2026, anni completi 2011–2025. Due diagnostici, zero nuove ipotesi economiche indipendenti. [Preregistrazione](prereg.json) · [Supplemento e impronte degli archivi](audit-supplemento.json)

| Diagnostico | Riferimento | Esito |
|---|---|---|
| [G088, formula telescopica](G088-CTRL-TELESCOPIC-LF/result.json) | [G088-01-LF](../../strategie/G088-01-LF.md) | Sulle 864 revisioni l’errore massimo fra le due medie log è 2,95 × 10⁻¹⁷. 861 richieste grezze e 847 opportunità nel conto coincidono; entrambi i conti coincidono nei sei scenari fino a ordini, quantità, costi, cassa e NAV giornaliero. |
| [G097 con conferma H1 disattivata](G097-CTRL-NOH1-LF/result.json) | [G009-01-LF](../../strategie/G009-01-LF.md) | Le 128 transizioni coincidono. Dieci opportunità di ribilanciamento appartengono solo a G097 e una solo a G009. Le opportunità differenti non hanno modificato un fill: posizioni, commissioni, finanziamento, versamenti, cassa e NAV coincidono nei sei scenari sul campione. La prova sintetica documenta perché uguali transizioni, da sole, non giustificano deduplicazione su altri dati. |

Il supplemento conserva il digest dell’[audit precedente su 28 configurazioni](../audit-post107.json). Aggiunge i quattro controlli G096-CTRL-FULL, G090-CTRL-NOSPREAD, G094-CTRL-WEEKDAY14, G089-CTRL-FIRST e i due diagnostici nuovi. Controllati 36 confronti e 72 conti su sei scenari, 88.013 fill e 369.576 valorizzazioni giornaliere. Il massimo errore assoluto nella ricostruzione indipendente del NAV giornaliero è inferiore a 0,000001 USD. Il drawdown è calcolato sulle quote giornaliere al netto dell’effetto dei versamenti. Restano aperti il confronto con un secondo feed e la disponibilità di costi effettivi del broker per l’intera storia.

Aprire `controls` nel JSON del diagnostico per esaminare ogni confronto campo per campo. Il campo `equal` confronta integralmente le sequenze ordinate; gli hash permettono di verificare i riferimenti. In `scenarios` sono contenuti i risultati annuali e aggregati. Le due cartelle contengono anche sei registri compressi ciascuna.
