# Reels / Living-Video Pipeline (Arturo, 2026-12-15)

Database gets big before advertisers. Living layer automation.

## Flow
1. Weekly search per place: "vocabulario típico {city}", "cómo hablamos en {city}",
   local creators, radio, crónica roja. Public videos only.
2. Register source: url, platform, creator, place, date, kind
   (vocabulario-tipico = teaching slang, natural-use = real speech, weighs more).
3. Transcribe public video. Count words. Raw transcript discarded.
   Aggregate evidence only: word, videos, creators, place, count, kind.
   Credit creator/platform/date/place. Never republish creators' scripts.
4. Cross-reference database: known word gets living evidence;
   unknown frequent word becomes new candidate for reviewer batches.
5. Quorum: 3+ independent videos, 2+ creators, same place = confirmed living use.
   1-2 videos = candidate waits. Derogatory/conflict = human exception, never auto.
6. Reviewer confirm + reference dictionary + living quorum = approved entry, credited.

## Tool
tools/reels_pipeline.py videos.jsonl
Input one public video per line with transcript. Output confirmed_living,
candidates, new_candidates. Tested 2026-12-15: veci/pana confirmed at 3 videos.

## Seed sources (Arturo)
- Instagram reel DfZwikOvzYs, Cuenca vocabulario típico
- Facebook watch 1690466009345929
- TikTok @sebasshotss 7341638042035178757
In data/sources-registry.json. Transcription next weekly run / manual share.

## Frequency + finder criteria (Arturo agreed 2026-12-15)
Weekly is enough for language; daily only burst for new place launch / viral moment / deadline.
Finder criteria: place words in title/caption/hashtags; creator from place;
kind vocabulario-tipico vs natural-use (natural weighs more); public + recent (prefer <2y);
independent creators not reposts; local comments as extra evidence;
reject private/personal-data/derogatory-targeting/copied/AI-fake-slang.
Each video registered with why it passed, auditable.

Music videos (2026-12-17): type `living-music-video` in the same living layer.
Aggregate candidate words only; never copy/store/republish lyrics. Artist must be
from the place, city evidence + genre/year/register recorded, covers/reposts of
one song count once, performance weighs less than natural conversation.
