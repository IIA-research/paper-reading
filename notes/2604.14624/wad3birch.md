---
name: "Han Bao"
---

### 1. Problem

**Where things stand**: bug descriptions that users give to coding agents are often incomplete. For example, an issue may only say "the date formatting output is wrong", with no error message and no version. The agent either guesses, wasting compute, or makes the wrong fix.

**What is missing**: the authors argue that earlier clarification work mostly optimizes the clarity of the dialogue itself and coverage at the language level, focusing on a limited set of linguistic ambiguities. For tasks like writing code, the more important questions are: **which kinds of missing information make the task fail, and which of them can the user supply?**

### 2. Core idea

**First use data analysis to find "which kinds of information matter" and "which questions can be answered", then turn these two findings directly into RL rewards and train a small model to ask questions that are both important and answerable.**

**Easy to misread**:

1. Its "relevance" is computed **per information category**: for example, the "error message" category has the highest weight. It does not judge what this particular issue is missing.
2. The reward **does not require actually having the agent fix the code**; it scores purely on properties of the questions themselves.
3. Asking is **single-turn and one-shot**: all questions are asked before coding starts, with no interaction afterwards.

### 3. Method

The whole thing chains three research questions:

> RQ1 find which kinds of information matter → RQ2 find which questions can be answered → RQ3 turn both findings into rewards and train CLARITI

#### RQ1: which kinds of information most affect success

**What the paper does**:

1. Each issue with missing information is represented as a 6-bit 0/1 vector (the six categories are defined by hand); each bit says whether one kind of information is present. The label is whether the agent fixed the bug.
2. Three classifiers are trained: L2 logistic regression, a random forest (100 trees, max depth 5) and gradient boosting (100 estimators, max depth 3).
3. SHAP gives the mean absolute contribution of each bit, averaged over the three models; confidence intervals come from 10,000 bootstrap resamples.

**In plain words**: see "which missing category raises the agent's chance of failure the most".

**Example (made up by me)**:

| Variant | Error | Expected behavior | Implementation details | External reference | Repro steps | Version | Fixed? |
|---|---|---|---|---|---|---|---|
| A | 1 | 1 | 1 | 0 | 1 | 1 | Yes |
| B | 0 | 1 | 1 | 0 | 1 | 1 | No |

If many samples look like A and B, differing only in the "error" bit while the outcome flips from success to failure, the SHAP value for "error" will be high.

**Results**:

| Category | Mean SHAP value |
|---|---|
| Error message | 0.183 |
| Implementation details | 0.098 |
| Version / environment | 0.088 |
| Repro steps | 0.076 |
| Expected behavior | 0.057 |
| External reference | 0.036 |

The classifiers' five-fold cross-validation accuracy is above 0.80, against 0.52 for always guessing the majority class. The authors note that the confidence intervals overlap, so this ranking is only indicative and not statistically robust.

#### RQ2: which questions can be answered

**What the paper does**:

1. GPT-5 and GPT-5 nano play the developer and each generate a set of questions for 500 issues with missing information.
2. GPT-5 acts as judge, looking at both the incomplete version and the full issue, and labels each question as one of three kinds:

| Label | Rule | Example (made up by me) |
|---|---|---|
| Answerable | The information asked for is only in the full issue | "What is the full error stack trace?" |
| Unanswerable | Not in the full issue either | "What are your team's coding conventions?" |
| Redundant | Already in the incomplete version | The issue already says Django 4.2, and it still asks for the version |

3. A method that automatically describes differences between distributions (Zhong et al., 2023) proposes candidate features, which are then compared one by one with the Vargha–Delaney effect size. This finds 60 significant features (p < 0.05), grouped into four strategies (the paper does not say how they were grouped, nor discuss whether they overlap):

| Strategy | Meaning in the paper | Effect size | Supporting features |
|---|---|---|---|
| Evidence-backed | Ask for concrete material the user can share directly | 0.111 | 23 |
| Precise target | Ask for exact values, not abstract descriptions | 0.081 | 15 |
| Minimal scope | Ask for the smallest unit of information that locates the problem | 0.072 | 13 |
| User-actionable | Focus on what the user can run or directly observe | 0.093 | 9 |

The paper's example: asking the user to share the stack trace is answerable; asking about the execution order of middleware is not.

**Effect of the number of questions**: going from 1 to 7 questions, task success saturates and the answerable share drops. The paper gives only a figure, no exact numbers.

#### RQ3: training CLARITI

**Training data**: starting from SWE-Gym issues, DeepSeek-V3 goes through four steps: delete part of the information → find the gaps against the full issue → rewrite the gaps as questions → filter out questions that mention entities absent from the incomplete version. This gives 3,000 SFT examples and 1,000 RL examples.

**Model**: Qwen3-8B, first SFT, then GRPO.

**GRPO hyperparameters**: learning rate 5e-6, batch size 4, gradient accumulation 4, 8 samples per problem, temperature 0.9, top-p 0.9, max generation 256 tokens, KL coefficient 0.05. The training judge is Qwen3-32B.

**Four-stage reward**:

| Gate | Formula | How it is judged | Cut-off |
|---|---|---|---|
| 1. Non-redundant | 1 − redundant / total | The judge first tries to answer using only the incomplete version; if it can, the question counts as redundant | < 0.5 |
| 2. Diverse | 1 − similar / total | Compared with the other questions in the group, and with questions from the last two generations | < 0.5 |
| 3. Answerable | answerable / total | The judge answers using the full issue; vague questions count as unanswerable | Not stated |
| 4. Relevant | Mean of the category weights of the questions | Weights come from RQ1 | Not stated |

