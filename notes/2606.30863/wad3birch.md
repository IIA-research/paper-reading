---
name: "Han Bao"
---

### 1. Problem

Existing agents usually assume the user's preferences are already formed, and fill gaps in an underspecified task with clarifying questions. The authors argue that non-expert users often lack domain knowledge, have not formed preferences yet, and may not even know which features there are to choose from. So the agent needs to teach, not just ask.

**Example (made up)**: you want to buy a sweater. The agent asks "Merino wool or acrylic?" You cannot answer, because you have no idea how the two differ. Asking again will not help; but if the agent explains in one line, "merino is warmer and pills less, but costs more", you immediately have a preference.

### 2. Core idea

**Treat the user's preferences as something "constructed" step by step during the conversation, not as something already there waiting to be elicited.** Different kinds of preferences need different actions to form.

**Easy to misread**:

1. This paper is not proposing "a better way to ask"; it says that **sometimes the agent should not ask at all**, and should give examples or explanations instead.
2. It only provides a user model and a testbed; it does not propose a new agent method.

### 3. Method: the COPREF user model

#### Preference state

S_t is the set of features on which the user has formed a preference by turn t. It starts sparse and is assumed to only grow. At the end of the conversation, the user judges the agent's report using S_{T+1}.

#### Three kinds of features (SEC)

| Type | How it is unlocked | Example (made up) |
|---|---|---|
| **Search** | Can be answered by simply asking | "Black or white?" |
| **Experience** | Needs examples | Neckline: only after seeing a few does the user know whether they like crew or V-neck |
| **Credence** | Needs a technical explanation | Fabric: a preference forms only once the difference between wool and acrylic is explained |

**How unlocking is decided**: if the agent's message this turn mentions a feature using an action that unlocks that type, the feature enters S_t. Which features are mentioned is decided by gpt-oss-120b parsing the agent's natural-language message. Credence features have an extra condition: they unlock only if the options or range given in the explanation could contain the target value.

**When the user is asked about a feature with no preference yet**: the simulated user is told to defer, for example saying "I don't know yet" or "either is fine", and must not make up details.

#### Which type each feature is for this user

