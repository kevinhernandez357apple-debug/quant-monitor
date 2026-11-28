# Replica indipendente sul primo lotto

Il calendario aggiornato per l’ETC mantiene integre le date e le regole di entrambi i casi di replica. La preregistrazione fissa un ETF azionario (S&P 500) e una crypto (BTC), entrambi con media semplice a 200 osservazioni. Per il costo delle quote eseguite si usano USD e posizioni frazionarie. La replica ricostruisce dalla storia giornaliera iniziale tutti i segnali e, con contabilità interamente separata, le unità e la liquidità dei tre conti. La decisione prende l’ultima chiusura nota e la sua media calcolata con somma compensata. Il contratto di acquisto dell’intera disponibilità è risolto direttamente, senza importare il simulatore della campagna. I ricavi netti di vendita confluiscono in liquidità. Il valore terminale include il costo di chiudere una posizione ancora aperta. La replica calcola NAV, costi pagati, numero di ordini, rendimento ponderato per il tempo, massimo drawdown giornaliero e differenza di saldo rispetto a entrambi i PAC. Esegue il controllo nei due scenari di costo e su ognuna delle tre finestre. L’analisi delle quotazioni termina al 31 dicembre 2025. [Preregistrazione](prereg.json) · [Sorgente](replica.py)

## Riscontro sui dati reali

Il modulo ha riprodotto 12 confronti e 36 conti tra strategie e benchmark. Su tutti gli scenari e tutte le finestre lo scarto massimo del saldo è 7,28 × 10⁻¹² USD, quello del TWR è 6,67 × 10⁻¹⁶ e quello del drawdown è 1,12 × 10⁻¹⁶. Gli ordini coincidono per tutti i conti. [Esito per replica e per misura](replica.json)

| Media semplice a 200 sedute, 2019–2025, base | Strategia, USD | PAC proprio, USD | PAC globale, USD | Ordini della strategia | Drawdown strategia |
|---|---:|---:|---:|---:|---:|
| S&P 500 | 84.511,10 | 103.928,13 | 92.433,11 | 104 | 23,82% |
| BTC spot | 153.777,68 | 418.384,40 | 92.433,11 | 111 | 59,40% |

Per esempio, simulare la crypto a 85 punti base per lato adotta prudentemente 80 punti base per chi esegue immediatamente al livello d’ingresso pubblicato sulla pagina Kraken Pro consultata per questa campagna, più 5 punti base di attrito. È un riferimento di costo costante per un test retail. Il volume a trenta giorni può ridurre la commissione. Le tariffe storiche, la sede di esecuzione effettiva e quella da cui deriva il riferimento di prezzo possono differire. Nello stress l’ipotesi sale a 125 punti base per lato. [Listino diretto Kraken Pro](https://www.kraken.com/pro/fees) · [Costo scelto per ciascuna linea](../metodo.md)

Dal repository e con gli input normalizzati locali:

```sh
R=risultati/MULTI-01
D="$HOME/.local/share/quant-monitor/multiasset/daily"
python3 "$R/audit/replica.py" --data "$D" --design "$R/prereg/effective-96-v2.json" \
  --batch "$R/batches/001.json" --out replica-verificata.json
```
