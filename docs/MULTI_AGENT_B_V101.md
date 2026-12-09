# 多 Agent B：规划 / 执行 / 校验（阶段101）

日期：2026-12-09。在 A 的角色链上加了 Planner 与 Verifier，验证"先计划、再执行、最后校验"能否跑通。

## 结构

```
Planner   把任务拆成 2–3 个子问题（约束 JSON）
Executor  执行 A 的角色链（检索 → 阅读），再逐个回答子问题（每个都带引用句编号）
Verifier  判断每条回答是否被它引用的原文句子支撑，全部通过才算完成
```

## 实测（e73-search ×1，CPU）

```
completed = True
model_calls = 6        （planner + retriever + reader + analyst×2 + verifier）
seconds = 493.4
role_errors = 0
```

计划内容：

```
Q1: What are the key features of efficient geometry-aware 3D GANs?
Q2: Can you provide an example of a paper that discusses these networks?
```

两条回答：

```
Q1 → The key feature is to improve the computational efficiency and image quality...  (quote 1)
Q2 → (1)                                                                              (quote 1)
```

校验结论：

```
{"supported": true, "reason": "The answer directly addresses the key features ... as mentioned in the first sentence"}
```

## 关键发现：校验器是橡皮图章

- Q2 的回答是 `(1)`——一个退化输出，明显没有回答问题；
- Verifier 仍然判 `supported: true`，而且它的理由**只覆盖了 Q1**，没有检查 Q2；
- 也就是说：B 的"完成"来自校验器太宽松，而不是答案真的被验证。

这比 A 的问题更值得记录：**加一个校验角色不等于有校验能力**。校验器需要可判定的标准（回答非退化、子问题可答、引用句与回答相关），否则它只会盖章。

## 成本

| 形态 | 模型调用 | CPU 耗时 |
|---|---|---|
| A（检索/阅读/分析） | 3 | 185–255s |
| B（规划/执行/校验） | 6 | 493s |

B 的调用翻倍，但换来的校验目前不可信。

## 下一步（如果继续 B）

1. 给 Verifier 加**可判定规则**：回答长度下限、是否只是编号/复读、引用句与回答的词面重叠；
2. 子问题必须先判断"摘要能否回答"，不能答就标 insufficient，而不是硬答；
3. 校验不通过时让 analyst 改一次（当前只判不修）。

## 边界

- 1 次运行，不构成样本；
- 代码编排，不是模型自主编排；
- CPU 推理慢（6 次调用约 8 分钟），不代表 GPU 下的表现。
