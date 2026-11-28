# Qualità temporale e replica delle esecuzioni su Exness

Astra Pro, **G114-04-LF cambia segno rispetto al PAC quando anche i segnali sono ricostruiti su Exness**. Sul conto iniziato il 1° gennaio 2023, nello scenario base con 500 USD mensili, l’eccesso finale al 31 dicembre 2024 è +316,96 USD su HistData, +303,17 USD con gli ordini HistData eseguiti su Exness e −394,33 USD su Exness integrale. Un confronto indipendente delle ore rivela anche uno scarto stagionale sistematico tra i due orologi. [Risultati dei 90 confronti](confronti.json) · [Diagnostica degli orologi](lacune-orologio.json)

## Dati e decisioni congelate

La replica usa due anni civili completi, il 2023 già segnalato per le lacune diurne e il 2024 come primo anno civile seguente. Abbiamo usato i **68.046.078 tick** XAUUSD senza suffisso del feed Exness indicativo, con bid, ask e timestamp UTC nello stesso record, raccolti dai 25 archivi mensili dicembre 2022–dicembre 2024. Exness associa questo simbolo ai conti Pro e descrive la propria offerta pubblica per analisi informative. Abbiamo conservato localmente i tick. Il manifesto pubblico contiene link, impronte, conteggi e impronte delle aggregazioni. Il confronto utilizza i costi GOLD su ciascun feed. La liquidità disponibile e il prezzo ottenibile da un conto individuale restano da misurare. [Offerta storica ufficiale Exness](https://www.exness.com/tick-history/) · [Definizioni dei tick e del server](https://get.exness.help/hc/en-us/articles/360021547851-Tick-history) · [Fonti e impronte](fonti.json)

Abbiamo congelato le cinque configurazioni, le release, la finestra comune, i filtri, la mappatura dei segnali e i tre percorsi prima dei nuovi risultati. Sono utilizzate solo H1 osservate. Apertura e chiusura vengono dai primi e ultimi tick effettivi. Il riduttore verifica tutti i timestamp, preserva l’ordine di arrivo anche in caso di parità e controlla entrambi i lati del prezzo. Dicembre ha fornito, in entrambe le serie, 21 sedute ammesse e valide, comprese le ultime 10 necessarie per G114. I conti partono flat con 10.000 USD. Ciascuna serie trasporta in gennaio una decisione G114 maturata prima del 1° gennaio e assegnata alla prima opportunità interna. Per G124 il conteggio è zero. I due conti di ogni scenario ricevono i medesimi apporti. Il caso base a 500 USD arriva a 21.500 USD di capitale versato. [Preregistrazione principale](prereg.json)

## Confronto appaiato dei segnali e dei prezzi

La tabella mostra l’eccesso finale strategia meno PAC in USD, dal 1° gennaio 2023 al 31 dicembre 2024, caso base con 500 USD al mese. A usa segnali e esecuzioni HistData. B conserva integralmente le richieste HistData e applica la prima apertura indicativa Exness ammissibile, rispettando l’ora di decisione e la scadenza originali. C rigenera anche i segnali su Exness. B e C hanno lo stesso PAC, verificato fino agli eseguiti. Da A a B possono cambiare orari di apertura, prezzo, spread, funding sul nozionale e granularità successiva sul conto. [Sei scenari, TWR per anno, costi e riconciliazione](confronti.json)

| Configurazione | A · HistData | B · ordini HistData su Exness | C · Exness |
|---|---:|---:|---:|
| G114-04-LF | +316,96 | +303,17 | −394,33 |
| G124-01-LF | −6.306,14 | −5.729,59 | −5.323,87 |
| G124-02-LS | −6.478,68 | −5.376,75 | −5.159,14 |
| G124-03-LF | −6.133,82 | −5.363,36 | −5.084,98 |
| G124-04-LS | −6.417,10 | −5.092,67 | −4.470,35 |

Per G114, A vince il 2023 di 2,28 punti percentuali sul TWR del PAC e perde il 2024 di 0,24. C perde entrambi gli anni, di 1,00 e 1,16 punti. Nel 2023 i due fornitori osservano in comune 5.034 ore. Exness ne aggiunge 856 e HistData 118. Nel 2024 le ore comuni sono 5.766. Su tutte le 10.800 ore comuni differisce almeno un lato della prima quotazione. Il massimo residuo contabile assoluto fra strategia e PAC, controllati individualmente su tutte le repliche, è inferiore a 5 × 10⁻¹¹ USD. [Risultati e copertura](confronti.json)

## G124, lacune prima del segnale e rifiuti dopo l’emissione

Sul conto GOLD completo (21 maggio 2010–13 novembre 2026), G124-01 e G124-02 producono ciascuno 6.920 richieste. Il motore assegna 6.680 richieste e ne scarta 240 per scadenza. G124-03 e G124-04 producono ciascuno 5.526 richieste, di cui 5.321 assegnate e 205 scadute. Per ciascuna delle quattro configurazioni, sovrascritture, assenza di un’ulteriore opportunità fino alla fine del campione, scarsa qualità dopo l’emissione e altri motivi contano zero. In **ogni** scadenza il primo tick H1 era esattamente alle 14:00:00, istante della decisione. Il motore richiede un tick strettamente successivo e considera solo le aperture H1. La successiva apertura disponibile oltrepassa il limite delle 14:59:59,999. Questa proprietà del simulatore lascia aperto il confronto con l’eventuale secondo tick della stessa ora. [Riconciliazione con i sei scenari originali, per anno e motivo](G124-qualita.json)

Nel 2023, su 260 feriali, HistData presenta 118 mattine con almeno una H1 mancante fra le 08 e le 14, comprese tre senza alcuna H1 mattutina. Altre due mattine hanno almeno un bordo oltre 120 secondi. Con soglia 0,20, 21 mattine non superano la soglia e 119 emettono un segnale. Le 238 richieste entrano tutte nel calendario. Su Exness i corrispondenti conteggi sono 3, 0, 45 e 212. Per G124-02-LS, nella simulazione HistData originaria con 500 USD/mese, le 119 chiusure effettive delle 17 nel 2023 hanno un ritardo mediano di 0,096 s, 95° percentile 1,917 s e massimo 7,326 s. Sull’intero archivio la chiusura più ritardata era dovuta il 5 dicembre 2025 alle 17 UTC ed è avvenuta domenica 7 alle 23:00:01,197, circa 54 ore dopo. [Ritardi delle uscite assegnate e delle chiusure effettive](G124-qualita.json)

Dopo i risultati A/B/C abbiamo fissato un secondo esperimento prima di calcolarlo. Sulle stesse quotazioni Exness abbiamo occultato le 856 H1 del solo 2023 che mancavano nel calendario HistData. Nel percorso D oscuriamo quelle ore **soltanto al generatore di segnali**. E conserva le richieste di D e rimuove le ore anche alla simulazione di esecuzioni e PAC. Per G124-02-LS base-500, il TWR relativo del 2023 passa da **+1,09 pp** in C a **−2,95 pp** in D e **−2,97 pp** in E. Gli eseguiti passano da 422 a 234 già in D. Il cambiamento include possibili effetti sul sizing successivo. Il controfattuale riguarda le ore etichettate come assenti nello specifico allineamento UTC. Non ricostruisce quotazioni vere mai ricevute da HistData. [Addendum congelato](prereg-lacune-orologio.json) · [48 confronti sulla rimozione delle ore](lacune-orologio.json)

## Orologi e sensibilità di G114

Abbiamo confrontato a parità di campione mensile HistData all’ora etichettata t con Exness a t−1 h, t e t+1 h. Per aprile–ottobre di **entrambi** gli anni, la mediana dello scarto assoluto fra mid di apertura è minima a **t−1 h**. Vale da 0,03 a 0,05 USD/oncia, contro 0,96–2,78 USD all’ora con la stessa etichetta. Nei restanti dieci mesi il minimo è a t. A luglio 2024 le correlazioni dei rendimenti open→close sono rispettivamente 0,998 a −1 h e −0,006 a 0 h. Il confronto identifica un disallineamento relativo stagionale. Un controllo successivo con Dukascopy colloca lo scarto nella serie HistData elaborata dal progetto nei mesi di luglio campionati. Le quattro ore campione del mirror sono state verificate sui tick del fornitore. [Confronto dei tre orologi](../orologi/README.md) Le esecuzioni A–E e il benchmark pubblicati usano l’UTC congelato. Questo limita in particolare l’interpretazione di G124 come strategia riferita a una precisa ora di mercato e il confronto dei reset. [Risultati di tutti i tre lag per ogni mese](lacune-orologio.json) · [Convenzione temporale originale di GOLD](../../../lean/gold/Dati.md)

Per G114, la ricostruzione indipendente della regola originaria riproduce tutte le richieste su ciascun feed. Sull’intervallo 2023–2024, usare rendimenti close-to-close solo tra H1 contigue elimina 27 delle 419 opportunità originali HistData e cambia 5 target sulle restanti. Accoppiare anche H1 separate da buchi nel calcolo bipower aggiunge 95 opportunità e cambia 15 pesi nelle date comuni. Ammettere le H1 con bordi stantii, a parità di regola di adiacenza, lascia invariati i 419 segnali di questi due anni. Su Exness le stesse prove cambiano rispettivamente 4, 2 e 1 target sulle 514 opportunità. I confronti sui target misurano la sensibilità del segnale. [Per anno, ore scartate, opportunità e pesi](G114-sensibilita.json)

## Riproduzione

Dal progetto operativo, con gli input e i job GOLD congelati disponibili, eseguire il modulo qui sotto. Sono richiesti Python con NumPy, g++ con C++17 ed unzip. La cartella di output deve contenere i due documenti preregistrati. Il comando scarica gli archivi Exness pubblici mancanti nel deposito locale. Le impronte in `fonti.json` permettono di controllare ogni archivio originale e ogni aggregazione oraria.

```bash
OPENBLAS_NUM_THREADS=1 python3 -m lean.gold.feed_crosscheck risultati/GOLD-331/feed
python3 -m unittest tests.test_gold_feed_crosscheck -q
```

[Modulo di analisi](../../../lean/gold/feed_crosscheck.py) · [Riduttore Exness](../../../lean/gold/exness_hourly.cpp) · [Test sintetici](../../../tests/test_gold_feed_crosscheck.py)
