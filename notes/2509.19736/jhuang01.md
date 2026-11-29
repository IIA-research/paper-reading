---
name: "jhuang"
---

**The task.** One agent learns to interact across eight gyms: eliciting travel preferences, solving lateral-thinking puzzles, discovering functions, handling customer-service tools, recovering hidden intentions, and related tasks. A shared interface offers Action for user communication, Search for retrieval, and Answer for submitting a solution, with each environment exposing applicable operations. Each step returns feedback and an environment reward.

**The design question.** Multi-turn learning must decide both what signal to give the tokens of each turn and how to rank the complete trajectory against other attempts. Exploration, clarification, and execution need not contribute in the same way. UserRL separates turn-level reward shaping from trajectory-level scoring, allowing both to vary within a GRPO training framework. [Sections 3–4](https://arxiv.org/pdf/2509.19736#page=5)

**Starting with a usable interaction policy.** Qwen3-4B and Qwen3-8B first undergo SFT on selected trajectories generated with GPT-4o playing both agent and user. The construction in Appendix B combines 1,000 selected trajectories across the five training environments. RL then starts from tasks and generates fresh interactions. Qwen3-32B is the default fixed user simulator, while the agent is updated.

**Turn-level signals.** Naive uses the environment's immediate reward. Equalized assigns a uniform signal across a trajectory's turns. R2G adds discounted future rewards from the current turn onward. EM maps raw rewards in [0,1] nonlinearly into [0.5,1], retaining signal for low-reward turns. Every agent token within a turn shares its turn signal.

**Trajectory scoring is separate.** Sum adds raw environment rewards. Trajectory-level R2G computes r₁ + γr₂ + γ²r₃ + … with γ = 0.8. Suppose two trajectories each earn a single reward of 1, one at turn three and the other at turn five. Sum scores both as 1; discounted scores are 0.64 and 0.4096. Earlier progress can therefore be preferred even without a separate per-step penalty.

For a group of trajectories from the same task, the paper computes the mean and standard deviation of trajectory scores. Each turn signal is then centered and scaled using those statistics to form token advantages for clipped PPO updates. Equalized/R2G names the combination of uniform turn allocation and discounted trajectory scoring; the two layers serve different purposes. [Sections 4.2–4.4](https://arxiv.org/pdf/2509.19736#page=5)

**What the authors learn from the comparison.** Trajectory scoring has more impact than fine-grained turn differentiation in these environments. Equalized/R2G already performs well. The practical intuition is that reliably preferring effective, faster-progressing conversations can be useful even without accurately assigning credit to every utterance. Using raw immediate rewards directly was prone to collapse.

**Configuration and testing.** Full-parameter SFT runs for three epochs at learning rate 10⁻⁵. RL uses batches of 128 tasks, eight trajectories per task, at most 16 turns, temperature 1.0, learning rate 10⁻⁶, and 15 epochs. KL regularization is removed, with no additional step penalty. At evaluation, the frozen model follows each gym's interaction rules at temperature zero. [Section 5.1 and Appendix B](https://arxiv.org/pdf/2509.19736#page=25)

**Data.** Training uses Travel, Turtle, Function, Tau, and Persuade. Intention, Telepathy, and Search are entirely held out to test transfer across interaction purposes. There are 1,010 test tasks across the eight gyms. Metrics differ by task: choice correctness, task completion, or accumulated rewards. The overall average therefore combines heterogeneous task scores.

**Baselines and results.** The paper compares reward configurations, raw Qwen models, GPT and Gemini references, and ablations of SFT initialization and user simulation. For 8B, overall scores are 0.5652 for Equalized/R2G, 0.5343 for EM/R2G, 0.5539 for R2G/R2G, and 0.5076 for Equalized/Sum. The 4B Equalized/R2G model scores 0.5269 versus 0.2929 for raw 4B; this difference includes both SFT and RL.

UserRL supplies an operational framework for training varied user interactions, but depends on each gym's rewards. Temporal discounting rewards earlier progress without directly estimating whether a particular clarification is better than proceeding without it. That choice is learned indirectly from sampled interactions and their rewards. [Tables 2–3 and Section 5.2](https://arxiv.org/pdf/2509.19736#page=7)
