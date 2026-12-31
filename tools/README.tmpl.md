# 说一句话，摆一间房

说一句「3.6 米乘 3 米的卧室，双人床床头靠墙，窗边放书桌」，程序给出一个摆得下、走得过去的家具布置，在网页里能转着看、拖一件、锁住它、重排其余的。
{{HEADLINE}}
最大的局限：会听漏、听错，而且多半自己不知道；家具用的是通用尺寸，句子和房间都是编出来的题，没有真人用过。

![网页截图](docs/img/page.png)

打开[在线网页](https://luoaini1213.github.io/room-layout-assistant/)就能用，手机上也能看；也可以下载后双击 `docs/index.html`，不用联网。

## 要回答的问题：大模型该管到哪一步

摆家具有两件事：听懂人话，和把东西摆对。动手前的猜想是，大模型适合前一件，求解器适合后一件。为了知道对不对，把三种做法放在一起，用同一批句子、同一份打分程序比。大模型用的都是能在 4 GB 显卡上跑的 qwen3.5:4b：

- 大模型直接给坐标：把房间、门窗、尺寸表和规矩都告诉它，让它一次写出每件家具放哪。
- 大模型听，求解器摆：模型只把话变成「有哪些家具、有哪些要求」，坐标由约束求解器（OR-Tools CP-SAT）算。
- 写死的规则：用关键词表听话，从大到小一件件放，放下就不再动。

{{RESULT}}

{{AFTER}}

## 怎么算对

五条规矩必须守：家具不重叠（连同用它时要空出来的地方）、不出房间、不挡门、不挡窗、一个 0.75 米宽的人能从门口走到每件家具跟前。用户的要求分 13 种（靠哪面墙、靠窗、对着电视、两边能下床、留一块空地……），每种都有写死的定义，见 [docs/exam-format.md](docs/exam-format.md)。

「走到跟前」指踏进那块要空出的地方（至少 5 厘米），不要求整个人都站得进去。人连一半都站不进去的，照样算过，但说明里会提醒「用起来会挤」。

0.75 米来自英国政府的建筑法规指引 Approved Document M；床、沙发、餐桌、衣柜等尺寸也来自它的家具表。查不到出处的数都标了「假设」，全部列在 [DESIGN.md](DESIGN.md)。

## 求解器怎么摆

每件家具先列出所有「单看自己没问题」的位置，通常几十到几百个；再从每件家具的位置里各挑一个，互相打架的不能同时挑；让做到的要求尽量多。这是一个 0-1 整数规划，和「每个班次挑一个人，冲突的两个人不能同班」是一类题。走不走得过去用一张小网格来保证：从门口出发，必须能一格一格走到每件家具跟前。

摆不下时，它会换一个允许放在任意位置的模型再核一遍，核实无解才说「证明放不下」；家具塞得进、只是人走不过去的，说「没找到」。然后试着告诉你去掉哪一件就能摆下。

每次布置都附一段理由，比如「床头靠东墙，因为换到北墙，『床头不在窗下』就做不到」。理由不是模型编的：程序真的把床换到别的墙重新解一次，看现在做到的要求会少哪一条。

## 网页和上面说的求解器不一样

网页不联网，跑不了大模型和 OR-Tools。它听话用关键词表，摆放用「换着顺序反复试几百次，留最好的」。检查规则和 Python 那边是同一套，测试里用随机布置逐条核对过。它的短处是：没摆下只能说「没试出来」，不能证明真的摆不下。

平面图可以存成 DXF，毫米为单位，房间、门、窗、家具各一层；测试里用另一个库 ezdxf 读回来核对了尺寸。

## 自己跑一遍

```bash
pip install -r requirements.txt
python -m layout.plan "3.6 米乘 3 米的卧室，双人床，床头靠墙，窗边放书桌" --dxf room.dxf
python -m layout.exam data/exam.jsonl --out results/mine     # 60 道考题，三种做法和对照一起考；大模型的回答已存在 results/llm_cache，不用再问
python tools/recheck.py data/exam.jsonl results/exam/rows.jsonl      # 用第二份检查程序核对打分
python -m pytest -q
```

要重现上面表里的成绩，先换回定稿版的程序：`git checkout frozen-before-exam -- layout docs`。直接跑现在的程序，得到的是「看过题之后」的结果（results/after_exam），和表里不同。

自己出题也可以：按 [docs/exam-format.md](docs/exam-format.md) 写一个文件，跑 `python -m layout.exam 你的题.jsonl --out 结果文件夹`，断了再跑一次会接着来。

用大模型的两种做法需要本机装 [Ollama](https://ollama.com) 和模型 qwen3.5:4b；没有也能跑其余几种：加 `--methods words_rules,words_solver`。

## 还没做的

{{TODO}}- 没有让大模型「摆完、看检查结果、再改」反复几轮。这样做也许能缩小差距，没有试。
- 只试了一个能在 4 GB 显卡上跑的小模型，更大的模型直接给坐标会不会好很多，不知道。
- 不管插座、采光计算、承重、消防和风格；家具都按直角摆。

## 文件

`layout/check.py` 是裁判，`layout/solve.py` 是求解器，`layout/hear.py` 管大模型听话，`layout/unused.py` 找没用上的原话，`layout/direct.py` 是模型直接摆，`layout/rules.py` 和 `layout/words.py` 是写死的规则。{{MUTATION}}

作者 Wenjie Luo（GitHub LUOaini1213），MIT 许可。代码在 AI 编程助手协助下写成；调试题、考题和标准答案都由 AI 助手编写，还没有真人核过。考题、出题说明、参考摆法和 40 句新话的核对记录在 data/ 里。

成绩是定稿版（标签 frozen-before-exam）考出来的，之后没有改过。考完之后改了什么，列在 DESIGN.md 末尾。立体画面用 three.js（MIT 许可，见 docs/vendor）。

## Summary in English

Say one Chinese sentence about a room and get a furniture layout that fits and can be walked through, shown in a 3D page that works offline. The project asks how far a language model should go: give coordinates itself, or only turn the sentence into requirements and let a constraint solver place the furniture. {{ENGLISH}} Clearances and many furniture sizes come from the UK Approved Document M; the rest are marked as assumptions in DESIGN.md. Generic furniture sizes, rectangular rooms with at most one cut corner, and no real users so far.
