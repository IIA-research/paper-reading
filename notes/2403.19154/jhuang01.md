---
name: "jhuang"
---

**The task.** Users make everyday requests such as book recommendations, interview preparation, or explanations of quantum computing. The appropriate answer depends on their background. Each simulated user has a persona describing experience, interests, and preferences. The assistant sees the task but not the persona, and must elicit relevant information before responding.

**The intuition.** During training, the complete persona is available, so an oracle can first write a suitable personalized answer. The method then asks whether the information elicited by the assistant makes that answer easier to predict. For interview preparation, discovering the intended role and relevant experience should help more than learning an unrelated preference.

**Four roles.** The trainable Questioner is Mistral-7B-Instruct, responsible for questions and final responses. A fixed Mixtral-8×7B-Instruct Roleplayer knows the persona. GPT-4 acts as an Oracle, generating a gold response from the full task and persona. A frozen copy of the initial Questioner, Q_BASE, scores conversations. This scorer remains unchanged across outer training iterations. [Sections 3–5](https://arxiv.org/pdf/2403.19154#page=5)

**Data.** There are 550 everyday tasks: two training splits of 250 and 50 test tasks. GPT-4 generates 110 personas: two training splits of 50 and ten test personas. Pairing corresponding training splits and the test split produces 25,500 task–persona–gold-response triples. Both test tasks and personas are held out.

**One self-training iteration.** For each task–persona pair, the previous Questioner and fixed Roleplayer generate ten conversations. Each has at most three question–answer rounds, with lengths sampled uniformly. The Questioner sees only the task and conversation; the Roleplayer additionally sees the persona. Give each conversation to frozen Q_BASE and score the log probability of the same gold response. Keep the highest-scoring conversation.

Q_BASE is scoring an existing response rather than generating ten new answers. Candidate conversations need not match the gold response word for word. Their value comes from supplying context that supports that response; within a task–persona pair, the reference answer is fixed. [Equation 1 and Algorithm 1](https://arxiv.org/pdf/2403.19154#page=4)

**An actual response is added before fine-tuning.** The previous Questioner generates its own final response from the selected conversation at temperature zero. Append it, then fine-tune afresh from Q_BASE on the selected questions and final response. User replies are masked from the loss. The outer procedure runs three iterations, alternating task and persona splits.

The Oracle's answer is used for selection but not as the main final-response SFT target. It may contain persona facts never elicited in the conversation, so directly imitating it can encourage unsupported personalization. Conversely, training only on questions can make the model forget how to answer. Adding its predecessor's response preserves answering behavior grounded in the actual exchange. [Sections 3 and 6](https://arxiv.org/pdf/2403.19154#page=8)

**Testing.** On unseen tasks and personas, the model asks questions and produces a final response. GPT-4 sees the task and persona and chooses between the trained and initial models' responses, with randomized presentation order. Gold-response likelihood is also measured. Interaction length is controlled by the experiment; the paper does not separately train a stopping policy based on communication cost.

**Results and ablations.** After two iterations, final responses achieve a peak 72% win rate over the initial model. Changing the Roleplayer to Mistral-7B-Instruct gives a peak 65%, and Gemma-7B-Instruct gives 62%. Question-only training degrades win rates over iterations; training final responses against the Oracle answers eventually yields about 50%. Keeping trained questions but reverting to the initial answer model also substantially reduces the benefit.

These comparisons show that elicitation and using the elicited information both matter. The algorithm is a sample–select–SFT loop, whose selection criterion remains tied to a frozen initial model, an oracle response, and synthetic personas. [Sections 5–6 and Figures 3–5](https://arxiv.org/pdf/2403.19154#page=7)
