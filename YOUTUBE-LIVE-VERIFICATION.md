# YouTube mission — live verification plan (after Arturo push)
1. Push zip; automation run on push must succeed (Actions).
2. First cycle: state.json youtube_pilot searched=10 (5 Cuenca+5 Mendoza),
   quota_units<=1010, registry grows, errors named. Key only in GitHub Secrets.
3. Next hourly cycles: searched=0 skipped six_hour_batch_gate until +6h.
4. youtube_dashboard counters match registry; learning_eligible=0.
5. Trainability recheck after 7d; downgrade flips status.
6. Owner route: add real manifest entry only with signed consent;
   processed -> observations staged, production_ready=false until gates.
7. Application: Arturo approves draft, submits form himself; record date.
Blockers until YouTube reply: no download/captions/comments, no learning
from YouTube API data, candidates are leads not evidence.
Targets (not guarantees): 1000 candidates, 10h/city authorized.
