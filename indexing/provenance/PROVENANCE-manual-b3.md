# Manual batch 3 — independent curation
Prepared December 28, 2026 UTC against the 496-record live source catalogue. 172 unique links, 172 unique stable IDs, zero normalized URL or title/author collisions with that base. All fields required by the catalogue schema present; no copyrighted body text copied.

| Collection | Records | Classification / evidence |
|---|---:|---|
| Augustinus.it | 63 | 62 original Latin works missing from the prior English list + 1 portal. Published-work index and each resolved work frameset title matched; the search renderer cannot display the inner frames, so no claim of chapter-text inspection. English gloss supplied for discovery, date only where publisher chronology supported it. |
| Vatican | 46 | Benedict XVI's 2007–08 catecheses on the Church Fathers, each clicked through from the Holy See's annual audience index. Clearly contemporary official Church source, not a patristic original or necessarily infallible teaching. |
| Fordham Internet History Sourcebooks | 16 | 15 primary/historical texts in English plus 1 source portal; historical editions, explicit attribution uncertainty where needed. |
| Newman Reader | 29 | 28 works plus the National Institute for Newman Studies works index. Anglican-era sources explicitly marked in summaries, not represented as authoritative Catholic doctrine. |
| Katholikon Orthodox Library | 12 | Eleven primary writings of St. Maximus the Confessor, with publisher-stated Sherwood 1955 translation or PG 90/91 original Greek edition, plus its library portal. Shared pre-schism sources, not Orthodox magisterial authority. |
| Syri.ac | 3 | Scholarly source portal and Aphrahat/Ephrem corpus bibliographies. |
| Patristic Text Archive | 1 | Berlin-Brandenburg Academy open-access primary-source archive. |
| Franciscan Tradition | 1 | Free, public source portal. Links only, not copyrighted editions. |
| Pappas Patristic Institute | 1 | Source and editions directory; some individual listed subscriptions exist, unlike the free directory. |

The companion `manual-b3-provenance.json` maps every record to a source index and verified destination title, with evidence limits. The catalogue contains only original bibliographic descriptions, labels and URLs; it is not a mirror. The authoritative base can change over time; rerun URL/title/author dedup against the latest base and concurrent scraper results before merging. The source portal records intentionally precede per-work records so the source directory will link to the useful index. 
