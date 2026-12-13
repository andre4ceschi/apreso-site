# apreso.org

Sito del Centro di Ricerca APRESO (Applied Research in Society and Organizations), Dipartimento di Scienze Umane, Università degli Studi di Verona.

I contenuti nascono nel Notion del Centro, pagina Website (1c039ba1644b802b93f2fc72514d27c3) e sue sottopagine. Questo repository ne conserva una copia esportata e costruisce il sito statico, pubblicato con GitHub Pages.

## Struttura

| Percorso | Contenuto |
|---|---|
| content/site.json | menu, piè di pagina, slideshow, elenco delle pagine con indirizzo e id Notion, mappa delle tabelle Notion incorporate (filtri compresi) |
| content/pages/*.md | testo delle pagine nel formato in cui il connettore Notion lo restituisce |
| content/db/*.json | righe delle tabelle Notion mostrate sul sito (articoli, servizi, progetti, corsi, moduli, eventi, strumenti, link) |
| assets/ | logo, favicon, caratteri Montserrat, figure della slideshow, foglio di stile |
| build.py | genera _site/ con la sola libreria standard di Python |
| .github/workflows/deploy.yml | a ogni modifica su main costruisce e pubblica il sito |

## Aggiornamento

1. Si legge da Notion la pagina cambiata o la tabella cambiata.
2. Si sostituisce il file corrispondente in content/pages o content/db.
3. Si carica il file su GitHub: l'azione Build and deploy ripubblica il sito in un paio di minuti.

Gli indirizzi delle pagine sono gli stessi del vecchio sito su Super (per esempio /public-engagement/progetti-su-commissione).

Prova in locale: python3 build.py, poi python3 -m http.server dentro _site.
