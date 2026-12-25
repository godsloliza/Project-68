Written before any model score was computed.
- Features: the 21 of sandbox/ast/style.py. Logistic regression per language, standardised, clipped at 4 spreads, classes balanced (percent assumes half/half).
- Rosetta: exact duplicates removed; tasks hashed 80% development / 20% test, same split in every language. All choices (C, thresholds, shortest length) from 5-fold task-grouped out-of-fold scores on development only.
- high = smallest threshold with <=1% of development humans at or above it; some = <=5%.
- least_tokens = smallest of 50/100/200/400 such that that length bin and every longer one has development AUC >= 0.80.
- A language is shown only if, for programs >= least_tokens:
  A. Rosetta test: AUC >= 0.80, humans flagged high <= 3%, AI found at high >= 20%.
  B. CoDET-M4 (other problems, other generators; sources weighted equally): AUC >= 0.75, humans flagged high <= 5% pooled AND <= 5% in Codeforces alone, AI found at high >= 20%.
  C. C and C# have no B data: shown only if A holds and Python, C++ and Java all pass B.
- No retuning on test or CoDET-M4 results. Failures are reported and the language shows no number.
2026-12-25T15:19:48Z