Types are assigned by "surprisal": s = log2(share of the value in the catalog / share of the value in the user's history)

| Condition | Type | Meaning |
|---|---|---|
| s < −1 | Search | The user picks this value more often than the catalog average, so they clearly know what they want |
| −1 ≤ s < 1 | Experience | The user picks this value about as often as the catalog, so there is no clear preference |
| s ≥ 1, or never in the user's history, or missing for over 95% of the catalog | Credence | Rarely chosen or never encountered |

**Example (made up)**: 10% of the clothes in the catalog are black, while 40% of the clothes this user has bought are black. s = log2(0.1 / 0.4) = −2 < −1, so "color = black" is a search feature for them: ask and they know.

#### Initial state

S_1 is the smallest set of search features that makes the target item retrievable: start from features that are always known, such as category, and add one at a time until the target appears in the top 250 results of vector retrieval. In other words, the initial information is "challenging, but not unfair".

### 4. The COSHOP pipeline and data

**An evaluation episode has four steps**:

1. **Conversation**: the agent helps the user form preferences by asking, showing items and explaining features. Limits: 5 turns, 20 questions, 10 items shown, retrieval budget 50. At the end, **state completeness** is computed (the share of target features on which the user has formed a preference).
2. **Research**: the user no longer takes part; the agent retrieves candidate items on its own, with a budget of 250 (possibly the number of retrieved results; the paper is not clear).
3. **Report**: the agent recommends 5 items. **recall@5** is computed (whether the target is among them).
4. **Selection**: the simulated user, not knowing which is the target, picks 1 of the 5 based only on the preferences it has formed, in random order. **Team accuracy** is computed (whether it picked the target). With incomplete preferences, several items look equally good, so the user may pick wrong even when the target is in the report.

**Data**:

| Domain | Items | Features | Users |
|---|---|---|---|
| H&M (clothing) | 37,570 | 77 | 100 |
| MovieLens (movies) | 26,637 | 92 | 100 |
| Goodreads (books) | 39,050 | 102 | 100 |

- Features are filled in with regular expressions and LLMs; for H&M, Qwen3-VL-4B describes the product images.
- Target items come from users' real histories, e.g. the most recent purchase for H&M.
- There is no train / test split; all 100 users per domain are used for evaluation.

**Simulated user**: gpt-oss-120b. Its utterances depend only on the current preference state, and its selection only on the final state and the report. It has errors of its own: question-to-feature mapping accuracy is 74.0%, rising to 91.3% when both sides clearly refer to a feature, and it tends to under-answer; item-feature matching accuracy is 94.0%.

### 5. Evaluation

**Models tested**: gpt-4.1-mini, gpt-5.2, claude-haiku-4.5, claude-sonnet-4.6, gpt-oss-120b. The agent has an item retrieval tool, a scratchpad, a reminder that "user attention is limited", and a summary of SEC theory.

**Baselines**: random and popularity-based recommendation, both with accuracy close to 0.

**Metrics** (defined in this paper; all exact match, no judge needed):

| Metric | What it measures |
|---|---|
| State completeness | At the end of the conversation, the share of the target item's features on which the user has formed a preference |
| recall@5 | Whether the target item is among the agent's 5 recommendations |
| Team accuracy | Whether the user finally picks the target item; bounded above by recall@5 |

### 6. Results

#### Main table (state completeness / recall@5 / team accuracy)

| Model | H&M | MovieLens | Goodreads |
|---|---|---|---|
| gpt-oss-120b | .48 / .32 / .26 | .21 / .24 / .23 | .19 / .10 / .08 |
| claude-haiku-4.5 | .31 / .44 / .33 | .19 / .20 / .15 | .18 / .03 / .01 |
| claude-sonnet-4.6 | .36 / .45 / .37 | .24 / .36 / .35 | .25 / .14 / .11 |
| gpt-4.1-mini | .54 / .49 / .42 | .40 / .48 / .46 | .38 / .21 / .20 |
| gpt-5.2 | .46 / .65 / .56 | .28 / .23 / .21 | .24 / .06 / .06 |

#### Different kinds of users

| User type | Accuracy |
|---|---|
| Fully specified preferences | claude-sonnet-4.6, 94.3% on average |
| Search features only | gpt-5.2, 57.0% |
| COPREF users | gpt-5.2 27.7%, claude-sonnet-4.6 27.6% |

**The closer the user is to a "non-expert", the more every model's performance drops.**

#### Behavior analysis

- **No model offers a technical explanation on its own**, so no credence feature is ever unlocked in conversation, even though the prompt includes SEC theory.
- **Large and small models use opposite strategies**: small models use all 5 turns but rarely retrieve; large models end early and rely on their own retrieval. 37% of gpt-5.2's conversations end after 2 turns; it asks a median of about 9 questions, about 20% of them confirmations.
- **Made-up examples**: claude-haiku-4.5 shows items that do not exist in the catalog in 47% of conversations, gpt-oss-120b in 31%.
- **Going in circles**: restating known information without bringing up new features, most common for gpt-4.1-mini.

#### Interventions

| Intervention | Effect |
|---|---|
| Report lists all item features | Accuracy rises, most for gpt-oss-120b |
| Also give the user complete preferences | Rises further; every model exceeds recall@1 |
| Item descriptions cover all catalog features | gpt-4.1-mini team accuracy on MovieLens .46 → .63 |
| Let the agent see the user's history | Barely helps; gpt-4.1-mini on H&M even drops .42 → .34 |
| Force structured action output | Worse for small models: gpt-oss-120b .19 → .01, gpt-4.1-mini .36 → .06, because they make up column names |
| Looser conversation budget (10 turns, unlimited questions) | Little change |

#### Human study

25 people, sweaters, 10 features:

- No participant had only search features; 56% had search plus one other type, and 44% had all three.
- Examples unlocked 85% of experience features, and explanations unlocked 75% of credence features.
- Which type a feature belongs to differs from person to person.

This only validates the user model's assumptions; **it does not evaluate agents with real people**.
