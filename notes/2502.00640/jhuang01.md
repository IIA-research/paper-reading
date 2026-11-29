---
name: "jhuang"
---

**Task and motivation.** Users collaborate with an assistant on writing, coding, and mathematics. A polished current response can still create a difficult conversation. In the paper's tokenization example, the base model assumes that text should be lowercased and stopwords removed. The user later corrects these assumptions, but the final code remains wrong because it removes stopwords. Clarifying preprocessing requirements initially could avoid that rework.

The authors score a response through what happens afterward. Immediate helpfulness may favor a complete-looking program, while immediate code correctness gives a clarification question nothing to demonstrate. Both can overlook the benefit of asking.

**Components.** The trainable assistant is based on Llama-3.1-8B-Instruct. GPT-4o-mini simulates a user with a task goal. Task evaluators assess the final artifact, and an LLM judge scores interactivity; the reported evaluation uses Claude-3.5-Sonnet. GPT-4o generates assistant candidates for offline data, while the current trainable model participates in online continuation sampling. [Sections 3–4](https://arxiv.org/pdf/2502.00640v3#page=3)

**Scoring a candidate.** Fix a reply such as asking whether stopwords should be retained. Let the simulated user respond and the assistant continue, looking forward for up to two turns. Sample three future conversations for that same candidate, score each conversation, and average them. This is the candidate's Multiturn-aware Reward, or MR. The three samples are possible futures for one reply, rather than three candidate questions. All tasks use window size w = 2 and three MR samples.

**Conversation scoring.** Add three terms. First, extract and evaluate the final solution: BLEU against a reference article for writing, test results for coding, and final-answer correctness for mathematics. Second, penalize conversational token count by −min(λ × token count, 1), capped at a one-point penalty. Third, add an LLM-judged interactivity score between zero and one. The token penalty coefficient is 10⁻⁴ for writing and 5×10⁻⁴ for coding and mathematics, allowing for longer writing artifacts. [Equations 1–4 and Table 6](https://arxiv.org/pdf/2502.00640v3#page=15)

**Why a question can win.** Continue separately from an immediate program that removes stopwords and from a question about retaining them. The first may trigger corrections and repeated revisions; the second may lead quickly to passing code. MR assigns the resulting quality, length, and interaction score back to the current response. Producing less now can therefore earn more reward by helping finish sooner.

**Training.** SFT imitates conversations assembled from high-scoring responses. Offline DPO compares higher- and lower-scoring replies at the same state. To advance data collection, the procedure appends the first continuation turn from the selected branch and then generates candidates for the next position. PPO subsequently starts from the SFT checkpoint; online DPO starts from the offline DPO checkpoint. Online training recomputes MR using the evolving model.

All variants use LoRA with rank 32, alpha 16, and dropout 0.1. For SFT / offline DPO / online DPO / PPO, learning rates are 10⁻⁵ / 5×10⁻⁶ / 5×10⁻⁶ / 2×10⁻⁶, batch sizes 64 / 64 / 32 / 64, and epochs 3 / 8 / 1 / 5. Deployment uses the trained assistant directly, without requiring three simulated futures for every reply. [Section 4 and Appendix B](https://arxiv.org/pdf/2502.00640v3#page=15)

**Data and comparisons.** MediumDocEdit-Chat, BigCodeBench-Chat, and MATH-Chat each have 500 synthetic offline training conversations. Evaluation uses 100 Medium articles, 600 coding problems, and 200 level-5 MATH problems. Baselines are the base model and its proactively prompted version. Reward ablations compare immediate helpfulness, immediate task reward, immediate task-plus-experience reward, and MR with one to three forward turns. [Sections 4–5 and Table 5](https://arxiv.org/pdf/2502.00640v3#page=4)

**Results.** On MATH-Chat, online DPO reaches 16.5% accuracy versus 12.5% for proactive prompting, while mean assistant output falls from 2.90k to 2.37k tokens. In a 201-person writing study requiring at least eight turns, document ratings rise from the base model's 8.16 to 8.50 out of 10, and mean interaction time falls from 1,237 to 1,108 seconds. Two forward turns offer a useful quality–cost balance in the reported experiments.

The estimated future remains dependent on the simulator and scoring rules. Cooperative simulated users, writing scores based on lexical overlap, or judges favoring extra conversation can all shape the learned behavior. The contribution is to train current responses from later outcomes, estimated within a finite simulation window. [Table 1 and Figures 4, 7](https://arxiv.org/pdf/2502.00640v3#page=6)
