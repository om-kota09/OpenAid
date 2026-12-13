# Evaluation results

Produced by `scripts/run_benchmarks.py` on 2026-12-12. Per-query output is in
`data/eval/results/latest/`. The query sets were written by hand for this project and have not
been reviewed by an outside person.

## Ask (retrieval and answers, demo fixture of 24 fictional services)

Recall@5: share of a question's relevant services that appear in the top 5. Abstention: share
of unanswerable questions that correctly got no answer.

| Set | Split | Questions | Recall@5 (answerable) | Outcome accuracy | Abstention (unanswerable) |
|---|---|---|---|---|---|
| assistant_v1 | dev | 20 | 1.000 (16) | 1.000 | 1.000 (4) |
| assistant_v1 | heldout | 20 | 1.000 (16) | 0.900 | 0.500 (4) |
| assistant_v2_heldout | heldout2 | 20 | 1.000 (11) | 0.950 | 0.889 (9) |
| assistant_v3_multilingual | multilingual | 14 | 1.000 (11) | 1.000 | 1.000 (3) |
| assistant_v4_paraphrase_dev | dev4 | 12 | 0.438 (8) | 0.500 | 0.500 (4) |
| assistant_v4_paraphrase_heldout | heldout4 | 22 | 0.778 (15) | 0.864 | 1.000 (7) |

Recall@5 over all 77 answerable questions: **0.898**. Held-out splits only (42 questions): **0.921**.

The multilingual set was written together with the cross-language vocabulary, so it checks
for regressions rather than measuring generalisation.

## Ask with the live model (stored runs)

The same question sets answered by the hosted model the live site uses, run once with
`openaid_api.cli eval-assistant` and stored in `data/eval/results/<run>/`. Each run costs
free-tier quota, so this script reads the stored output instead of running them again.

| Run | Questions | Right outcome | Recall@5 (answerable) | Abstention (unanswerable) |
|---|---|---|---|---|
| `groq-gpt-oss-120b`: live model, before model-written search words (D-033) | 108 | 98 of 108 | 0.898 | 31 of 31 |
| `groq-gpt-oss-120b-search-words`: live model with model-written search words (D-045) | 108 | 105 of 108 | 0.973 | 31 of 31 |
| `groq-gpt-oss-120b-eligibility`: plus the rule for questions about qualifying (D-054) | 108 | 107 of 108 | 0.986 | 31 of 31 |
| `groq-gpt-oss-120b-keep-verified`: plus dropping only unverified sections (D-055) | 108 | 107 of 108 | 0.986 | 31 of 31 |
| `groq-gpt-oss-120b-who-it-serves`: plus answering from who a service says it serves (D-056) | 108 | 106 of 108 | 0.973 | 31 of 31 |
| `groq-gpt-oss-120b-modifier-words`: plus not matching on words like "bill" alone (D-058) | 108 | 108 of 108 | 0.986 | 31 of 31 |

## Directory search (real dataset)

| Set | Split | Queries | Recall@10 | Zero-result rate | Precision@5 (lower bound) |
|---|---|---|---|---|---|
| directory_everyday_v1 | dev | 15 | 0.811 | 0.067 | 0.535 |
| directory_everyday_v1 | heldout | 15 | 0.822 | 0.000 | 0.452 |

Relevance labels were written when the dataset had 27 services, so recall counts only those,
and precision is a lower bound because newer relevant records are unlabelled. The search
vocabulary was extended after the held-out queries were seen (docs/DECISIONS.md D-035).
