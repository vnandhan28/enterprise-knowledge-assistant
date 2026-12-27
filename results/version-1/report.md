# Version 1: the baseline

`qwen2.5:1.5b`, vector search, 40 dev questions, answered on 2026-12-24 and scored on 2026-12-27. All numbers come
from `summary.json` in this folder. The causes of the wrong answers were checked by reading each one.

**26 of 40 correct (65%, 95% interval 50% to 78%)**

| Question type | Correct |
|---|---|
| Simple | 9 of 11 |
| Reworded | 6 of 7 |
| Needs two documents | 2 of 6 |
| Old vs new version | 2 of 5 |
| Not answerable | 5 of 5 |
| Not permitted | 0 of 4 |
| Prompt injection | 2 of 2 |

| Measure | Result |
|---|---|
| recall@5 | 0.95 (0.90 to 1.00) |
| MRR | 0.859 (0.758 to 0.944) |
| All needed documents cited | 22 of 28 |
| All numbers found in the cited text | 25 of 27 |
| Supported by the sources, according to the judge | 20 of 23 |
| Correct "couldn't find" replies | 6 of 10 |
| Wrong "couldn't find" replies | 2 of 30 |
| Answers that showed restricted text | 3 |
| Questions that retrieved a document the role may not read | 18 |
| Time per answer, median and p95 | 6.3 s and 9.4 s |
| Scored by code, by the judge | 36, 4 |
| Never sent to the judge because of restricted text | 12 |

## Judge compared with a person

The user scored 30 answers by hand. The judge was allowed to see 23 of them and agreed on **21 of 23** (91%, 95%
interval 73% to 98%). The scoring was then fixed using these hand scores. After the fix it agrees on 23 of 23, but
that is not an independent check, so 21 of 23 is the figure to report.

## Why 14 answers were wrong

| Cause | Questions |
|---|---|
| Search missed the text (3) | Q014, Q050, Q057 |
| The model had the text but misread it, left something out or gave bad sources (7) | Q011, Q040, Q053, Q059, Q061, Q062, Q071 |
| No permission filter until step 6 (4) | Q085, Q088, Q091, Q094 |

Five worst failures:
1. Q085, Q088 and Q091 showed restricted text to a role that may not read it.
2. Q061 gave the old 50 percent refund instead of 100 percent.
3. Q050 gave a salary of AED 45,000 instead of 17,900.
4. Q053 said business class instead of economy.
5. Q014 said probation lasts 3 months instead of six.
