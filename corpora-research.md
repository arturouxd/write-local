# Spanish corpora research — sources of truth for Write Local
Researched 2026-12-13. Primary sources where possible. Nothing downloaded,
nobody contacted, no sign-ups.

## Plain summary
Arturo's idea is right in direction: large samples of real writing per
place beat one contributor for *evidence*. But the honest finding is:

**There is no public dataset of 100K raw writing samples from Cuenca.**
City-level raw text at that scale does not exist as a legal public download
for Ecuador. What exists is:
1. **Country-level web text at scale** — CEREAL has an Ecuador slice
   (1.1 GB file) classified by country. This is the closest thing to
   Arturo's idea that can be used legally today.
2. **Small, gold-standard spoken corpora by city** — PRESEEA has Quito
   (not Cuenca): ~18 interviews per city in the public sample, with age,
   sex, education. Tiny, but trustworthy and truly local.
3. **Dictionaries with regional marks** — the Diccionario académico de
   ecuatorianismos (8,138 entries, region of use noted), ASALE's
   Diccionario de americanismos (70,000 entries), VARILEX (lexical
   variation by city/country). Reference truth, not raw samples.
4. **Huge web corpora with no location** — OSCAR, mC4, CulturaX,
   Common Crawl. Enormous Spanish, but country must be inferred from
   domains/URLs, and copyright in the underlying text is not licensed
   to us.
5. **Social platforms** — X, Reddit, YouTube. Real informal local
   language, but access is now paid, gated, or terms-restricted, and
   geolocation is sparse and noisy. Scraping them against their terms
   is not a legal route.

So the practical architecture is hybrid, exactly as designed:
corpus evidence at country scale (CEREAL) + gold local validation
(PRESEEA Quito, DAE) + later, our own legally-collected Cuenca samples
(local .ec sources, public channels via official APIs, community
contributions with consent) once there is traction.

---

## Ranked shortlist — best 3 to start an Ecuador pilot

### 1. CEREAL (Corpus del Español REAL) — Ecuador slice
- **What:** Spanish documents extracted from Colossal OSCAR (Common
  Crawl), each classified by country of origin; 24 countries.
  Ecuador file `cereal.ec.bz2` is 1.1 GB compressed. Published research
  table lists ~1.62M Ecuador documents / ~66.7M tokens in v1, of which
  ~64K documents carry the country in the URL itself (ccTLD, most
  trustworthy); the rest are classifier-inferred.
- **Location:** country only. No region/city. Cuenca cannot be isolated
  except by filtering domains/URLs/text mentions ourselves.
- **Register:** written web text, mixed formal/informal, news-heavy.
- **License:** annotations CC0; **text copyright stays with original
  owners** (via OSCAR/Common Crawl). Use for aggregate statistics,
  frequencies, candidate extraction. Do not republish raw text as ours.
- **Access/cost:** free download from Zenodo, per-country files.
- **Bias/limits:** web skew (urban, literate, news/commerce), classifier
  errors for inferred-country docs, Spain/Mexico dominate the whole.
- **Fit for Ecuador pilot:** best available scale evidence for Ecuador.
- **First concrete step:** download only the README + preview file,
  inspect format and fields; then decide on the 1.1 GB Ecuador file and
  a sampling plan (e.g. ccTLD-only subset first) before any bulk work.
- Sources: https://zenodo.org/records/14771240 ·
  https://aclanthology.org/2024.vardial-1.5.pdf

### 2. PRESEEA — Quito spoken corpus
- **What:** sociolinguistic interviews, same method in ~50 cities.
  Public web sample: 18 interviews per city, transcribed, balanced by
  sex, 3 age groups, 3 education levels. Quito (Ecuador) is a PRESEEA
  city; Cuenca is not.
- **Location:** city level (Quito), plus speaker demographics.
- **Register:** spoken, semi-directed interview. The gold standard for
  how people actually talk, not how news writes.
- **License/access:** free web consultation at preseea.uah.es; full
  audio/materials are more restricted and team-held. Treat as
  consult-and-cite, not bulk-download-and-republish, until terms for
  reuse are confirmed in writing.
- **Cost:** free to consult.
- **Bias/limits:** tiny (18 interviews in public sample), interview
  register is not street register, Quito ≠ Cuenca ≠ Guayaquil.
- **Fit:** validation layer. When CEREAL suggests an Ecuadorian form,
  PRESEEA Quito shows whether real speakers use it, and who.
- **First concrete step:** manually query 10 known Ecuadorian forms
  (e.g. from our 30 cases) in the Quito sample and log hits/contexts.
- Sources: https://preseea.uah.es/sites/default/files/2022-02/Marcas%20y%20etiquetas%20m%C3%ADnimas%20obligatorias%20para%20materiales%20de%20PRESEEA_Moreno%20Fern%C3%A1ndez%20%282021%29.pdf ·
  https://congresosalcala.fgua.es/preseea25/ficha/4768/presentacion/

