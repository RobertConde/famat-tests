# Pilot: open-model agreement on real Test pages

10 Tests, 50 pages, 248 questions (question count per Test = the most common count across models). Agreement = normalized similarity >= 0.97.

## Per model

| Model | Questions split 1..N as expected | Sec/page (median) | Peak memory GB (max) | Agrees with majority |
|---|---|---|---|---|
| glm-ocr | 10/10 Tests | 10.1 | 3.05 | 214/248 (86%) |
| mineru-2.5-pro | 9/10 Tests | 13.6 | 3.21 | 196/248 (79%) |
| nanonets-ocr2-3b-8bit | 9/10 Tests | 23.1 | 5.64 | 147/248 (59%) |
| olmocr-2-7b-6bit | 9/10 Tests | 41.1 | 8.57 | 225/248 (91%) |
| olmocr-2-7b-8bit | 9/10 Tests | 50.5 | 10.48 | 223/248 (90%) |
| paddleocr-vl-1.5 | 10/10 Tests | 6.7 | 2.72 | 191/248 (77%) |
| qwen3-vl-8b-8bit | 9/10 Tests | 54.8 | 11.05 | 203/248 (82%) |
| qwen3.6-27b-6bit | 10/10 Tests | 99.2 | 25.86 | 205/248 (83%) |
| qwen3.6-35b-a3b-4bit | 10/10 Tests | 9.1 | 22.41 | 216/248 (87%) |

## Pairwise agreement (share of questions)

| | glm-ocr | mineru-2.5-pro | nanonets-ocr2-3b-8bit | olmocr-2-7b-6bit | olmocr-2-7b-8bit | paddleocr-vl-1.5 | qwen3-vl-8b-8bit | qwen3.6-27b-6bit | qwen3.6-35b-a3b-4bit |
|---|---|---|---|---|---|---|---|---|---|
| glm-ocr | — | 70% | 53% | 83% | 82% | 73% | 74% | 75% | 80% |
| mineru-2.5-pro | 70% | — | 61% | 71% | 70% | 64% | 67% | 70% | 79% |
| nanonets-ocr2-3b-8bit | 53% | 61% | — | 56% | 56% | 49% | 48% | 51% | 57% |
| olmocr-2-7b-6bit | 83% | 71% | 56% | — | 98% | 74% | 81% | 79% | 82% |
| olmocr-2-7b-8bit | 82% | 70% | 56% | 98% | — | 73% | 80% | 78% | 81% |
| paddleocr-vl-1.5 | 73% | 64% | 49% | 74% | 73% | — | 71% | 79% | 71% |
| qwen3-vl-8b-8bit | 74% | 67% | 48% | 81% | 80% | 71% | — | 74% | 80% |
| qwen3.6-27b-6bit | 75% | 70% | 51% | 79% | 78% | 79% | 74% | — | 81% |
| qwen3.6-35b-a3b-4bit | 80% | 79% | 57% | 82% | 81% | 71% | 80% | 81% | — |

**All models agree:** 90/248 questions (36%). **Need review (any disagreement):** 158.

**Review models (olmocr-2-7b-6bit, qwen3-vl-8b-8bit) all agree:** 202/248 (81%); they disagree on 46.

## Splitting: qwen3.6-27b-6bit on olmocr-2-7b-6bit's transcript

Numbering = question numbers run 1..N with none missing or repeated. Expected N = the count above. Choice letters = the letters under each question match the letters found in that question of the source transcript (a regex heuristic; it also flags sub-parts and conditions lettered A, B, ...). Sec is wall time: on the Mac Studio, macOS background media analysis (mediaanalysisd) shared the GPU for much of the run, so the slow rows overstate it. 1385 ran in 97 s uncontended and 556 s contended, with identical output.

| Test | N (expected) | Numbering | Answer key length | Choice letters off | Sec | Output tokens | Peak GB |
|---|---|---|---|---|---|---|---|
| 1522 | 30 (30) | ok | no key | Q25 | 1833.0 | 5312 | 26.06 |
| 3239 | 15 (15) | ok | no key | Q9, Q13 | 110.9 | 1553 | 25.02 |
| 6524 | 30 (30) | ok | no key | none | 382.8 | 5555 | 25.82 |
| 2453 | 30 (30) + T1, T2, T3 | ok | no key | none | 1610.3 | 5305 | 25.82 |
| 1385 | 15 (15) | ok | no key | none | 556.4 | 1347 | 24.95 |
| 3380 | 30 (30) | ok | no key | none | 2252.8 | 5231 | 25.82 |
| 5386 | 30 (30) | ok | no key | none | 402.4 | 5792 | 26.18 |
| 9634 | 30 (30) | ok | 30 ok | none | 2164.0 | 7139 | 26.56 |
| 8074 | 30 (30) | ok | no key | Q28 | 2525.1 | 5953 | 25.83 |
| 8073 | 7 (8) ✗ | ✗ missing [6] repeated [] | no key | Q5 | 999.6 | 2290 | 25.82 |
