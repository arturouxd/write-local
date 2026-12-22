# Sources of truth — design v1 (2026-12-13)

Goal: every rule traceable to a source. Local Spanish conserved, not
corrected away. Start simple (files in GitHub), grow only when needed.

## The layers
1. **Local native reviewers** — named, credited, one or more per region.
   They approve entries for their own place only.
2. **Academies and reference** — RAE, FundéuRAE, national/regional
   academies (e.g. Academia Mexicana de la Lengua).
3. **Regional dictionaries and corpora** — published local lexicons,
   university corpora. Cited, never copied wholesale.
4. **Community contributions** — anyone can propose a word/expression.
   Status stays "draft" until a local reviewer approves it.
5. **Observed failures** — real AI mistakes (like our 30 cases), logged
   with date and context. Synthetic cases labeled synthetic.

## One entry = one local form
```json
{
  "term": "retirar",
  "meaning": "pick up (a parcel, a repaired item)",
  "place": {"country": "EC", "region": null, "city": null, "neighborhood": null},
  "register": "formal+informal",
  "who_uses_it": "general",
  "example": "Su computadora ya está lista para retirar.",
  "contrast": {"term": "recoger", "note": "understood, less locally natural in EC pickup context"},
  "classification_if_mismatched": "STYLE",
  "source": {"type": "native_reviewer", "name": "Arturo Gárate", "date": "2026-12-12"},
  "reviewer": "Arturo Gárate",
  "status": "published",
  "confidence": "high"
}
```
Place is a hierarchy: country → region → city → neighborhood.
An entry can live at any level. A neighborhood word does not become a
country rule.

## Rules of the house
- No source, no rule. Ever.
- A reviewer approves only their own place.
- Conflicts are kept, not deleted: two forms can both be right, with
  context (age, formality, city vs countryside).
- Acceptable ≠ incorrect ≠ preferred stays. STYLE is optional.
- Contributors are credited by name (with permission) or stay anonymous
  by choice. Their words are not extracted silently.
- Every change is versioned (Git history). Anyone can see who changed
  what, when, and why.

## How the tool uses it
- checker.py reads the entries file instead of hard-coded lists.
- SKILL.md tells Claude: cite the source when you flag; if no source
  covers this place, say so — do not guess a regional norm.
- The eval set grows from real entries and real failures, per region.

## Pilot
Start with one country, done well, before twenty done badly.
Candidate: Ecuador (Arturo's home; Sierra / Costa / Amazonía /
Galápagos are genuinely different Spanishes). Arturo decides.

## Update 2026-12-13 — corpus first, reviewers when there is traction
Arturo's concern: local native reviewers are great, but involving people
needs traction first. AI-friendly alternative: large samples of real
writing per location. Example: 100K samples from Cuenca would be a
stronger source of truth than one contributor checking.

Agreed shape — hybrid, in this order:
1. **Corpus evidence (scale).** Public, aggregate writing samples with
   location signals: published corpora (PRESEEA, CORPES XXI), public
   web text (Common Crawl / OSCAR-style), public reviews and comments.
   Never private messages. Aggregate counts, anonymized, terms and
   patterns — not people's identities.
2. **AI extraction.** Compare word/expression frequency in one place vs
   others. A form used 40x more in Cuenca than in Guayaquil is a
   candidate local entry, with numbers attached.
3. **Human validation (judgment).** Native reviewers confirm meaning,
   register, and who actually says it — once there is traction and
   people to involve. Corpus says "people write this"; a local says
   "this is what it means, and when you'd say it."

Honest limits of raw samples:
- Internet writing skews young, urban, informal. It underrepresents
  elders, rural speech, and formal registers.
- Frequency is evidence, not a norm. A common form can still be wrong
  for a formal customer.
- Location signals are noisy. People move; posts are tagged wrong.
- Platform terms and privacy rules bind what can be collected and how.
  Public and aggregate only; no scraping private users.

## Candidate source noted 2026-12-13 — Urban Dictionary (Arturo's idea)
Where it fits: layer 4 (community), slang side. Most useful for
CULTURAL RISK — words that are fine in one place and vulgar, mocking,
or a joke in another — and for youth/internet slang formal
dictionaries miss.

Honest limits:
- User-submitted definitions, ranked by votes. Votes show popularity,
  not truth. Jokes and trolling are common.
- English-first. Spanish entries exist but are sparse and uneven.
- No reliable place metadata. An entry rarely proves where a word is
  actually said, so it cannot support a city or country rule alone.
- Skews young and urban, same bias as raw web samples.
- Terms: API access requires express permission; contributors keep
  ownership of their definitions. Consult and cite individual
  lookups; do not copy definitions wholesale or scrape in bulk.

House rule for it: candidate generation only. Anything found there
enters as "draft" and needs corpus evidence or a local reviewer
before it can become a rule — same as any community contribution.

## Ecuador source stack (Arturo, 2026-12-14)
| Source | Purpose |
|---|---|
| Diccionario académico de ecuatorianismos (DAE) | Primary reference. 10,000+ Ecuadorian words/expressions, regional variations. Descriptive, not prescriptive: documents how Ecuadorians actually speak. |
| Diccionario de americanismos (ASALE) | Distinguishes Ecuadorian terminology from other Latin American countries. |
| CORPES XXI | Verifies how Spanish is actually used, written and spoken. |
| Academia Ecuatoriana de la Lengua — Correcciones y precisiones | Corrects inaccuracies in geographical classification of Ecuadorian vocabulary. |
| Contemporary Ecuadorian media and literature | Natural phrasing, contemporary usage, conversational rhythm, register. |

## Local media sources (Arturo, 2026-12-14)
- **Crónica roja newspapers** — crime/bad-news tabloids. Terrible news,
  but very local slang in headlines and reporting. High value for
  street-level local forms; high skew (crime, sensational register,
  derogatory terms). Use for candidate discovery, never as a norm for
  customer communication.
- **Public reels / Instagram / Facebook local posts** — local pages,
  local updates, community posts. Real contemporary usage, neighborhood
  signals. Public pages only, aggregate patterns, platform terms bind;
  no private users, no personal data.
- **Local radio** — spoken local Spanish, call-ins, ads, news. Register
  and rhythm dictionaries miss. Transcription needed; station/public
  streams only, with permission/terms respected.

All three: candidate discovery layer. Terms found here enter as draft,
with source + date + place, and need validation (dictionary/corpus/
native reviewer) before published. Slang from crónica roja is evidence
people say it — not proof it belongs in a customer message.

Place proof scope (Arturo, 2026-12-22): city is the smallest required scope. Neighborhood fields/signals are optional bonus only with exact evidence, never required or a gate; without exact evidence, neighborhood coverage is insufficient and no claim is made.