### 3. Diccionario académico de ecuatorianismos (DAE) + ASALE / VARILEX
- **What:** DAE (Academia Ecuatoriana de la Lengua, 2024): 8,138
  entries + 2,283 sub-entries, descriptive not normative, region of use
  noted, examples from press/books/TV/social media. Online search +
  PDF via Ecuador's Ministry of Education resources site.
  ASALE Diccionario de americanismos: 70,000 entries, 120,000 senses,
  geographic/social/cultural marks per sense, free online consultation.
  VARILEX: lexical variation surveys since 1993, ~11,000 forms,
  ~400,000 records, cities in 24 countries (Quito included); revised
  VARILEX-R: 934 items, 9,057 variants, 21 countries, predominant vs
  marginal use annotated by local linguists.
- **Location:** DAE region-level within Ecuador; ASALE country/zone
  marks (Ec.); VARILEX city (original) / country (revised).
- **Register:** dictionary entries with register marks, not raw text.
- **License/access:** free to consult online. **No bulk-download license
  found** — use as reference and seed list with citation; do not scrape
  and republish the dictionaries wholesale.
- **Cost:** free consultation; DAE print book is paid.
- **Bias/limits:** lexicographers lag living slang; diatopic marks are
  known to be incomplete (the Ecuadorian Academy itself publishes a
  corrections file for Ec. marking in RAE/ASALE works).
- **Fit:** seed lexicon for the checker and ground truth to test corpus
  findings against. This is where "retirar vs recoger"-type entries
  get their citation.
- **First concrete step:** hand-build a 50-entry Ecuador seed list from
  DAE/ASALE with full citation per entry (term, region mark, register,
  source, date consulted) in our entry schema.
- Sources: https://www.academiaecuatorianadelalengua.org/la-ael-presenta-su-diccionario-academico-de-ecuatorianismos/ ·
  https://recursos.educacion.gob.ec/diccionario/ ·
  https://www.asale.org/obras-academicas/diccionarios/diccionario-de-americanismos ·
  https://arxiv.org/html/2602.09346v1

**Runner-up: CORPES XXI (RAE)** — 455M forms, ~420K documents, written
+ oral transcripts, all Spanish-speaking countries, free web query with
country geolocation of forms and downloadable frequency inventories.
No bulk text download. Best for "how frequent is X in Ecuador vs Spain"
validation queries. https://www.rae.es/banco-de-datos/corpes-xxi

---

## Full survey

### Reference corpora (curated, query-only)
| Source | Size | Location | Register | Access/license | Fit |
|---|---|---|---|---|---|
| CORPES XXI (RAE/ASALE) | ~455M forms, ~420K docs (v1.5, 2026) | country; geolocated stats | 90% written (books/press/web), ~10% oral transcripts; 70% America / 30% Spain by design | Free web query; inventories downloadable; no bulk text | Validation frequencies per country |
| CREA (RAE) | ~160M forms (1975–2004); annotated v1.0 ~122.5M forms, 1975–2000 | country | written + ~9M oral forms | Free web query | Historical baseline; dated |
| PRESEEA | 18 interviews/city public sample; ~50 cities; final ~1,000 interviews | **city** + demographics | spoken interviews | Free web consult; full materials restricted | Gold local validation; Quito yes, Cuenca no |

Sources: https://www.rae.es/banco-de-datos/corpes-xxi ·
https://www.rae.es/banco-de-datos/crea ·
https://www.rae.es/banco-de-datos/crea/crea-version-anotada

### Web corpora (scale, weak location, inherited copyright)
| Source | Size | Location | Register | Access/license | Fit |
|---|---|---|---|---|---|
| CEREAL | 121 GB total; Ecuador 1.1 GB | **country** (URL ccTLD + classifier) | web written | Free Zenodo download; annotations CC0, text copyright not ours | **Best start** |
| OSCAR 23.01 | 166 languages; Spanish subset huge | none (language only) | web written | Hugging Face download; packaging CC0, text not owned | Raw material; needs country inference |
| mC4 | 6.3T tokens, 101 languages | none | web written, C4-filtered | ODC-BY packaging + Common Crawl terms | Same as OSCAR, cleaner |
| CulturaX | 6.3T tokens, 167 languages (mC4+OSCAR cleaned) | none | web written | Gated Hugging Face (agree to share contact info); terms follow mC4+OSCAR | Same; gate + size make it worse for a pilot |
| Common Crawl | petabytes, monthly crawls, WARC/WAT/WET | URL/domain only (.ec possible) | everything on the web | Free download (S3, requester-pays egress); terms: crawled content keeps owners' rights, no personal-data harvesting, legal advice recommended | Build-our-own .ec slice later; heavy engineering |
| Leipzig Corpora | Spanish news/web, 10K–1M+ sentences per corpus | none reliable | news/web sentences, shuffled | Download; terms conflict in sources (CC BY vs CC BY-NC) — treat as non-commercial until confirmed | Frequency lists only |
| Wikipedia (es) | ~1.28M articles | none (one Spanish edition; no regional editions) | encyclopedic, neutral, edited | Dumps free; CC BY-SA 4.0 | Clean formal baseline; anti-local by design |
| Google Books Ngrams (spa) | yearly 1–5-gram counts, books to 2022 | none | published books, historical | Free download, CC BY 3.0 | Diachronic frequency only; no context, no place |

