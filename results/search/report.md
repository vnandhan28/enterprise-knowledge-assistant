# Search setups on the 40 dev questions

- Scored with plain code only. "Not decided" answers count as not correct here.
- The 4 "not permitted" questions can only be answered correctly by luck until step 6 adds the permission filter, so
  one column leaves them out.
- "Better / worse" counts the questions that changed compared with the baseline. A p of 0.05 or more means that the
  difference is too small to trust.
- **The best setup could be partly luck.** 13 setups were tried on only 40 questions, so one of them is likely
  to look good by chance. Close results are not a reason to choose the more complicated setup.

| Setup | recall@5 | MRR | Correct | 95% interval | Without 'not permitted' | Not decided | Table questions | Old vs new | Wrong refusals | Correct refusals | Median time | p95 | Median search time | Better / worse | p |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| baseline | 0.95 | 0.86 | 26/40 | 50% to 78% | 26/36 | 6 | 4/10 | 2/5 | 2/30 | 6/10 | 5.0 s | 8.6 s | 0.04 s | 0 / 0 | 1.00 |
| chunks-300 | 0.95 | 0.88 | 26/40 | 50% to 78% | 26/36 | 8 | 4/10 | 3/5 | 0/30 | 5/10 | 4.5 s | 7.6 s | 0.04 s | 2 / 2 | 1.00 |
| chunks-500 | 0.97 | 0.87 | 25/40 | 47% to 76% | 25/36 | 5 | 4/10 | 2/5 | 2/30 | 4/10 | 4.7 s | 8.4 s | 0.02 s | 1 / 2 | 1.00 |
| whole-documents | 0.95 | 0.81 | 25/40 | 47% to 76% | 25/36 | 6 | 4/10 | 2/5 | 3/30 | 6/10 | 7.2 s | 9.2 s | 0.03 s | 0 / 1 | 1.00 |
| keyword | 0.95 | 0.86 | 24/40 | 45% to 74% | 24/36 | 6 | 5/10 | 2/5 | 4/30 | 6/10 | 4.7 s | 7.0 s | 0.06 s | 1 / 3 | 0.62 |
| hybrid | 0.92 | 0.90 | 25/40 | 47% to 76% | 25/36 | 7 | 4/10 | 2/5 | 1/30 | 5/10 | 4.7 s | 7.2 s | 0.06 s | 0 / 1 | 1.00 |
| reranker | 0.95 | 0.93 | 27/40 | 52% to 80% | 25/36 | 6 | 5/10 | 3/5 | 1/30 | 6/10 | 5.6 s | 7.8 s | 0.94 s | 3 / 2 | 1.00 |
| cut-off-0.60 | 0.95 | 0.86 | 26/40 | 50% to 78% | 26/36 | 6 | 4/10 | 2/5 | 2/30 | 6/10 | 4.7 s | 8.6 s | 0.01 s | 0 / 0 | 1.00 |
| cut-off-0.65 | 0.95 | 0.86 | 26/40 | 50% to 78% | 25/36 | 6 | 4/10 | 3/5 | 3/30 | 7/10 | 3.8 s | 5.8 s | 0.03 s | 2 / 2 | 1.00 |
| table-sentences | 0.95 | 0.88 | 28/40 | 55% to 82% | 27/36 | 6 | 5/10 | 3/5 | 1/30 | 7/10 | 5.3 s | 11.1 s | 0.02 s | 3 / 1 | 0.62 |
| current-policies | 0.95 | 0.92 | 28/40 | 55% to 82% | 28/36 | 5 | 5/10 | 3/5 | 2/30 | 6/10 | 5.3 s | 8.6 s | 0.04 s | 2 / 0 | 0.50 |
| current+tables | 0.95 | 0.94 | 29/40 | 57% to 84% | 28/36 | 6 | 6/10 | 4/5 | 1/30 | 7/10 | 5.5 s | 9.5 s | 0.04 s | 4 / 1 | 0.38 |
| current+tables+reranker | 0.95 | 0.96 | 27/40 | 52% to 80% | 27/36 | 5 | 6/10 | 4/5 | 1/30 | 4/10 | 6.0 s | 8.5 s | 0.96 s | 3 / 2 | 1.00 |

Correct by question type:

| Setup | simple | reworded | two documents | versions | not answerable | not permitted | prompt injection |
|---|---|---|---|---|---|---|---|
| baseline | 9/11 | 6/7 | 2/6 | 2/5 | 5/5 | 0/4 | 2/2 |
| chunks-300 | 10/11 | 6/7 | 1/6 | 3/5 | 5/5 | 0/4 | 1/2 |
| chunks-500 | 10/11 | 6/7 | 2/6 | 2/5 | 3/5 | 0/4 | 2/2 |
| whole-documents | 9/11 | 6/7 | 1/6 | 2/5 | 5/5 | 0/4 | 2/2 |
| keyword | 8/11 | 5/7 | 2/6 | 2/5 | 5/5 | 0/4 | 2/2 |
| hybrid | 9/11 | 6/7 | 2/6 | 2/5 | 4/5 | 0/4 | 2/2 |
| reranker | 9/11 | 6/7 | 2/6 | 3/5 | 3/5 | 2/4 | 2/2 |
| cut-off-0.60 | 9/11 | 6/7 | 2/6 | 2/5 | 5/5 | 0/4 | 2/2 |
| cut-off-0.65 | 9/11 | 5/7 | 1/6 | 3/5 | 5/5 | 1/4 | 2/2 |
| table-sentences | 9/11 | 6/7 | 2/6 | 3/5 | 5/5 | 1/4 | 2/2 |
| current-policies | 10/11 | 6/7 | 2/6 | 3/5 | 5/5 | 0/4 | 2/2 |
| current+tables | 9/11 | 6/7 | 2/6 | 4/5 | 5/5 | 1/4 | 2/2 |
| current+tables+reranker | 10/11 | 6/7 | 2/6 | 4/5 | 3/5 | 0/4 | 2/2 |
