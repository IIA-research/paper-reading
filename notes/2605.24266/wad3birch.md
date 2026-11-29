---
name: "Han Bao"
---

### Problem

A deep research agent works like this: the user asks a question, the agent searches a large amount of material on its own, and finally writes a long report.

Current systems basically fix the scope once at the start, clarify at most once, and then run autonomously for a long time. The problem is that if the user's intent changes midway, the system has no good way to correct course; this wastes cost, and the report drifts away from what the user needs.

### Core idea

Do the research and, at key moments, pause and let the user pick from several candidate directions. But it cannot ask too much either, since asking has a cost of its own.

One thing to note: what SteER selects are not clarifying questions put to the user, but research directions listed for the user to choose from.

### Method

The paper proposes SteER, which organizes the research process as a tree: the root is the original question, and each child node is a more specific research question. Expanding a node goes through five stages. The utility of each direction is:

utility = alignment gain + 0.5 × exploration bonus + 0.5 × information gain

#### Stage 1: generate candidate directions

An LLM proposes 5–8 follow-up questions, each with a confidence score for how sound it is. The questions must cover different aspects and include one "unexpected" option. MMR then picks K of them, balancing confidence against diversity.

#### Stage 2: score each direction

Each direction is scored on three things: alignment gain, exploration bonus and information gain.

1. **Alignment gain**: how well the child node's report section matches the inferred checklist, minus the parent node's match. Two points are unclear:
   - The paper does not say whether an LLM judge is used for this during planning.
   - The formula needs the child node's "report section", which seems to mean each candidate direction must be researched a little before it can be scored, but the paper does not describe this step.
2. **Exploration bonus**:
   - After each report section is written, an LLM gives it topic tags of 2–4 words, such as "charging infrastructure" or "policy subsidies". It should reuse existing tags where possible and create a new one only when the content really falls outside them.
   - The system keeps a global count of how many times each tag has appeared.
   - A direction's exploration bonus = the mean of 1 / (1 + count) over its tags, times a small constant.
3. **Information gain**:
   - Each finding at this node is embedded as a vector; their mean is the node's vector.
   - The mean of all findings so far is the "center of what is known".
   - Information gain = 1 − the similarity between the two.

#### Stage 3: decide whether it is worth pausing to ask

1. **Give each score an error range**: radius = (1 − confidence) × (highest score − lowest score among all candidates); upper bound = score + radius, lower bound = score − radius. The lower the confidence, the wider the range.
2. **Find the clearly bad candidates**: keep those whose upper bound is at least the largest lower bound among all candidates, and prune the rest. Put plainly, if a candidate's most optimistic case cannot beat the leader's most pessimistic case, it is pruned.
3. **Compute the value of asking**: value of asking = the sum over all pruned candidates of (its execution cost − its utility). "Execution cost" is the size of the whole subtree that expanding this direction would produce; the more depth remains, the higher the cost.

#### Stage 4: compare with the interruption cost

#### Stage 5: update the user profile

Done with a prompt that outputs two things: profile information and the aspects the user cares about.

### Experiments

- **Datasets**: Researchy Questions, DeepResearchGym.
- **Metrics**: alignment, focus (new), clarity, insight, depth, breadth, balance (from DeepResearchGym).
- All metrics are scored with LLM-as-a-Judge.
