# Tranche 17–20 al 2026-11-28T13:16:39+00:00

16 proposte preregistrate. 3 job hanno prodotto i sei confronti, 1 erano in esecuzione e 12 erano pronti al timestamp registrato. Il conteggio cumulativo osservato era 254, comprese le 251 configurazioni precedenti.

Questi backtest usano lo storico già esaminato, dal 21 maggio 2010 al 13 novembre 2026. Il caso base aggiunge 500 USD mensili a due conti iniziali da 10.000 USD. Gli anni interi sono 2011–2025.

| Tranche | Configurazione | Stato | Differenza base sul PAC USD | Anni vinti |
|---:|---|---|---:|---:|
| 17 | [G111-01-LF](specs/cc0e5f3ffec7bc72d8474717.json) | [rejected](jobs/cc0e5f3ffec7bc72d8474717/result.json) | -38840.37 | 5/15 |
| 17 | [G111-02-LF](specs/b81a658e4068a6bd6dacb8bf.json) | pending | — | — |
| 17 | [G112-01-LF](specs/449c160f144ba49ef33102b2.json) | [rejected](jobs/449c160f144ba49ef33102b2/result.json) | -42756.33 | 5/15 |
| 17 | [G112-02-LF](specs/646047a2ce7b784de5266c99.json) | pending | — | — |
| 17 | [G113-01-LF](specs/bb5e4726263218db8f1d3fb5.json) | [rejected](jobs/bb5e4726263218db8f1d3fb5/result.json) | +19330.98 | 7/15 |
| 17 | [G113-02-LF](specs/377718044cd978f67c7de800.json) | pending | — | — |
| 17 | [G114-01-LF](specs/5d2c3bfa1b712f00b666d320.json) | running | — | — |
| 17 | [G114-02-LF](specs/b9a6bf1580a4d0de5409430c.json) | pending | — | — |
| 18 | [G111-03-LF](specs/6184ee1db76a70a057f4714c.json) | pending | — | — |
| 18 | [G111-04-LF](specs/529843390ef7deedaec2b12e.json) | pending | — | — |
| 18 | [G112-03-LF](specs/4a8fc32272d85a9e3cf9720c.json) | pending | — | — |
| 18 | [G112-04-LF](specs/6bc4f797806febcf871f6147.json) | pending | — | — |
| 18 | [G113-03-LF](specs/1167ba7934d25b43683516ec.json) | pending | — | — |
| 18 | [G113-04-LF](specs/59ad238191c287cf4f2bdec0.json) | pending | — | — |
| 18 | [G114-03-LF](specs/730a6ba05c48bde10223a847.json) | pending | — | — |
| 18 | [G114-04-LF](specs/3ec022b0e5b6cef0657dbd93.json) | pending | — | — |

Tranche assenti dal registro all’istante osservato: [19, 20].

[Registro e riconciliazioni](stato.json) · [Preregistrazioni](prereg/) · [Versioni congelate](versions/) · [Impronte dei file](manifest.json).

Per ogni esito sono verificati i sei registri, la corrispondenza dei versamenti e delle date dei due conti, il numero degli eseguiti, il saldo finale, lo scarto di attribuzione e la riconciliazione interna del NAV entro 0,00001 USD. Il PAC di ogni scenario è uguale al conto di riferimento G088 della base, inclusi riepilogo e annualità. Le verifiche accertano coerenza contabile interna. I dati di mercato e l’effettiva eseguibilità dei prezzi richiedono il feed originale.