Final reward = mean of the four gates. Each gate has a cut-off, and a candidate that fails one scores 0 on all later gates. The paper does not make clear whether the failed gate's own score counts in the mean.

**Gate 4 has two sets of weights that conflict**:

- Main text, Table 4: error 0.340, repro 0.143, etc., which look like the SHAP values from Figure 2 after normalization.
- Appendix, Table 11: error 1.0, implementation 0.6, version 0.59, expected behavior 0.58, repro 0.42, external reference 0.23.

The two sets even reverse the order of "expected behavior" and "repro steps". The paper does not say which set was used in training.

### 4. Data

| | Content |
|---|---|
| **Source data** | SWE-bench Verified, 500 issues |
| **Building the categories** | 112 issues that experts rated "underspecified" (score ≥ 2), summarized into 6 kinds of information need |
| **Building incomplete versions** | GPT-5 labels which categories each issue contains, then rewrites it three times, each time randomly deleting 1 to 3 categories, giving 1,500 variants; 50 were checked by hand |
| **Split sizes** | 700 for RQ1, 500 for RQ2, 250 for the final evaluation in RQ3 |
| **Training data** | SWE-Gym, generated with DeepSeek-V3; from different repositories than the evaluation set |
| **Simulated user** | GPT-5, answering with the full issue. The paper states that "answerable" is approximated by the full issue |

**Two things to watch**:

1. **Category frequencies contradict each other**: Table 1 gives error message 65% and expected behavior 33%; Section 4 says expected behavior is missing in 65% of issues and error message in 33%.
2. **My concern**: the 250 final evaluation samples come from the same 1,500 variants as RQ1's 700, and the gate 4 weights are computed from RQ1. The paper does not say whether the two overlap. If they do, the relevance weights were partly "learned" on test data.

### 5. Evaluation

#### Baselines

| Baseline | What it gets |
|---|---|
| No questions | Only the incomplete issue |
| GPT-5 nano / GPT-5 | The same prompt, asking for "a limited number of targeted clarifying questions" with no fixed number; answers also come from the GPT-5 simulated user |
| Full issue | The original issue, as the upper bound |

The coding agent is always OpenHands + Seed-OSS-36B, at most 30 steps, temperature 0.3. Conditions differ only in the questioning module.

**Is it fair**: mostly, since all get the same issues and the same simulated user. But **there is no comparison with other "what to ask" methods**, such as information gain or EVPI. The paper also does not say whether CLARITI uses the same prompt as the baselines.

#### Metrics

| Metric | What it measures | Source | How it is scored |
|---|---|---|---|
| Success rate | Whether the patch passes all of the repository's tests | From SWE-bench | Run the tests, binary |
| Answerable share | How many questions can be answered from the full issue | This paper | GPT-5 judge; the exact formula for the reported number is not given |
| Relevance | Mean weight of the questions' categories | This paper | Same formula as training gate 4; which weight set is used at evaluation is not stated |
| Number of questions | Average questions per issue | This paper | Direct count |

**Judge reliability**: for the "answerable / redundant" labels, the paper reports no agreement with human judgments; the only human check is the 50 hand-checked rewrites.

**One more point (my view)**: the evaluation's "relevance" is the same formula as gate 4 of the training reward. CLARITI was optimized against it, so leading on this metric is to be expected.

### 6. Results

#### Main table

| Method | Success | Answerable | Relevance | Questions |
|---|---|---|---|---|
| No questions | 22.4% | — | — | — |
| GPT-5 nano | 29.6% | .339 | .576 | 5.2 |
| GPT-5 | 35.6% | .369 | .580 | 5.1 |
| **CLARITI (8B)** | **36.8%** | **.373** | **.622** | **3.0** |
| Full issue | 41.6% | — | — | — |

- **Where it wins**: the 8B model matches and slightly beats GPT-5 with 41% fewer questions, reaching about 88% of the upper bound.
- **How big the gap is**: success is only 1.2 points above GPT-5. The paper does no significance test; on 250 samples, 1.2 points is about 3 tasks.
- **Question mix**: 26.4% of CLARITI's questions ask for error information, against 10.2% for GPT-5; 30.2% of GPT-5's ask for repro steps, against 19.6% for CLARITI.

#### Ablations

| Version | Success | Answerable | Relevance | Questions |
|---|---|---|---|---|
| SFT only | 24.2% | .382 | .583 | 1.5 |
| Without gate 3 (answerable) | 24.4% | .341 | .613 | 2.5 |
| Without gate 4 (relevant) | 32.0% | .390 | .596 | 2.2 |
| All four gates | 36.8% | .373 | .622 | 3.0 |

- With SFT only, it asks just 1.5 questions each time, and success is close to asking nothing.
- **Without the "answerable" gate, relevance stays high but success drops to near no-questions**: it asks about important categories, but the user cannot answer, so the questions are wasted.
- During training, the model first learns to avoid redundancy, then diversity, and only last learns answerability and relevance.

### 7. Limitations (stated by the paper)

- Single-turn questioning only; multi-turn interaction is not studied.
- Software engineering only.
- Relies on LLM judges, which may disagree with human judgment.
- "Answerable" uses the full issue to approximate what the user knows.
- The simulated user is GPT-5, not a real person.
- RQ1 has limited samples, and the SHAP confidence intervals overlap.
- Gaps that can only be found by understanding the code deeply are handled poorly.

### 8. Contributions and assessment

#### Contributions claimed by the paper

One for each research question:

1. Shapley analysis quantifying how each kind of information relates to task success.
2. A comparison of the features of answerable and unanswerable questions.
3. Training a model with a four-stage reward grounded in the empirical analysis.
