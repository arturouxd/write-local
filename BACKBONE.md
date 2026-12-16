# Write Local backbone — best source of truth

Collect (3 layers, same time): reference dictionaries/academic, living videos/radio/press (words used only), human reviewers own place.
Cross-reference: one record per word; evidence grows across layers; 3+ videos/2+ creators same place = confirmed living; reviewer agreement same place; disagreement kept as register/age data; cultural risk human exception.
Qualify: candidate -> quorum/agreement confirmed -> database; checker conserved home/foreign away; self-audit + eval + native grade exam; trust counts honest.
Places: EC Cuenca/Quito/Guayaquil, MX, AR Buenos Aires, AU Sydney. Weekly hunt Tuesdays, burst new place/viral/deadline.
Bulletproof loop: tools/connect_loop.py queue->reviewer batches + video->quorum; tools/backbone_audit.py asserts queue = reviewer batches; tools/count_reviews.py reviewer agreement -> trust.json.
Gaps honest: grade exam 6 texts, need 10/place from real localize outputs graded native; AU reviewer/exam only until engine; real reviewer volume is missing input.
Counting rules (v52, simulation-tested): one vote per named reviewer per word/place, latest wins; test submissions excluded; anonymous votes shown but cannot confirm alone; confirmed needs 3+ distinct named yes and yes ahead of no, else contested/candidate; age group kept per word; video confirmation needs one place, split places stay candidate. Test without reviewers: tools/simulate_test.py feeds fake reviewers in memory only, 10 checks, real data untouched.
