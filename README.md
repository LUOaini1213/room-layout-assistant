# 说一句话，摆一间房

说一句「3.6 米乘 3 米的卧室，双人床床头靠墙，窗边放书桌」，程序给出一个摆得下、走得过去的家具布置，在网页里能转着看、拖一件、锁住它、重排其余的。
正式考试还没考。在自己写的 20 句调试题上，大模型直接给坐标通过 1 句，大模型听、求解器摆通过 20 句；这些句子参与了调试，不能当成绩。
最大的局限：家具用的是通用尺寸，房间只能是矩形或缺一个角；句子和房间都是编出来的题，没有真人用过。

![网页截图](docs/img/page.png)

双击 `docs/index.html` 就能用，不用联网，手机上也能看。

## 要回答的问题：大模型该管到哪一步

摆家具有两件事：听懂人话，和把东西摆对。动手前的猜想是，大模型适合前一件，求解器适合后一件。为了知道对不对，把三种做法放在一起，用同一批句子、同一份打分程序比：

- 大模型直接给坐标：把房间、门窗、尺寸表和规矩都告诉它，让它一次写出每件家具放哪。
- 大模型听，求解器摆：模型只把话变成「有哪些家具、有哪些要求」，坐标由约束求解器（OR-Tools CP-SAT）算。
- 写死的规则：用关键词表听话，从大到小一件件放，放下就不再动。

正式考题由别人出，程序定稿之后才考，现在还没有成绩。下面是自己写的 20 句调试题，提示词、关键词表和规则都对着这些句子改过，所以分数偏高，**不能当成绩看**：

| 做法 | 整题通过 | 五条规矩全守住 | 要求做到 | 摆不下时说对 | 摆得下却说摆不下 |
|---|---|---|---|---|---|
| 大模型直接给坐标 | 1 / 20 | 1 / 18 | 19 / 40 | 0 / 2 | 0 / 18 |
| 大模型听，求解器摆 | 20 / 20 | 18 / 18 | 40 / 40 | 2 / 2 | 0 / 18 |
| 写死的规则 | 16 / 20 | 16 / 16 | 37 / 40 | 2 / 2 | 2 / 18 |

差距来自「听」还是来自「摆」，看这几个对照：

| 做法 | 整题通过 | 五条规矩全守住 | 要求做到 | 摆不下时说对 | 摆得下却说摆不下 |
|---|---|---|---|---|---|
| 关键词听，求解器摆 | 19 / 20 | 18 / 18 | 40 / 40 | 2 / 2 | 0 / 18 |
| 大模型听，写死的规则摆 | 16 / 20 | 16 / 16 | 36 / 40 | 2 / 2 | 2 / 18 |
| 大模型听，反复试着摆（网页那套） | 20 / 20 | 18 / 18 | 40 / 40 | 2 / 2 | 0 / 18 |
| 大模型听（不核对漏项），求解器摆 | 16 / 20 | 18 / 18 | 35 / 40 | 2 / 2 | 0 / 18 |
| 大模型直接给坐标，出界的替它推回屋里 | 2 / 20 | 3 / 18 | 22 / 40 | 0 / 2 | 0 / 18 |
| 标准答案直接给求解器 | 20 / 20 | 18 / 18 | 40 / 40 | 2 / 2 | 0 / 18 |

同样让大模型听，求解器摆通过 20 道，反复试着摆 20 道，写死的规则 16 道；同样让求解器摆，换成关键词听通过 19 道。

句子题里的房间都不太挤，看不出求解器和反复试的差别，所以另外随机造了 80 间房（合成的，固定随机种子，只比摆放）：两边都摆下的 71 间，其中求解器做到的要求更多的 2 间，反复试更多的 0 间；只有求解器摆下的 2 间，只有反复试摆下的 0 间；两边都没摆下的 7 间，这些没能证明到底是真的摆不下还是没找到。差距不大，所以网页里用反复试是够用的。求解器多出来的好处是挤的房间多摆下几间，以及家具本身塞不进去时能给出证明。

求解器摆一间房用时的中位数是 0.72 秒，最长 11.65 秒（4 核笔记本，2 个线程，每次求解限时 5 秒）。

## 怎么算对