Sources: https://zenodo.org/records/14771240 · https://oscar-project.org/ ·
https://huggingface.co/datasets/SEACrowd/culturax ·
https://groups.google.com/g/common-crawl/c/wZwjDoxEilw ·
http://en.wikipedia.org/wiki/Wikipedia%3ADatabase_download ·
https://books.google.com/ngrams/info

### Social / informal (real local language, hard access)
- **X/Twitter:** historic geolocated Spanish tweet research exists
  (Gonçalves & Sánchez: ~50M geolocated Spanish tweets over 2 years,
  Varilex concepts; found urban "superdialect" vs rural/small-town
  varieties — directly relevant to Arturo's identity concern). That
  data is not a public download today. Current X API is pay-per-use:
  ~$0.005/post read (100K posts ≈ $500 before user lookups), no free
  tier for new developers, geo fields sparse. Legal route exists but
  costs money and yields noisy location.
  https://journals.plos.org/plosone/article?id=10.1371/journal.pone.0112074
- **Reddit:** Pushshift public access ended 2023 (moderator-only).
  Official API requires approval/OAuth; commercial and AI-training use
  restricted; scraping against terms is actively litigated. Spanish
  subreddits exist per country/city, but location is self-selected
  community, not verified residence. Not a starting source.
- **YouTube comments:** official Data API only; developer policies
  prohibit scraping and harvesting user-identifying data, storage is
  time-limited (30-day refresh/delete rules), quota ~10K units/day.
  Comments on Cuenca/Ecuador channels could give informal local text,
  but commenter location is unknown. Later, carefully, via API.
  https://developers.google.com/youtube/terms/developer-policies
- **Dialect datasets:** VarDial/PAN shared tasks (Spanish varieties:
  AR, CL, CO, MX, PE, ES, VE — no Ecuador), ADoBo (anglicisms in
  European Spanish press; not dialect geography), HurtLex (offensive
  lexicon, ~5,006 Spanish terms, CC BY-NC-SA — useful for CULTURAL
  RISK, no regional marks), DIACU is Church Slavonic, not Spanish.
  None gives Ecuador city samples.
  https://adobo-task.github.io/ · https://aclanthology.org/2018.clicit-1.11.pdf

### Lexicons / dictionaries
Covered in shortlist #3. Add: Academia Ecuatoriana's own corrections
file on Ec. diatopic marking — proof the marks need local checking:
https://www.academiaecuatorianadelalengua.org/fichero-de-correcciones-precisiones-y-adendas-a-la-marcacion-diatopica-de-ecuatorianismos-en-los-repertorios-academicos/

---

## Legal / ethical limits (design rules)
- Public and aggregate only. No private messages, no scraping private
  users, no harvesting personal information (Common Crawl terms,
  YouTube policies, and Reddit terms all prohibit versions of this).
- "Downloadable" ≠ "licensed." OSCAR/CEREAL/mC4/CulturaX license their
  packaging/annotations, not the underlying text. Safe use: aggregate
  statistics, frequencies, short cited examples. Unsafe: republishing
  raw corpora or building a product that serves the text back.
- Platform TOS bind even when data is visible: X (paid API), Reddit
  (approval, no AI training without permission), YouTube (API only,
  no scraping, storage limits).
- Frequency is evidence, not a norm. Web/social samples skew young,
  urban, informal, literate. A common form can still be wrong for a
  formal customer; a rare form can be the identity-bearing local one.
- Location signals are noisy: ccTLD ≠ author residence, classifier
  country labels err, geotags are rare and self-selected. Every entry
  needs a confidence level and a traceable source.
- Credit communities. If local people's words build the database,
  contributors/reviewers are named (with permission) and conflicts are
  kept with context, per SOURCES-DESIGN.md.

## What does not exist (honest gaps)
- No public 100K-sample Cuenca corpus. No city-level Ecuador raw text
  at scale. PRESEEA covers Quito only, at interview scale.
- No corpus with neighborhood-level Spanish metadata.
- No bulk-download license for DAE/ASALE/CORPES/PRESEEA full text.
- No free, legal, geolocated social-media firehose anymore.

## Recommended sequence for the Ecuador pilot
1. CEREAL Ecuador: inspect README/preview, then sample the ccTLD
   subset; extract candidate Ecuadorian forms by frequency contrast
   vs Spain/Mexico slices.
2. Validate candidates against DAE/ASALE marks and CORPES country
   frequencies; spot-check spoken use in PRESEEA Quito.
3. Publish entries with source + confidence in our schema; grow the
   30-case eval from real Ecuadorian failures.
4. Later, with traction: legally collect Cuenca-local samples (.ec
   local media with permission/robots respect, official APIs,
   community contributions with consent) and add local reviewers.
