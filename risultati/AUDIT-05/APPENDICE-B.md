# Appendice · Scalping B e liquidazioni perpetual

## Seconda replica scalping

Dal 1° gennaio 2023 al 31 dicembre 2024, con 10.000 USD iniziali e costi base. Il gate di BO5T ha un riscaldamento indipendente sui due mesi precedenti. Entrambe le regole si basano su quotazioni bid e ask consolidate per millisecondo. I rendimenti sono annualizzati.

| Mercato | Regola | HistData | Operazioni complete | Exness | Operazioni complete |
|---|---|---:|---:|---:|---:|
| EUR/USD | Breakout a 5 minuti con filtro di trend | −0,476% | 223 | −0,900% | 269 |
| EUR/USD | Pressione delle revisioni del prezzo | +0,001% | 1 | +0,015% | 5 |
| XAU/USD | Breakout a 5 minuti con filtro di trend | −1,248% | 209 | −0,606% | 241 |
| XAU/USD | Pressione delle revisioni del prezzo | 0,000% | 0 | −0,015% | 1 |

La replica ricostruisce il trend dai 20 valori finali effettivamente disponibili nelle sessioni precedenti. QI5 conta solo le variazioni non nulle nell'ultimo minuto del range, prima delle 14:05 UTC. Il prezzo di ingresso è la prima quotazione a cui il modello poteva eseguire dopo il ritardo previsto. Il volume della coda e la quantità disponibile al prezzo restano ignoti.

I 16 conti HistData confrontabili hanno **3.464 esecuzioni** complessive sui quattro asset/regola, due tariffe e due livelli di versamenti. Cassa, saldo finale, tempi, direzione, prezzi e quantità coincidono. Lo scarto massimo delle commissioni cumulate è inferiore a 3 × 10⁻¹⁴ USD. Il feed Exness aggiunge altri 16 conti. La frequenza di QI5 è troppo bassa per inferire un risultato ripetibile. [Protocollo della replica](protocollo-scalp-b.json) · [Conti e impronte del riscaldamento](scalp-b.json.gz) · [Motore](../../lean/audit05/scalp_b.py).

## Liquidazione del PAC perpetual BTC ed ETH

Nei registri del ciclo compaiono quattro liquidazioni distinte, tutte nei passivi senza apporti. Le due finestre lunghe si sovrappongono e contengono gli stessi eventi. Le traiettorie dei breakout long/liquidità e long/short del ciclo restano prive di liquidazioni simulate. Il caso limite ETH base del motore storico ripiega sul secondo calcolo dal giorno della liquidazione, dopo una riconciliazione fra i due motori fino al giorno precedente.

Quattro archivi giornalieri Binance di *mark price* a un minuto, con checksum verificato, permettono di localizzare l'attraversamento dentro l'ora. La tabella conserva la liquidazione completa e l'aliquota di clearance dell'1,25% del protocollo. I valori sono residui ipotetici in USDT nell’istante di liquidazione. L'intervallo applica la commissione al minimo del primo minuto e alla soglia teorica o all'apertura del minuto quando già inferiore. Lo scenario stress mantiene il pavimento del 10% per la manutenzione. Entrambi i calcoli assumono la tabella di margine congelata nel progetto.

| PAC | Data UTC | Trigger con riserva, minuto UTC | Residuo con riserva, USDT | Trigger su sola manutenzione, minuto UTC | Residuo con sola manutenzione, USDT |
|---|---|---|---:|---|---:|
| BTC base | 18 giugno 2022 | 08:19 | 92,29–104,94 | 18:02 | 0 |
| BTC stress | 15 giugno 2022 | 05:31 | 2.856,36–2.901,30 | 08:03 | 2.394,11–2.503,17 |
| ETH base | 18 giugno 2022 | 07:17 | 0–312,40 | 07:22 | 0 |
| ETH stress | 14 giugno 2022 | 01:52 | 8.603,64–8.644,43 | 02:26 | 7.058,69–7.458,82 |

Binance descrive l’innesco alla soglia di manutenzione e la detrazione della commissione di liquidazione. Nei due motori storici, sommare alla manutenzione anche la riserva per questa commissione anticipa il trigger. Liquidare al mark più avverso dell'intera ora è un'ulteriore assunzione. Un mark a un minuto permette di circoscrivere il primo attraversamento. Il prezzo di clearance effettivo richiederebbe un eseguito, e le condizioni precise del 2022 dipendono anche dalle fasce allora in vigore. [Protocollo Binance](https://www.binance.com/en/support/faq/detail/360033525271) · [Prezzo di liquidazione USDⓈ-M](https://www.binance.com/en/support/faq/detail/b3c689c1f50a44cabb3a84e663b81d93) · [Esiti, scenari e archivi ufficiali](liquidazioni-perpetual.json) · [Codice](../../lean/audit05/perpetual_check.py).

Per riprodurre entrambi i controlli dalla radice del repository, con gli input del [primo ciclo](README.md):

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python3 -m lean.audit05.scalp_b
python3 -m lean.audit05.perpetual_check
python3 -m unittest discover -s tests -p 'test_audit05*.py'
```
