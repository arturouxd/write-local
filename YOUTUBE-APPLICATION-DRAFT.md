# YouTube third-party AI training — application DRAFT (not submitted)

Status: DRAFT for Arturo approval. Do not submit without his explicit go.
Form: https://forms.gle/ChDKtTxdAFuyW7gg7

## Draft answers

**Company / product:** Write Local (by Arturo Gárate) — AI writing that
sounds like home, not like a translation. https://arturouxd.github.io/write-local/

**What we build:** An evidence-based linguistic knowledge system. We
determine whether language is correct, locally natural, and socially
appropriate for a specific city (pilot: Cuenca, Ecuador and Mendoza,
Argentina), audience, and purpose. Local Spanish is identity to
conserve, not an error to fix.

**What we request:** Participation in YouTube's third-party AI training
program, plus clarification on three points:
1. Authorized content delivery method for videos whose rights holders
   enabled third-party training (permitted = "All") or that carry a
   Creative Commons licence — we will not download audio/video/subtitles
   without an authorized route.
2. Whether processing such content to build a commercial linguistic
   knowledge database (expressions, meaning, register, cultural context,
   with provenance) is permitted, and under what retention limits.
3. Any attribution, reporting, or withdrawal-handling requirements.
   We already recheck trainability every 7 days and stop on withdrawal.

**Current safeguards:** metadata-only discovery via YouTube Data API v3
(existing project `write-local-discovery`, free quota, self-capped
8,000 units/day); per-video trainability screening via
videoTrainability.get; persistent rights registry; no captions, no
comments retention, no downloads; nothing enters production knowledge
without rights + evidence qualification.

**Scale sought:** pilot of ~10 hours authorized conversational material
per city from multiple independent local speakers, then measured growth.
