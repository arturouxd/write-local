# Write Local

**AI writing that sounds like home, not like a translation.**

Global mission, local proof: conserve cultural lingo at country, region, and neighborhood level, instead of flattening languages into platform boxes. First collection: Spanish, Ecuador first (Suena a Casa).

A checker for customer-facing Spanish. Built Dec 2026.

**The problem.** AI writes grammatically correct Spanish with the wrong
social judgment: informal *tú* to a formal client, Spain words (*vale,
ordenador, coger*) to Latin American customers, *tú* where the country
says *vos*. Grammar checks pass. Trust still breaks.

**What this is.**
- `checker.py` — a small rule-based checker. Give it a draft, the audience
  country, and formal/informal. It flags register, regional, and Spanglish
  problems and explains each one. It does not rewrite; a human decides.
- `SKILL.md` — the same judgment packaged as a Claude Skill, so Claude
  reviews Spanish drafts the same way every time, for a whole team.
- `evals/` — a 30-case evaluation set drawn from real failure types, with
  a runnable scorer (`run_eval.py`). Cases are synthetic, based on failure
  types — no confidential text.
- `RUBRIC.md` — how a native speaker scores raw Claude vs Claude with
  this skill, so the before/after number is honest.
- `data/` — the Ecuador pilot: 50 seed entries plus 24 candidates found
  in public local media (crónica roja headlines, public local posts,
  local radio). All draft; the 12 highest-priority entries (5 cultural-risk
  warnings, 7 medium-confidence) were reviewed by a native Ecuadorian
  speaker on 2026-12-14. Local forms are marked **CONSERVED** — keep
  them, do not correct them away. See `SOURCES-DESIGN.md`: the
  Diccionario académico de ecuatorianismos is descriptive, not
  prescriptive — it documents how Ecuadorians actually speak.
- `VISION.md` — where this goes: conserve cultural lingo at country,
  region, and neighborhood level, not Spain-vs-Latin-America boxes.

**Run it.**
```bash
python3 checker.py --country MX --register formal --text "Hola, ¿tienes un minuto? Vale, te llamo luego."
python3 checker.py --country EC --register informal --text "Ya llegué, ñaña. ¿Me das una yapa, veci?"
python3 evals/run_eval.py
```

**Honest limits.** v1 rules catch known failure types, not everything.
The eval measures the checker against its own case set; the rubric
measures Claude with/without the skill, scored by a native speaker.
Measured 2026-12-13, scored by a native speaker on the 30 cases:
raw Claude 53/60, Claude with this skill 58/60. One run, synthetic cases,
rubric designed by the scorer — see evals/results-2026-12-13.md for
misses and limits. The Ecuador entries are draft: DAE full-entry and
CORPES XXI frequency checks are the next validation step, and local-media
candidates show existence, not frequency.

## Classification
PASS · STYLE (low) · LOCALE (medium) · REGISTER (high) · CULTURAL RISK
(critical). Principle: correct Spanish ≠ locally natural Spanish ≠
socially appropriate Spanish. Judge all three independently.
