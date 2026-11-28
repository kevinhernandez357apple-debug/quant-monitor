"""Registro versionato di ipotesi GOLD. Ogni configurazione ha una regola distinta ed eseguibile."""
from pathlib import Path

FAMILIES = {
    "A": "Trend e persistenza", "B": "Breakout e continuazione",
    "C": "Ritorno alla media", "D": "Intraday e sessioni",
    "E": "Regimi", "F": "Calendario", "G": "Informazioni esterne",
    "H": "Modelli predittivi", "I": "PAC e allocazione",
}
# Le barre D1 sono giorni UTC completati con almeno 12 ore quotate. Il prezzo di calcolo
# è midpoint. L'esecuzione si basa sempre sui lati osservati alla successiva apertura H1.
RULES = [
    ("Prezzo e media", "Persistenza sopra la media di 100 sedute. Target long sopra (1+banda)*SMA, flat sotto (1−banda)*SMA, altrimenti regime mantenuto."),
    ("Incrocio delle medie", "Persistenza delle medie semplici veloci/lente. Long quando SMA veloce supera lenta, altrimenti cash o short nella variante dichiarata."),
    ("Momentum temporale", "Tendenza su una finestra di n sedute. Seguire il segno del log rendimento a n giorni, target flat o short per segno negativo."),
    ("Pendenza dei log prezzi", "Seguire una pendenza OLS positiva su 60 chiusure logaritmiche; il segno negativo chiude il long."),
    ("Media adattiva", "La persistenza può accelerare il trend. KAMA con efficienza 10, velocità EMA 2/30, long sopra KAMA e cash sotto; G001 è controllo a media semplice."),
    ("Persistenza dei segni", "Conferma del movimento. Long se almeno 12 dei precedenti 20 cambi giornalieri sono positivi e il rendimento 20 sedute è positivo, altrimenti cash."),
    ("Consenso temporale", "Almeno due rendimenti positivi su 20, 60, 120 sedute danno target long; altrimenti cash."),
    ("Pullback in trend", "In trend sopra SMA100, aprire long quando la seduta precedente scende e la corrente chiude in rialzo. Uscita al quinto giorno o sotto SMA100."),
    ("Canale Donchian", "Una chiusura oltre i massimi delle precedenti n sedute attiva il long. Chiusura sotto i minimi di exit sedute chiude; variante LS ha canale speculare per le vendite."),
    ("Canale ATR", "Long su close sopra SMA20 precedente più 1,5 ATR14 precedente; uscita sotto SMA20."),
    ("Compressione e rottura", "Long sopra il massimo delle precedenti 20 sedute soltanto se la volatilità a 10 sedute precedente è inferiore al 70% della volatilità a 60. Uscita sul minimo a 10."),
    ("Inside bar", "Se la seduta precedente è contenuta nella propria barra madre, una chiusura sopra il massimo della madre apre long. Uscita dopo cinque sedute o sotto il minimo madre."),
    ("Range stretto", "Dopo il range minimo delle precedenti n sedute, chiusura sopra il suo massimo apre long. Uscita dopo cinque sedute o sotto il minimo della barra stretta."),
    ("Livello precedente", "Una chiusura oltre il massimo della seduta precedente attiva long. Chiudere sotto il minimo precedente."),
    ("Rottura e retest", "Una chiusura oltre il massimo a 20 memorizza il livello. Entro cinque barre successive, minimo a contatto e chiusura sopra lo stesso livello aprono long, uscita dopo dieci o sotto quel livello."),
    ("Pivot confermati", "Pivot massimo confermato da due barre complete per lato; close sopra l'ultimo pivot attiva long, sotto l'ultimo pivot minimo chiude."),
    ("Z-score con scadenza", "Estremo sotto la media delle precedenti n chiusure di z deviazioni standard: long. Uscita alla media o dopo cinque sedute. Stop 2 ATR14 su close H1, fill alla prima apertura successiva; budget di perdita iniziale 0,5% NAV."),
    ("Rientro nelle bande", "Long al ritorno sopra −2 deviazioni dopo una chiusura esterna; centro e dispersione dalle precedenti 20 sedute per ciascuna osservazione. Chiusura a z>=0 o dopo cinque sedute."),
    ("RSI con conferma", "RSI simple a 7 variazioni. Long al riattraversamento di 25 dal basso, uscita sopra 60, al massimo dieci sedute; variante opzionale con close sopra SMA100."),
    ("Rendimento anomalo", "Long dopo una seduta con log rendimento sotto la media dei precedenti 60 rendimenti meno 2 deviazioni standard. Uscita dopo tre sedute."),
    ("Falsa rottura", "Un minimo sotto il minimo delle precedenti 20 sedute seguito da chiusura sopra il livello attiva long. Uscita dopo tre sedute."),
    ("Ritorno all’apertura", "A Londra fra le 09 e le 14, dopo una chiusura H1 inferiore all'apertura delle 08 di almeno un ATR H1 a 20 barre, long. Uscita al recupero dell'apertura o dalle 16 locali."),
    ("Ritorno alla chiusura", "Long dopo una chiusura D1 distante sotto la chiusura precedente di almeno 1,25 ATR14 precedente. Uscita sul recupero del riferimento fissato o dopo tre sedute."),
    ("Equilibrio dinamico", "Livello esponenziale causale con guadagno 0,1 e dispersione dei residui precedenti a 30 sedute. Long oltre due deviazioni sotto il livello precedente, uscita al recupero o dopo cinque."),
    ("Opening range Londra", "Range della prima ora 08 Londra, con DST. Compra dopo una chiusura H1 sopra il massimo, vendi nella variante LS sotto il minimo; un ingresso per sessione, flat alla prima apertura dalle 16 locali."),
    ("Opening range New York", "Range della prima ora 09 New York (orologio civile, DST). Breakout sulla chiusura di un'ora successiva, una sola entrata entro le 14, flat dalle 16 locali."),
    ("Breakout range asiatico", "Range completo 00–06 UTC. La prima chiusura oltre il massimo fra 07 e 12 UTC genera long, lato opposto in LS. Uscita 16 UTC."),
    ("Falso breakout asiatico", "Range completo 00–06 UTC. Prima chiusura sotto il minimo e successiva chiusura di nuovo dentro il range prima delle 13 UTC generano long, uscita 16 UTC."),
    ("Persistenza fra sessioni", "Segno della variazione dal primo open UTC 00 al close UTC 05, dopo conferma di sei ore. Alle 07 UTC long se positivo, uscita alle 12 UTC."),
    ("Inversione fra sessioni", "Come G029, ma long se il movimento asiatico è negativo e uscita alle 12 UTC."),
    ("Prima e ultima sessione", "Segno dalle 08 alle 10 locali di Londra, due ore complete. Long alle 13 locali se positivo, flat alle 16."),
    ("Gap di riapertura", "Pausa osservata almeno 30 ore, gap di riapertura inferiore a −0,5% rispetto all'ultimo close. Conferma attendendo la prima H1 completa e rialzista, long alla seguente apertura, uscita dopo 6 ore."),
    ("Trend a volatilità contenuta", "Long sopra SMA100 quando la volatilità a 20 sedute è inferiore a quella a 100; altrimenti cash."),
    ("Trend a volatilità crescente", "Long sopra SMA100 solo quando la volatilità a 20 supera quella a 100; altrimenti cash."),
    ("Reversion a volatilità bassa", "Regola G017 con finestra 20 e z=2, acquisti ammessi solo se volatilità a 20 sotto volatilità a 100. Identiche uscita, scadenza e stop."),
    ("Rientro dopo shock", "Long dopo un log rendimento < −2 volatilità pregresse a 40 seguito, entro tre sedute, da una chiusura rialzista e range sotto quello dello shock. Uscita dopo cinque sedute."),
    ("Compressione percentile", "Breakout G009 20/10 solo se, prima della rottura, il range normalizzato ATR14/close è nel quartile inferiore delle precedenti 120 osservazioni."),
    ("Efficienza del percorso", "Rapporto tra spostamento netto assoluto e somma degli spostamenti assoluti a 20 sedute. Sopra 0,4 segue il segno 20, sotto segue il rientro con z20 sotto −1,5; target long/flat calcolato ogni seduta."),
    ("Autocorrelazione", "Autocorrelazione a lag uno su 60 log rendimenti. Seguire direzione a 5 sedute sopra +0,10, invertirla sotto −0,10, cash in mezzo."),
    ("Regime probabilistico", "Filtro a due stati gaussiano su rendimenti: scala base dal passato a 60, sigma di stato 0,7 e 1,8 volte la base, probabilità di restare 0,95. Long sopra SMA60 con probabilità filtrata di bassa volatilità >0,65."),
    ("Inizio mese", "Long nei primi tre giorni feriali di calendario del mese, usando la data già nota, cash negli altri. Nessun acquisto su un giorno privo di quote."),
    ("Fine mese", "Long negli ultimi tre giorni feriali di calendario del mese; cash negli altri."),
    ("Passaggio di mese", "Long negli ultimi due e nei primi due giorni feriali di calendario, cash negli altri."),
    ("Weekday appreso", "Stimare rendimento settimanale per giorno UTC su 252 sessioni precedenti. Long all'apertura nei weekday con rendimento medio giornaliero positivo e almeno 30 osservazioni."),
    ("Ora appresa", "Media dei rendimenti open→close nell'ora civile di Londra sui 60 esempi precedenti della stessa ora. Long se la media è superiore a 1 bp, altrimenti cash; esecuzione sulla nuova ora."),
    ("Mese dell’anno appreso", "Usare le ultime cinque osservazioni di quel mese già concluso, con almeno tre disponibili. Long nel mese se il rendimento medio è positivo."),
    ("Fine trimestre", "Long negli ultimi cinque giorni feriali di marzo, giugno, settembre e dicembre; cash fuori finestra."),
    ("Filtro di calendario", "Come G002 20/100 long/flat, con esposizione consentita solo negli ultimi e nei primi cinque feriali del mese."),
    ("Indice dollaro", "Indice USD di ricerca equiponderato verso EUR, GBP e JPY, con rendimento a 20 giorni. Long oro quando il dollaro scende; osservazioni FX sincronizzate, ritardo minimo di 24 ore."),
    ("Rendimenti reali", "Variazione a 20 sedute del Treasury reale 10 anni. Servono vintage e timestamp di pubblicazione che precedano l'ordine."),
    ("Curva nominale", "Variazione a 20 sedute della pendenza Treasury 10y−2y, con vintage coerenti e timestamp di pubblicazione."),
    ("Oro e argento", "Z-score a 60 sedute del rapporto oro/argento allineato: long oro se il rapporto rientra dal quartile inferiore; occorrono quotazioni argento coeve."),
    ("Rischio azionario", "VT come termometro del mercato globale: long oro se il rendimento azionario USD a 60 sedute è negativo. Serie TRI elaborata, ritardo conservativo due giorni dalla chiusura nota."),
    ("Posizionamento COT", "Long oro se il percentile a tre anni della posizione netta aggregata rompe il quartile superiore; servono serie storica e calendario reale delle pubblicazioni CFTC."),
    ("Eventi macro", "Seguire solo reazioni a CPI superiori al consenso alla pubblicazione; occorrono reale orario di annuncio e consenso contemporaneo."),
    ("Flussi sull’oro", "Long su crescita netta delle disponibilità ETF oro in cinque sedute; servono livelli e data e ora effettive di pubblicazione storica."),
    ("Autoregressione", "AR(1) su 252 log rendimenti precedenti, previsione della seduta seguente. Long se il rendimento stimato supera 1 bp, altrimenti cash."),
    ("Regressione regolarizzata", "Ridge sulle quattro feature causali (momentum 1/5/20 e volatilità20), target rendimento del giorno futuro. Fit su 252 esempi, embargo due barre e riaddestramento ogni 21 sedute; ingresso se previsione >1 bp."),
    ("Classificazione logistica", "Regressione logistica regolarizzata su 252 esempi delle stesse feature, etichetta ritorno futuro >2 bp, due barre di embargo, aggiornamento ogni 21. Long se probabilità >0,55."),
    ("Albero poco profondo", "Albero di regressione profondità 1 sulle quattro feature causali. Split scelto tra quartili e almeno 30 osservazioni per foglia su training 252; previsione >1 bp implica long."),
    ("Ensemble di alberi", "Media di nove alberi di profondità 1 su sottoinsiemi contigui di 180 giorni e feature sorteggiate con seme fisso. Training 252 con embargo di due sedute e rifit ogni 21, long sopra 1 bp."),
    ("Quantile condizionale", "25° percentile dei rendimenti futuri dei 40 vicini più prossimi nelle quattro feature standardizzate su un training di 252 sedute. Long se quantile >1 bp; rifit ogni 21 con embargo di due barre."),
    ("Direzione e volatilità", "Ridge G058, esposizione long pari al minimo fra 1 e volatilità annuale obiettivo 10% / volatilità pregressa 20 quando la previsione supera 1 bp."),
    ("Filtro di ingresso", "Segnale base G002 20/100. Classificatore logistico su sole osservazioni storiche ammesse dalla regola base e etichetta indipendente di ritorno futuro >2 bp. Target long soltanto con probabilità >0,55."),
    ("Contributi con trend", "Investire la liquidità disponibile solo con SMA20 sopra SMA100, senza vendere le once già acquistate. Investire i fondi in attesa al primo segnale ammissibile."),
    ("PAC con ritardo", "Quando la chiusura è inferiore a SMA20, investire i fondi in attesa; acquistare comunque entro il limite del quinto feriale del mese, alla prima apertura ammissibile. Nessuna vendita."),
    ("Target oro/cash", "Riportare il peso dell'oro al target definito alla prima quotazione di ogni mese. Tutto il capitale condivide un conto."),
    ("Obiettivo di volatilità", "Una volta la settimana portare il peso oro/cash al minimo fra 1 e target di volatilità annualizzata / volatilità degli ultimi 20 log rendimenti giornalieri."),
    ("Riduzione su drawdown", "Rischio sullo strumento: peso 25% se la chiusura scende del 10% dal massimo delle 63 sedute, 100% al recupero fino a −3%. Stato mantenuto nella fascia intermedia."),
    ("Nucleo e tattica", "Unico target = peso fisso del nucleo long + peso residuo * indicatore G002 20/100 long. Regolazione giornaliera dopo chiusura D1."),
    ("Pesi fissi", "Portafoglio unico dei segnali preregistrati G002 20/100, G009 20/10 e G068 vol 10% a pesi uguali; nessun peso stimato sui risultati."),
    ("Pesi causali", "Ripesare mensilmente i tre segnali G071 con inverse volatilità realizzate delle rispettive esposizioni teoriche sui 126 giorni passati. Pesi normalizzati; spostamento massimo 10 punti percentuali per componente a ribilanciamento."),
    ("Conflitto fra orizzonti", "Estensione: usare solo accordi di direzione fra momentum 20 e 120 e ridurre a metà se il percorso 20 è poco efficiente. Isola conflitto e qualità rispetto al semplice voto G007."),
    ("Rapporto downside/upside", "Estensione: peso oro ridotto alla metà se la somma quadratica dei rendimenti negativi supera due volte quella dei positivi su 60 sedute, long altrimenti. Evita una nuova soglia di media mobile."),
    ("Ritardo di conferma", "Estensione: richiedere tre chiusure consecutive sopra o sotto la media a 50 prima di cambiare lo stato. Verifica il costo di temporizzazione rispetto a G001."),
    ("Asimmetria dei breakout", "Estensione: entrare solo se il primo breakout a 20 è confermato da una chiusura nell'ultimo quarto del range giornaliero. Uscita sul minimo a 10."),
]
FIRST = [2, 9, 17, 25, 38, 65, 68, 70]
BLOCKED = {
    50:"Vintage e orari storici di pubblicazione di DFII10 ancora da certificare.",
    51:"Curva ed edizioni storiche 2y/10y con timestamp di disponibilità da acquisire.",
    52:"Quotazioni argento coerenti con i timestamp di XAU/USD da acquisire e congelare.",
    54:"Occorre storico COT con calendario reale di pubblicazione e revisioni.",
    55:"Occorre storico pubblico del consenso CPI prima dell’annuncio.",
    56:"Data e ora effettive delle pubblicazioni storiche delle giacenze non verificate.",
}
PARAMS = {
    1:[{"band":0},{"band":0.01}], 2:[{"fast":20,"slow":100},{"fast":10,"slow":50},{"fast":50,"slow":200}],
    3:[{"n":60},{"n":20},{"n":120}], 9:[{"n":20,"exit":10},{"n":55,"exit":20},{"n":100,"exit":20}],
    13:[{"n":4},{"n":7}], 17:[{"n":20,"z":2},{"n":50,"z":1.5}],
    19:[{"filter":False},{"filter":True}], 25:[{"range_hours":1},{"range_hours":2}],
    26:[{"range_hours":1},{"range_hours":2}], 67:[{"weight":0.25},{"weight":0.50},{"weight":0.75},{"weight":1.0}],
    68:[{"vol":0.10},{"vol":0.05},{"vol":0.15}],70:[{"core":0.75},{"core":0.50}],
}
LS = {2,3,9,25,26,27}
TRUSTED_INPUT = Path.home()/".local/share/quant-monitor/forex"

