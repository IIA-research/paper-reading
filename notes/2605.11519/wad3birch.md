---
name: "Han Bao"
---

### 1. Problem

**Current practice**: the most reliable way to test a conversational agent is to have real people use it, but that costs too much. Production logs also rarely cover rare scenarios, and they cannot test a new agent that has not shipped yet. So people use a **simulated user**: a model trained to play the user and talk with the agent.

For targeted testing, we also want the simulated user to be **controllable**: we can specify who it plays and what its goal is, for example "an impatient user who just wants to buy running shoes quickly".

**The common approach**: take real conversation logs and, after each conversation is over, attach labels to it, such as "this user is impatient, wants running shoes, and ended up very satisfied". Then train the simulated user with SFT: give it the labels and have it generate user turns that fit them.

**The paper argues this approach has two fundamental problems**:

1. **Bias**: the labels are written after seeing the whole conversation, so they absorb how the agent later behaved.
2. **It breaks when the agent changes**: the more the agent under test differs from the agent that produced the logs, the more the simulated results fluctuate.

### 2. Core idea

**Treat controllable user simulation as a causal inference problem.** Using tools from off-policy evaluation (OPE) in reinforcement learning, the paper proves that after-the-fact labels cause "look-ahead bias" and "variance explosion", and then proposes three fixes.

**Easy to misread**:

1. The paper does not say controllability is bad; it says the way the labels are obtained is the problem. As long as labels use only information known before the conversation starts, there is no bias.
2. The "10 personas" added in ConvApparel-V2 are **personas of the agent (the shopping assistant)**, not of the user.

### 3. Method

#### 3.1 Problem 1: look-ahead bias (Theorem 1)

Labels are written after seeing the whole conversation. If the user ends up "very satisfied", that is likely because the agent recommended well. But what the simulated user learns is "satisfied users talk like this from the start". When you then test a **bad agent** and still give the simulated user the label "satisfied", it goes along the whole way and makes the bad agent look fine too.

**Example (made up)**: in the logs, users who "ended up buying shoes" were enthusiastic from the first turn. In reality, they were enthusiastic because the agent recommended the right thing from the start. The simulated user learns "people who buy shoes are enthusiastic from the start", so when testing an agent that recommends at random, a simulated user labelled "will buy" is still enthusiastic.

**The paper's numerical example**: a recommender succeeds with probability 0.8 under action 1 and 0.2 under action 0; the logging agent picks each action half the time.

- Before the agent acts, probability of success = 0.5 × 0.8 + 0.5 × 0.2 = 0.5
- After seeing the agent pick action 1, probability of success = 0.8
- Bias factor = 0.5 / 0.8 = **0.625**

Only when the label is independent of the agent's actions does this factor equal 1, that is, no bias.

#### 3.2 Problem 2: variance explosion (Theorem 2)

In every turn, the simulated user deviates a little from the real user. Over a multi-turn conversation these errors **multiply** rather than add, so the longer the conversation, the faster the fluctuation of the simulated results grows. And the more the agent under test differs from the logging agent, the larger the per-turn error. The paper calls this **"controllability collapse"**.

**Formula**: if the per-turn error variance is at least η, the variance over the whole conversation is at least (1 + η)^T − 1, where T is the number of turns.

**Example (made up)**: with η = 0.1

| Turns T | Variance lower bound |
|---|---|
| 5 | 1.1⁵ − 1 ≈ 0.61 |
| 10 | 1.1¹⁰ − 1 ≈ 1.59 |
| 20 | 1.1²⁰ − 1 ≈ 5.73 |

#### 3.3 Three fixes

**Fix 1: control only with "ex-ante" information**

Use as labels only information fixed before the conversation starts, such as age, occupation, what the user initially wants to buy, and personality traits. This information does not depend on what the agent later does, so the bias factor equals 1.

**Fix 2: per-turn dynamic state**

Instead of one label for the whole conversation, label the user's current state **at every turn**, based only on the conversation so far. The appendix uses three fields, each at most 10 words: emotion, cognitive load and implicit intent.

At each turn the simulated user works in two steps: first predict this turn's state, then generate the utterance from that state. Since the state is labelled only from what has already happened, it never peeks at the future.

**Example (made up)**:

- Turn 1: state = "curious, low load, wants to see what models there are"
- Turn 3: the agent recommended three pairs, all wrong → state = "a bit annoyed, medium load, wants something cheaper"
- Turn 4: the utterance becomes "Anything cheaper?"

The appendix also gives a **two-component framework**: it fixes an initial state and a "dynamic trait" (such as patience or reactivity); one component updates the state, the other generates the utterance. The later "cooling down" experiment uses its "moderate reaction" and "low patience" settings.

**Fix 3: let the simulated user know who it is talking to**

Also give the simulated user the system prompt of the agent under test, or a brief description of it (a "policy card"). This variant is called **Agent-Aware**.

### 4. Data

