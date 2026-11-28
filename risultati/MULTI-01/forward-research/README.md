# Ricerca prospettica sull’allocazione minima del 25%

Astra Pro, al 28 novembre 2026 ci sono **zero sedute comuni successive alla selezione**, zero figlie preregistrate su osservazioni nuove e zero esiti. La prima revisione richiede 63 sedute in cui esiste un prezzo effettivo per tutti e sette gli strumenti. Il metodo è stato registrato alle 15:12:08 UTC, dopo la scelta delle sette regole alle 15:09:09 UTC e prima della prima osservazione futura. Le impronte identificano metodo, genitori e motore congelati. [Preregistrazione](prereg.json) · [Versione eseguibile](implementation.json) · [Stato della ricerca](status.json)

## Come nasce una nuova ipotesi

1. Il servizio conta le date di contrattazione comuni successive alla data UTC in cui sono stati scelti i genitori. Attende dati fino a ieri UTC. I blocchi diagnostici contengono 63 sedute e non si sovrappongono.
2. Alla chiusura del blocco il servizio riavvia i tre conti a 10.000 USD e rigioca quel solo intervallo. Sono gli stessi 500 USD mensili, gli stessi costi e la stessa modalità di esecuzione del disegno effettivo. Durante i fine settimana le regole crypto possono operare sulle loro chiusure. L’esposizione media considera ogni giorno di calendario, con valorizzazione all’ultima osservazione nativa.
3. Se nel caso base il saldo del genitore è sotto il PAC proprio e l’esposizione media è inferiore all’85%, il servizio registra una figlia con peso del 25% più il 75% del peso già confermato dal genitore. Per esempio, quando il genitore passa in liquidità la figlia detiene il 25% dell’asset. Quando il genitore è interamente investito lo è anche la figlia. Si può registrare al massimo una figlia per asset per trimestre civile UTC.
4. Una finestra è ammissibile solo se la 63ª seduta resta l’ultima data comune disponibile e il controllo arriva entro quattro giorni di calendario. Le finestre scoperte in ritardo sono archiviate. Per generare una figlia serve una finestra iniziata dopo che sia il metodo sia l’implementazione erano stati congelati. Ogni decisione conserva l’impronta delle date, dei prezzi utilizzati e della proposta.
5. La figlia inizia alla prima seduta comune con data UTC strettamente successiva alla registrazione. La prova si chiude alla 63ª seduta di questo nuovo periodo. Si riavviano insieme figlia, genitore, PAC proprio e PAC globale. I conti riportano costi base e stress, saldo netto, versamenti, rendimento TWR e drawdown. Il criterio di successo richiede alla figlia di superare genitore e due PAC con entrambe le tariffe e di restare entro il 35% di drawdown in entrambi i casi.

Il servizio può ritrovare una proposta dopo un riavvio e completarla alla disponibilità dei dati. Le prime scritture restano immutabili. Prima di riutilizzare una decisione verifica anche le impronte delle quotazioni già impiegate. Una decisione mancata resta identificabile nel registro. Il pacchetto su GitHub rappresenta la lettura al momento della pubblicazione. Gli aggiornamenti successivi del servizio vengono conservati sul Debian. [Codice della ricerca](../../../lean/multiasset/forward_research.py)

## Prove eseguite

Due test su mercati sintetici hanno verificato che il servizio attenda 63 nuove osservazioni prima del vaglio, applichi entrambi i modelli di costo e inizi la valutazione su date future. Verificano inoltre l’assenza di duplicati al riavvio, il limite trimestrale, la registrazione delle finestre mancate e il rifiuto di una ricevuta alterata. [Test ripetibili](../../../tests/test_multiasset_forward_research.py)

```sh
python3 -m unittest discover -s tests -p test_multiasset_forward_research.py -v
```