def quarter_files():
    data=Path.home()/".local/share/quant-monitor/gold/data-m15"
    return [data/"XAUUSD.npz",data/"manifest.json"]


def silver_files():
    data=Path.home()/".local/share/quant-monitor/gold/external/xagusd"
    return [data/"XAGUSD.csv.gz",data/"manifest.json"]


def external_files():
    silver_qa = Path.home()/".local/share/quant-monitor/gold/independent-silver-check.json"
    return {49:[TRUSTED_INPUT/"fx-h1"/(pair+".csv.gz") for pair in ("EURUSD","GBPUSD","USDJPY")],
            53:[TRUSTED_INPUT/"data/vt.csv"], 25030:quarter_files(),52:[*silver_files(),silver_qa]}

def cards():
    result=[]
    for n,(title,rule) in enumerate(RULES,1):
        family="ABCDEFGHI"[(n-1)//8] if n<=72 else {73:"A",74:"E",75:"A",76:"B"}[n]
        result.append(dict(id=f"G{n:03}",card=f"G{n:03}",title=title,hypothesis=title,
            family=family,family_title=FAMILIES[family],rule=rule,extension=n>72,
            dependencies=["H1 XAUUSD sorgente congelata"]+[str(p) for p in external_files().get(n,[])],
            status="blocked_data" if n in BLOCKED else "pending", reason=BLOCKED.get(n,""),
            next_step=BLOCKED.get(n,"Confronto annuale con PAC e controllo dei costi.")))
    if all(f.is_file() for f in external_files()[52]):
        card=result[51]
        card.update(status="pending",reason="",next_step="Verificare il rapporto oro/argento con almeno 56 ore di ritardo e un solo strumento eseguito.")
    from .next_batch import extra_cards
    from . import after_wave, wave_alloc, wave_trend
    return result + extra_cards() + wave_trend.cards() + wave_alloc.cards() + after_wave.cards()


def configurations(include_extensions=True):
    registry = cards()
    survey = FIRST+[n for k in range(8) for f in range(9) if (n:=f*8+k+1) not in FIRST]
    configs=[]
    for rank,n in enumerate(survey+list(range(73,len(RULES)+1))):
        if n>72 and not include_extensions: continue
        card=registry[n-1]
        params=PARAMS.get(n,[{}])
        variants=[(p,"LF") for p in params]
        if n in LS: variants.append((params[0],"LS"))
        for i,(p,direction) in enumerate(variants):
            config=dict(card, id=f"G{n:03}-{i+1:02}-{direction}", direction=direction,
                params=dict(p), priority=(rank if i==0 and n<=72 else (1000+rank if n>72 else 2000+100*i+rank)),
                timeframe="H1" if 25<=n<=32 or n in (22,45) else "D1",
                sizing="Contratto oro intero, rischio massimo 1x all'ingresso; per G017 e G035 stop-close con 0,5% del NAV.")
            if n in (49,53) and not all(path.is_file() for path in external_files()[n]):
                config.update(status="blocked_data",reason="Archivio del segnale esterno mancante.")
            if n==52 and config["status"]=="pending":
                config.update(id="G052-ratio60-lag2-LF",priority=10,external_coverage_report=str(external_files()[52][-1]),params={"window":60,"wait_full_days":2,"max_age_hours":120,"max_holding":10},
                    rule="Ore 16:00 UTC nei feriali. Usare log(mid XAU/mid XAG) solo con le due ultime quotazioni H1 delle 15 UTC nell'ultimo minuto della barra. Long sul riattraversamento rialzista del quartile inferiore empirico delle 60 osservazioni precedenti mentre z<0; uscita a z>=0 o dopo 10 osservazioni. Sorgente D+3 alle 00 UTC, ritardo minimo 56 ore, cutoff 120 ore, storia 60 osservazioni in massimo 110 giorni. Tutti gli ordini e i costi sono esclusivamente XAUUSD.")
            configs.append(config)
    for rank,n in enumerate((9,38)):
        card=registry[n-1]
        config=next(c.copy() for c in configs if c["card"]==card["card"] and c["direction"]=="LF")
        config.update(id=card["card"]+"-H4-LF",timeframe="H4",priority=2600+rank,
            rule=card["rule"]+" Variante H4: ogni finestra è in barre H4 complete composte da quattro H1 consecutive; target alla prima apertura successiva senza anticipare l’ultima H1.")
        configs.append(config)
    subdata=quarter_files()
    half=next(c.copy() for c in configs if c["id"]=="G025-01-LF")
    half.update(id="G025-30M-H1-LF",params={"range_minutes":30,"confirm_hours":1},priority=12,
        timeframe="M15/H1",dependencies=half["dependencies"]+[str(f) for f in subdata],
        rule="Range 08:00–08:30 Londra dalle prime due barre M15 osservate, con DST. Dopo il range, una chiusura H1 sopra il massimo apre long alla prima apertura H1 eseguibile. Un ingresso per sessione, l'ultima decisione ammessa alle 14, uscita dalle 16 locali. M15 mancanti o close H1 antecedente alla chiusura del range inibiscono il segnale.",
        next_step="Confrontare 30, 60 e 120 minuti con la stessa convenzione per conferma, quote e costi.")
    if not all(f.is_file() for f in subdata):
        half.update(status="blocked_data",reason="Snapshot verificato XAUUSD M15 mancante.")
    configs.append(half)
    if include_extensions:
        from .next_batch import extra_configs
        configs.extend(extra_configs())
        from .variants import variant_configs
        configs.extend(variant_configs(configs))
        from . import after_wave, wave_alloc, wave_trend
        configs.extend(wave_trend.configs())
        configs.extend(wave_alloc.configs())
        configs.extend(after_wave.configs())
        from .wave_controls import controls_configs
        configs.extend(controls_configs())
    return sorted(configs,key=lambda c:c["priority"])
