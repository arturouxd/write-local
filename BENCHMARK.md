# Benchmark — Cuenca + Mendoza first proof (D6, design + scaffold)

Blind holdout by creator/source-family (tools/benchmark.py): a family is
entirely train or entirely holdout, so derivative copies cannot leak.
Human graders blind-grade the holdout sample (grade exam + tier calls).
Errors split: extraction (missed/wrong sense, place, strand) vs threshold
(right extraction, wrong tier). Also test copy/false-merge and minority
usage not voted away. Pass criteria to freeze before the run: per-tier
accuracy with denominators, abstention rate, cultural-risk misses = 0
tolerance, extraction and threshold reported separately. No pass claimed
yet; production usable stays 0 until a real blind run passes.
