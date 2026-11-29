---
name: "Han Bao"
---

This paper is not about agents but about single-turn reasoning problems: when a problem is missing a condition, how should the model respond?

Reasoning models are currently trained with RL on problems whose conditions are all present, so when a model meets a problem with a missing condition, it often makes up a number and keeps computing. The authors argue that the best response in this case is not always to refuse; it depends on the situation. The model might ask for the missing condition, give an answer that depends on the unknown quantity, or abstain when it cannot offer anything more useful.

### Five response types and a graded reward

The paper sorts model responses into five types, ranked from best to worst, with these rewards:

1. Ask proactively: 1.0
2. Answer conditionally: 0.6
3. Abstain: 0.3
4. State an assumption explicitly: −0.3
5. Silently make something up: −1.0

This graded reward forms the method, ACA-RL, trained with PPO; the scores come from an LLM-as-a-Judge.

### Building the data

Both the training and evaluation data are built by the authors, starting from DeepScaleR. Each problem goes through five steps:

1. Split the problem: break a complete problem into background, conditions and question.
2. Draw the reasoning graph.
3. Change one key condition.
4. Rewrite.
5. Review.

The training set has 120,000 items; the test set, MPB, has 274, which were additionally checked by three experts.
