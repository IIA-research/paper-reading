---
name: "jhuang"
---

**Task and motivation.** The agent must obtain missing requirements through dialogue and then execute the task. In Figure 1, one attempt obtains booking ID IC13 but fails because of an incorrectly formatted tool call. Another asks irrelevant questions and also fails. Final success rewards give both zero. When GRPO compares several attempts at the same task, an all-failure group provides no outcome signal showing that obtaining the ID was useful.

**The task agent itself is trained.** It asks questions, uses tools, and answers. The default user simulator is fixed GPT-4o-mini at temperature 0.7. The environment supplies observations and task rewards. The current policy computes information scores, while a frozen reference policy supplies KL regularization. There is no separate YES/NO clarifier or human annotation of individual question quality. [Sections 4–5](https://raw.githubusercontent.com/mlresearch/v306/main/assets/kong26g/kong26g.pdf#page=4)

**Computing information rewards.** First collect an ordinary interaction and record each action aₜ, its feedback oₜ, and the realized next action aₜ₊₁. Score the same next-action text twice using teacher forcing. In the first context, retain the feedback. In the second, replace only that feedback with No information found. Keep the remaining history and scored action fixed. Subtract the two mean token log probabilities:

> Information reward at t = mean log probability of the next action with feedback − mean log probability of the same action with feedback masked.

If the next action cancels IC13, seeing the ID makes that exact action easier to predict. The difference credits the preceding request that elicited the ID. Valid scoring steps require feedback and a subsequent action; the final turn's information reward is initialized to zero. [Equation 2 and Algorithm 1](https://raw.githubusercontent.com/mlresearch/v306/main/assets/kong26g/kong26g.pdf#page=14)

**The intuition.** Useful feedback should affect what the agent does next. Masking checks whether the observed action depends on that feedback. This can reward a useful step even if execution later fails. However, feedback can also make an incorrect action more predictable, so task outcomes must remain part of training.

**Combining the signals.** Sample five trajectories per task. Normalize their final task scores to obtain outcome advantages. Separately normalize information scores across all valid turns in that group and assign each value to the tokens of the action that elicited the feedback. Combine them as:

> Total advantage = outcome advantage + β × gate × information advantage; gate = sigmoid(−within-group outcome standard deviation / T).

If all five trajectories fail, outcome advantages vanish and the gate equals 0.5, allowing information advantages to drive learning. As outcomes become more distinguishable, the gate decreases. This depends on the current group's scores, rather than a predefined training schedule. A clipped PPO objective and reference-policy KL term update the agent; user and tool tokens are excluded from the policy loss. [Section 4.2](https://raw.githubusercontent.com/mlresearch/v306/main/assets/kong26g/kong26g.pdf#page=5)

**Configuration.** Qwen2.5-7B-Instruct and Qwen3-4B undergo RL without an SFT cold start. For UserGym / ColBench / τ²-bench, batch sizes are 64 / 64 / 32; turn limits are 16 / 10 / 50; learning rates are 3×10⁻⁷ / 3×10⁻⁷ / 10⁻⁶; training lasts 2 / 2 / 10 epochs. Information weights β are 0.5 / 0.3 / 0.1, with gate temperatures 0.5 / 0.5 / 0.05. Scoring requires additional forward passes but no additional environment interaction. Reported training time averages about 1.63 times the corresponding run without this overhead. [Table 4 and compute analysis](https://raw.githubusercontent.com/mlresearch/v306/main/assets/kong26g/kong26g.pdf#page=19)

**Testing and results.** At test time, the trained agent runs normally without feedback masking. UserGym covers eight interaction settings; ColBench tests requirement clarification followed by Python programming; τ²-bench covers retail, airline, and telecom tasks with shared user–agent control. Baselines include UserRL, RAGEN, Search-R1, ReAct, and Reflexion. ColBench distinguishes unit-test pass fraction from complete-task success.

With Qwen3-4B, ColBench task success reaches 43.9%, compared with UserRL's 34.2%. Removing task rewards reduces it to 28.5%; removing the gate gives 37.2%; removing information-score normalization gives 39.5%. The results support using information rewards to supplement outcome rewards: intermediate progress receives feedback while final success keeps training directed toward completing the task. [Table 1](https://raw.githubusercontent.com/mlresearch/v306/main/assets/kong26g/kong26g.pdf#page=6)

