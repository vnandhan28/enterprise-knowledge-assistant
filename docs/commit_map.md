# Commit map

On 2026-12-24, before the first push, the commit history was rewritten to change the author email and remove
attribution lines. Files, dates and titles did not change, but every commit ID did.

Results files made before then keep the old ID in `git_commit`. Use this table to find the matching commit.

| Old ID | New ID | Title |
|---|---|---|
| `f1b90276346f6256539450584c4c013058ddecc8` | `706f9d6ce10470dc701549d05cb4dbff4316135f` | Set up project structure, settings and pinned packages |
| `ce1cd47c5a4d0f70025d0e8dfd457f63c992917e` | `83042c6c0afce922aa7d10b998bfed184002b752` | Finish step 0: record local model check and add handover notes |
| `ea601717747a1bffec850fa528af6332443dab0d` | `866a0a32bf61d12351f3cd409164e8719ca16799` | Update plan: run steps in order, add stop points, choose free API in step 4 |
| `fe5388b894c2661a9e91ab08ac515b01687707ca` | `152ec00cc54d5b5f0b81b4445c61f99f6814bb95` | Add 81 fictional company documents, a checker and tests |
| `eaf616cedfc20581461bba6070c540010a41d83d` | `cb819117a2127a7bfdf5831e9c0d8376b48cd4c1` | Add basic RAG: ingest, search and answers with checked sources |
| `4605a83f03170c92da911a42ca3a43acde606867` | `e0228325420421165c19f8e5c3037553bdf42d1b` | Add API with demo login, web page, question log and start script |
| `5aa8c59b59da693483bd50321f2153eb4045150d` | `699a8ee115ec662229f142d3107162dea19e61f5` | Draft 100 evaluation questions for review |
| `7b3722cf80ffd8bc67fecdb8aa66ff06322ca91e` | `ee6ce36a582771b08915d419c7e234b3352f4c61` | Fix evaluation questions after review and extend the checker |
| `ad9a809452f29a22939dbbc619f782172eecde7b` | `5f950fd04c943dbe3d483c1b9b961e5bc2168f7a` | Mark all 100 evaluation questions as approved by the user |
| `59e03cc62f0af77ec55b15cd8a38433fc7c92e46` | `abe1f723421ee677f9cf28e64caea162b61dba4b` | Add scoring rules: whole matches, answer given, no restricted text to the judge |
| `b527432a76ca1d6cda8d55ee2c6d2013b84724ef` | `37cc409627bbfb73da1ceb166e43f40b7d736682` | Choose Groq's free tier for the bigger model and the judge |
| `91ad6d41f3208d39c5d88c302375ae10034122de` | `9e73884a93afbf4571daa9cbd22a71e1a9177ff0` | Add the eval runner and the outside judge |
| `c7fe2873d7ecbb332be6741abf745d81dd69b79f` | `26d1ef0e041d4b4a3ce4b4bd8c85f5e7411bbc93` | Keep the laptop awake during evals and stop cleanly without a connection |
| `2297eb757c65681eb67e4b3bf1bcc0e262f7e68d` | `5bc66b074c5b97cdd0f2247212717f574ae1fc4a` | Show why the judge stopped, and retry once when no waiting time is given |
| `6a92277b52f751558cec97f09fe0332187b81d5c` | `6b4a7fc3a693c5df06eb00d47aa6353aa4b1b44d` | Add the small model comparison and fit the judge to its output limit |
| `4f73a33285044f00e8131a9e3a56db8dab08a6e2` | `8f73264b07a2dff7437a4f516586b9fa324e7253` | Update handover: version 1 and small model test |
| `c50f33976235e9e67aef8885d64e96a087e40cc1` | `3b42cc765824a7303c09f5f62dae51cab8c5ad65` | Save version 1 answers and the first 11 judge verdicts, pause for today |
