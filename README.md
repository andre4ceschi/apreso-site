# apreso.org

Sito del Centro di Ricerca APRESO (Applied Research in Society and Organizations), Dipartimento di Scienze Umane, Università degli Studi di Verona.

I contenuti nascono nel Notion del Centro, pagina Website (1c039ba1644b802b93f2fc72514d27c3) e sue sottopagine. Questo repository ne conserva una copia esportata e costruisce il sito statico, pubblicato con GitHub Pages.

## Struttura

| Percorso | Contenuto |
|---|---|
| content/site.json | aree di ricerca, gruppi del Public Engagement, piè di pagina, tavole e didascalie delle aree, elenco delle pagine con indirizzo e id Notion, mappa delle tabelle Notion incorporate (filtri compresi) |
| content/pages/*.md | testo delle pagine nel formato in cui il connettore Notion lo restituisce |
| content/db/*.json | righe delle tabelle Notion mostrate sul sito (articoli, servizi, progetti, corsi, moduli, eventi, strumenti, link) |
| assets/ | logo, favicon, caratteri Montserrat, tavole delle aree (slides/), foglio di stile, site.js (menu, tavole che si disegnano, mappa del Centro) |
| build.py | genera _site/ con la sola libreria standard di Python |
| .github/workflows/deploy.yml | a ogni modifica su main costruisce e pubblica il sito |

## Menu e pagine generate

Il menu ha quattro voci: Il Centro, Ricerca (le quattro aree con i loro temi), Public Engagement (progetti, ricerca applicata, formazione, eventi) e Pubblicazioni. Due pagine non esistono in Notion e sono costruite da build.py: /centro/ (presentazione e composizione presi dalla pagina Website) e /pubblicazioni/ (tutte le righe della tabella degli articoli, per anno, con il tema di appartenenza). La mappa del Centro in apertura e nelle pagine dei temi è calcolata dagli stessi dati: le linee tra temi di aree diverse uniscono temi con almeno quattro coautori in comune, esclusi gli autori presenti in più di metà dei lavori.

## Aggiornamento

1. Si legge da Notion la pagina cambiata o la tabella cambiata.
2. Si sostituisce il file corrispondente in content/pages o content/db.
3. Si carica il file su GitHub: l'azione Build and deploy ripubblica il sito in un paio di minuti.

Gli indirizzi delle pagine sono gli stessi del vecchio sito su Super (per esempio /public-engagement/progetti-su-commissione).

Prova in locale: python3 build.py, poi python3 -m http.server dentro _site.