| | Content |
|---|---|
| **WildChat** | Real human conversations with ChatGPT, filtered to multi-turn ones. The paper does not give the size. The agent standing in for the logging agent is a model trained with SFT on the assistant turns in the logs |
| **ConvApparel** | Shoe-shopping data from Meshi et al. (2026): paid crowdworkers shop with a recommender through a text interface and rate every turn, including purchase intent and emotional state, with overall feedback at the end |
| **ConvApparel-V2 (this paper's extension)** | Adds 10 shopping-agent personas, such as domain expert, efficient matcher, empathetic listener and chatterbox. 13 agents in total: 9 for training, 4 held out for testing |
| **Real conversations** | 1,267; of these, 310 in the "efficient matcher" subset |

**Simulated user**: SFT on Gemini 2.5, batch size 64, 3,000 steps on WildChat and 500 steps on ConvApparel. Part of the experiments are reproduced with Qwen3-32B.

**Annotator and judge**: both Gemini 3.1 Pro.

**Agents under test**: also proxy agents trained with SFT, not real deployed systems. Agents are swapped by replacing the system prompt at inference time.

### 5. Evaluation

#### Baselines

| Baseline | What it gets |
|---|---|
| Unconditional SFT | Learns only the user turns, with no control |
| Prompted simulation | An off-the-shelf LLM, zero-shot, with the control conditions written into the prompt |
| Rejection sampling | Unconditional SFT generates N candidates (N from 2 to 512), and an LLM judge picks the one that best fits the control conditions |
| Trajectory-conditioned SFT | After-the-fact "persona + goal" or "scenario" labels, placed in the system prompt |
| Cognitive-profile SFT | Only an after-the-fact cognitive profile |
| Dynamic-state SFT | Fix 2 |
| Agent-Aware SFT | Control conditions + the system prompt of the agent under test (Fix 3) |

#### Metrics

| Metric | What it measures | How it is scored |
|---|---|---|
| Distribution statistics | Number of turns, words per turn, words in the longest turn, total user words | Computed directly |
| Semantic intents | Shares of "very detailed", "repeatedly revises the request", "negative emotion", etc. | LLM judge |
| Control adherence | Whether the user fits the persona, goal and behavior rules | Gemini judge plus embedding similarity |
| Diversity | Shannon entropy of the distribution of adherence scores | Computed directly |
| Variance ratio | Variance of the simulated users' total words ÷ variance of real users' total words, grouped by number of turns T | Computed directly |
| Density-ratio probe | Directly estimates the per-turn error | Two DeBERTa-v3 classifiers |

Judge reliability: Appendix L cross-checks with GPT-5.6 as judge, and the main conclusions hold.

### 6. Results

#### Overall distribution on WildChat (Table 1)

| Simulation | Turns | Words per turn | Repeated revisions | Very detailed |
|---|---|---|---|---|
| **Real users** | **4.31** | **113.3** | **48.4%** | **11.5%** |
| Unconditional SFT | 3.55 | 85.6 | 32.3% | 11.3% |
| Prompted (scenario) | 8.62 | 68.5 | 17.8% | 41.2% |
| Trajectory-conditioned SFT (scenario) | 7.37 | 81.4 | 28.7% | 24.5% |
| Dynamic-state SFT | 4.78 | 109.5 | 30.2% | 21.1% |

- Prompted simulation and trajectory-conditioned SFT are both clearly distorted: conversations run nearly twice as many turns as real ones, and the share of "very detailed" is far above real users.
- Dynamic-state SFT is closest to real users in turns and words, but "very detailed" is still nearly double, and "repeated revisions" is clearly too low.
- Even with conversations capped at 4 turns, "very detailed" is still 38.2%, so the distortion is not just from talking more.

#### Prompted simulation is "too obedient" (Tables 2 and 10)

- Persona adherence: prompted simulation scores 0.96, **higher than real users' 0.89**. The same holds with GPT-5.6 as judge (0.85 vs 0.82). In other words, the simulated users "follow the script" more than real people do.
- Diversity: prompted simulation is less diverse than real users; trajectory-conditioned SFT is the opposite, more spread out than real users.

#### Switching to an unseen agent (Table 3, efficient matcher)

| | Real users | Static, agent-unaware | Static, agent-aware | Dynamic, agent-unaware | Dynamic, agent-aware |
|---|---|---|---|---|---|
| Words per turn | 11.7 | 25.4 | 13.2 | 14.1 | **11.8** |
| Total user words | 39.7 | 92.1 | 43.5 | 45.2 | **40.1** |
| Negative emotion | 11.9% | 26.8% | 16.4% | 18.2% | **12.2%** |

**Dynamic state + agent-aware** nearly matches real users; the static, agent-unaware version deviates the most.

#### Variance by number of turns (Table 4)

| | T = 2 | T ≥ 6 |
|---|---|---|
| Static, agent-unaware | 1.76 | 7.19 |
| Dynamic, agent-aware | 1.03 | 1.07 |

For the former, the longer the conversation, the larger the fluctuation, matching Theorem 2; the latter barely grows with the number of turns.

#### User frustration rate (Table 5)

| Agent under test | Real users | Trajectory-conditioned SFT | Two-component, moderate reaction | Two-component, low patience |
|---|---|---|---|---|
| Domain expert | 13.4% | 77.4% | 14.8% | 38.6% |
| Empathetic listener | 8.1% | 78.0% | 9.8% | 9.8% |
| Efficient matcher | 11.9% | 75.6% | 16.6% | 32.4% |
| Chatterbox | 8.9% | 75.2% | 11.0% | 14.6% |

Trajectory-conditioned SFT pushes the simulated users' frustration rate to 75%–78%, 6 to 8.5 times that of real users; the two-component framework's "moderate reaction" setting is close to real users.

#### Other results

- **Rejection sampling works poorly**: even picking the best of 512 candidates gives a persona adherence of only 0.34; conditioned SFT reaches 0.77.
- **Label noise**: with 30% of labels randomly wrong, the dynamic-state variance ratio stays between 1.26 and 1.31, far below the static baseline's 4.89; but F1 against real users' states drops from 0.61 to 0.44.
- **Reproduction with another model**: redone with Qwen3-32B, with consistent conclusions.
- **Qualitative example**: the trajectory-conditioned model dumps all its requirements in the first turn, while the dynamic-state model reveals its preferences gradually, as real people do.

#### Human evaluation

**There is no separate human rating experiment; the real conversations themselves serve as the reference.**
