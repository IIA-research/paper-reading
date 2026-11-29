---
name: "jhuang"
---

**任务和动机。** Agent 要通过对话补齐用户需求，再用工具完成任务。论文图 1 中，一个 agent 问到了预订编号 IC13，却因为后面的工具调用格式错误而失败；另一个尝试一直问无关问题，也失败了。只按最终成败打分，两条轨迹都是零。GRPO 对同一个任务采样几条轨迹、比较谁比组内平均好；如果全失败，就没有信号告诉模型“问到编号这一步应当保留”。

**训练的是执行任务的 agent 本身。** 它负责提问、用工具和给答案。用户模拟器默认用固定的 GPT-4o-mini，温度 0.7；环境提供工具反馈和最终任务奖励。信息分数由当前策略模型计算，另外保留一个冻结的参考策略做 KL 约束。没有另设一个 YES/NO 澄清器，也不需要给每个问题人工标注好坏。[§4–5](https://raw.githubusercontent.com/mlresearch/v306/main/assets/kong26g/kong26g.pdf#page=4)

**信息奖励怎么来。** 先让 agent 正常完成整段交互，记录“动作 aₜ → 用户或工具反馈 oₜ → 下一步动作 aₜ₊₁”。然后拿已经发生的下一步动作 aₜ₊₁ 当作待评分文本，给同一个模型算两次平均 token log probability。第一次保留真实反馈 oₜ，第二次把这一条反馈替换成 No information found.，其他历史和待评分动作不变。两次都用 teacher forcing，不重新生成动作：

> 第 t 步的信息奖励 = 看得到反馈时，下一步动作的平均 log probability − 遮住反馈时，同一动作的平均 log probability。

例如下一步是针对 IC13 的取消调用。看得到编号时，生成 IC13 比较容易；遮掉编号后，生成完全相同的调用就困难一些。这个差值记给第 t 步，也就是引出编号的询问。只处理确实有反馈、且后面还有动作的步骤，最后一轮没有下一步动作，信息奖励初始化为零。[式 2、附录算法 1](https://raw.githubusercontent.com/mlresearch/v306/main/assets/kong26g/kong26g.pdf#page=14)

**作者的直觉。** 有用的反馈应该进入后续决策。这里通过“遮掉它，下一步动作还好不好预测”来检查这一点。因此问到编号但最终失败，也能得到局部反馈。它测的是模型对反馈的使用程度：即使下一步动作本身有错，真实反馈仍可能让这个错误动作更容易预测，所以最终任务奖励必须保留。

**两种奖励怎么合起来。** 同一个任务采样 5 条完整轨迹。最终任务分数在这 5 条之间标准化，得到结果优势。信息分数则把这组轨迹中的所有有效步骤放在一起标准化，再分别分配给引出反馈的那一步的 token。最终更新信号是：

> 总优势 = 结果优势 + β × gate × 信息优势；gate = sigmoid(−结果分数的组内标准差 / T)。

如果 5 条轨迹全失败，结果优势都为零，gate 为 0.5，信息优势仍能推动训练；结果分数越来越能区分好坏时，gate 会减小。它由当前这组结果决定，不是按训练第几步切换。随后用带裁剪的 PPO 目标和对参考模型的 KL 约束更新策略；用户和工具返回的 token 不参与策略损失。[§4.2、实现细节](https://raw.githubusercontent.com/mlresearch/v306/main/assets/kong26g/kong26g.pdf#page=5)

**训练配置。** 基座为 Qwen2.5-7B-Instruct 和 Qwen3-4B，直接做 RL，没有 SFT 冷启动。UserGym / ColBench / τ²-bench 的 batch size 分别为 64 / 64 / 32，最多交互 16 / 10 / 50 轮，学习率为 3×10⁻⁷ / 3×10⁻⁷ / 10⁻⁶，训练 2 / 2 / 10 epochs。β 为 0.5 / 0.3 / 0.1，gate 温度 T 为 0.5 / 0.5 / 0.05。额外打分只需要模型前向计算，不用重新和用户、工具交互；作者报告平均训练耗时约为不加这些计算时的 1.63 倍。[表 4、计算成本](https://raw.githubusercontent.com/mlresearch/v306/main/assets/kong26g/kong26g.pdf#page=19)

**测试和比较。** 测试时直接运行训练后的 agent，不再遮反馈打分。UserGym 测旅行选择、意图获取等八类任务；ColBench 测通过对话补需求再写 Python；τ²-bench 测零售、航空和电信中用户与 agent 共同改变环境状态的任务。比较对象有 UserRL、RAGEN、Search-R1，以及不训练的 ReAct、Reflexion。ColBench 分开报告单元测试通过比例和完整任务成功率。

Qwen3-4B 在 ColBench 的完整任务成功率为 43.9%，UserRL 为 34.2%；去掉最终任务奖励，只留信息奖励，降到 28.5%；去掉 gate 为 37.2%，去掉信息分数标准化为 39.5%。这些结果支持的是“用信息信号补充结果信号”：先给有进展的步骤反馈，再让最终成败约束整个任务方向。[表 1](https://raw.githubusercontent.com/mlresearch/v306/main/assets/kong26g/kong26g.pdf#page=6)