五条规矩必须守：家具不重叠（连同用它时要空出来的地方）、不出房间、不挡门、不挡窗、一个 0.75 米宽的人能从门口走到每件家具跟前。用户的要求分 13 种（靠哪面墙、靠窗、对着电视、两边能下床、留一块空地……），每种都有写死的定义，见 [docs/exam-format.md](docs/exam-format.md)。

0.75 米来自英国政府的住宅设计指引 Approved Document M；床、沙发、餐桌、衣柜等尺寸也来自它的家具表。查不到出处的数都标了「假设」，全部列在 [DESIGN.md](DESIGN.md)。

## 求解器怎么摆

每件家具先列出所有「单看自己没问题」的位置，通常几十到几百个；再从每件家具的位置里各挑一个，互相打架的不能同时挑；让做到的要求尽量多。这是一个 0-1 整数规划，和「每个班次挑一个人，冲突的两个人不能同班」是一类题。走不走得过去用一张小网格来保证：从门口出发，必须能一格一格走到每件家具跟前。

摆不下时，它会换一个允许放在任意位置的模型再核一遍，核实无解才说「证明放不下」；家具塞得进、只是人走不过去的，说「没找到」。然后试着告诉你去掉哪一件就能摆下。

每次布置都附一段理由，比如「床头靠东墙，因为换到北墙，『床头不在窗下』就做不到」。理由不是模型编的：程序真的把床换到别的墙重新解一次，看丢了哪条要求。

## 网页和上面说的求解器不一样

网页不联网，跑不了大模型和 OR-Tools。它听话用关键词表，摆放用「换着顺序反复试几百次，留最好的」。检查规则和 Python 那边是同一套，测试里用随机布置逐条核对过。它的短处是：没摆下只能说「没试出来」，不能证明真的摆不下。

平面图可以存成 DXF，毫米为单位，房间、门、窗、家具各一层；测试里用另一个库 ezdxf 读回来核对了尺寸。

## 自己跑一遍

```bash
pip install -r requirements.txt
python -m layout.plan "3.6 米乘 3 米的卧室，双人床，床头靠墙，窗边放书桌" --dxf room.dxf
python -m layout.exam data/dev.jsonl --out results/dev      # 三种做法和对照一起考
python -m pytest -q
```

自己出题也可以：按 [docs/exam-format.md](docs/exam-format.md) 写一个文件，跑 `python -m layout.exam 你的题.jsonl --out 结果文件夹`，断了再跑一次会接着来。

用大模型的两种做法需要本机装 [Ollama](https://ollama.com) 和模型 qwen3.5:4b；没有也能跑其余几种：加 `--methods words_rules,words_solver`。

## 还没做的

- 没有让大模型「摆完、看检查结果、再改」反复几轮。这样做也许能缩小差距，没有试。
- 只试了一个能在 4 GB 显卡上跑的小模型，更大的模型直接给坐标会不会好很多，不知道。
- 不管插座、采光计算、承重、消防和风格；家具都按直角摆。

## 文件

`layout/check.py` 是裁判，`layout/solve.py` 是求解器，`layout/hear.py` 管大模型听话，`layout/direct.py` 是模型直接摆，`layout/rules.py` 和 `layout/words.py` 是写死的规则。改坏 27 处关键代码，测试抓住了 27 处（results/mutation.json）。

作者 Wenjie Luo（GitHub LUOaini1213），MIT 许可。代码在 AI 编程助手协助下写成；调试题和标准答案由 AI 助手编写。立体画面用 three.js（MIT 许可，见 docs/vendor）。

## Summary in English

Say one Chinese sentence about a room and get a furniture layout that fits and can be walked through, shown in a 3D page that works offline. The project asks how far a language model should go: give coordinates itself, or only turn the sentence into requirements and let a constraint solver place the furniture. The held-out exam has not been taken yet. On 20 self-written debugging sentences, full passes were 1, 20 and 16 for model-gives-coordinates, model-plus-solver and fixed rules; these were used for tuning and are not a score. Clearances and many furniture sizes come from the UK Approved Document M; the rest are marked as assumptions in DESIGN.md. Generic furniture sizes, rectangular rooms with at most one cut corner, and no real users so far.
