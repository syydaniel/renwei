# 人味 renwei

<!-- series:head 由 syydaniel/skills 生成，请到那边改 -->
<picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/syydaniel/syydaniel/main/assets/banner/renwei-dark.svg"><img src="https://raw.githubusercontent.com/syydaniel/syydaniel/main/assets/banner/renwei-light.svg" width="100%" alt="人味：查出稿子里的 AI 味，改回你自己的话"></picture>
<!-- /series:head -->

**给中文口播稿去 AI 味。不是一张禁用词表，是一套改稿的流程。**

这个技能来自一个人用 AI 写了一个多月 B 站口播稿的真实改稿记录。一路改下来，得出两个结论：

1. **逻辑这一层，AI 记不住，只能靠你自己。** 用词、句子的毛病，告诉 AI 一次，它基本就不再犯；整篇的逻辑，从第一期说到最近一期，几乎每期都要再说一遍。所以动笔前，你先定一句话主张和因果链。
2. **每次觉得哪句像 AI，就用自己的话重说一遍，让 AI 记下来。** AI 味说到底是熟悉感，是离「你自己的说话方式」有多远。所以要攒的是你自己的表达库，不是背一张通用的禁用词表。

它管的是**写给耳朵听的口播稿**：除了文案，还管克隆声音的多音字、气口，以及配乐和音效。

<!-- series:card 由 syydaniel/skills 生成，请到那边改 -->
| 一眼看懂 | |
| --- | --- |
| 什么时候用 | 稿子写好了，念出来却不像自己说的话 |
| 什么时候用别的 | 要的是克隆声音、配音，用[开口](https://github.com/syydaniel/kaikou)；想从写稿一路做到出片，用[剧组](https://github.com/syydaniel/juzu) |
| 装好以后这样说 | 「用人味帮我改这篇口播稿」 |
| 要准备什么 | Python 3.9 以上，不用装别的 |
| 什么电脑 | 都行 |
| 哪里要你点头 | 先问清一句话主张和因果链，再动笔改 |
| 看视频 | [一个视频讲清楚 AI 味到底是什么](https://www.bilibili.com/video/BV1gf12zEEhs/) |

装它，或者更新它（已经装过的会更新到最新，你自己的配置不会动）：

```bash
curl -fsSL https://raw.githubusercontent.com/syydaniel/skills/main/install.sh | bash -s -- renwei
```

<sub>**Renwei.** Finds the AI-sounding parts of a Chinese voice-over script and rewrites them in your own words. Needs: Python 3.9+, nothing else. Runs on: Any.</sub>
<!-- /series:card -->

## 安装

把仓库链接发给你的 AI 助手，让它帮你装上这个技能。

（Claude Code 的技能放在 `~/.claude/skills/` 下面，装好以后是 `~/.claude/skills/renwei/`。别的 AI 助手，让它照自己的规矩放。）

装好以后，复制一份配置：

```bash
cp config.example.json config.json
```

`config.json` 里可以填你自己不想出现的字词（`banned_words`）、想放开的「最后」「首先」（`allow_words`）、你自己的口头禅（`catchphrases`）。不填也能用。

## 怎么用

跟 AI 说：「用人味帮我改这篇口播稿」。它会：

1. 先问你这期的一句话主张和因果链，说不清就先陪你理思路；
2. 读你的表达库和对标稿，再写稿或接稿；
3. 跑一遍机器检查；
4. 请你通读，把觉得像 AI 的句子标出来；
5. 请你用自己的话把那句重说一遍；
6. 判断它属于哪一类，记进你的表达库；
7. 攒够二十条左右，帮你归纳成自己的规则，顺便查有没有改过头；
8. 交稿前做一轮通篇逻辑检查。

也可以自己跑脚本：

```bash
python3 scripts/check.py 我的稿子.txt                          # 一条命令跑完所有检查
python3 scripts/check.py 新版.txt --before 旧版.txt            # 看改稿时有没有把「一个」「一下」删掉
python3 scripts/check.py --crossep 第1期.txt 第2期.txt 第3期.txt  # 几期放在一起查口头禅
python3 scripts/polyphone.py 我的稿子.txt --write              # 标多音字，写一份给克隆声念的念稿版
python3 scripts/log_fix.py --orig "原句" --mine "我的说法" --why "单字动词" --cat 用词
```

稿子可以是一行一句的「键|文本」、带「口播」列的 Markdown 表格，或者纯文本。

## check.py 查什么

| 项 | 查什么 | 硬指标还是提示 |
|---|---|---|
| 句子 | 句数、平均句长、短句占比 | 提示 |
| 单字 | 单字动词的密度和清单，附双字写法；单字意象（可能是比喻） | 提示，单字和双字交替用 |
| 一和量词 | 改稿前后对比，哪些句子把「一个」「一下」删了 | 提示 |
| 口头禅 | 本篇重复的口头禅；「说白了、说到底、简单说、换句话说」合起来数 | 提示 |
| 转折 | 「但是」、单字「但」、句首「可」各几次 | 提示，转折用「但是」 |
| 多音字 | 能自动换的、要用耳朵听的 | 提示 |
| 段落 | 每段最后一句、相邻两段交接处有没有共同的词、和提纲对不对得上 | 提示，判断要人做 |
| 跨期 | 同一个口头禅在几期里都出现 | 提示 |
| 套话 | 空词、套话、「不是 A 而是 B」、破折号、四字词扎堆…… | **必须清到 0** |

机器查得出的只是一部分。单字动词用的是一张词表，不是分词器，会漏也会误报；段落那一项只看字面上的重合，判断不了推理。最后拍板的是你自己的耳朵。

## 文件

```
renwei/
  SKILL.md                给 AI 看的流程和硬规矩
  config.example.json     配置样例
  reference/
    分类表.md              文案五类、声音三类，配真实改稿例句和反例库
    真人对AI数据.md        真人口播和 AI 口播的统计差别，以及它的局限
    改过头.md              规则反效果的数据和教训
    声音清单.md            配乐、音效的可量规矩
    克隆声音.md            剪气口、不拉伸、副语言做不到
    多音字表.md            多音字和念稿写法，可以自己加
    通篇检查.md            交稿前的逻辑检查清单
  templates/
    我的表达库.md          表达库模板，带 11 条示例
    主旨提纲.md            动笔前填的一页
  scripts/                都只用 Python 标准库
    check.py  flavor.py  danzi.py  polyphone.py  log_fix.py  export_clean.py
    audio_check.py        可选，要 ffmpeg
  score/                  可选：「像 AI」打分器的系数，依赖另装
```

## 需要什么

- Python 3.9 以上。所有脚本只用标准库，不用装包。
- 可选：ffmpeg（`audio_check.py` 用）。
- 可选：打分器的依赖，约 1 GB，见 `score/README.md`。

## 数据从哪来、能说到哪一步

- 例句都来自作者自己的稿子：AI 写的初稿，和作者改完、已经发布的版本。
- 真人和 AI 的对比，来自作者的一项研究：34 个知识区账号的 102 篇真人口播，对照 AI 照同一份提纲写的稿子。仓库里只有统计数字，没有任何真人原稿。
- 局限：打分器只学过 Claude Opus 裸写的稿子；研究里的盲测结果没有回来，所以**不能说人分不出来**。详见 `reference/真人对AI数据.md`。

## 和作者其他技能的关系

- 套话检查 `flavor.py` 原样来自作者的剧组技能（juzu），规则一条没放宽。
- 导出检查 `export_clean.py` 来自作者的套娃技能（taowa）。
- 克隆声音的录音和挑选，作者另有「开口」技能（kaikou），这里只讲和 AI 味有关的部分。

<!-- series:foot 由 syydaniel/skills 生成，请到那边改 -->
## 搭着用

- **[开口](https://github.com/syydaniel/kaikou)**：稿子改顺了，再用开口配成你自己的声音。
- **[剧组](https://github.com/syydaniel/juzu)**：剧组写稿那一步用的套话检查，和这里是同一份。

<sub>同系列：写稿和声音 人味 · [开口](https://github.com/syydaniel/kaikou) · [声音克隆傻瓜包](https://github.com/syydaniel/shaguokelong-qwen-tts)；画面 [卡字](https://github.com/syydaniel/kazi) · [真实感开关](https://github.com/syydaniel/zhenshi-kaiguan) · [小卡](https://github.com/syydaniel/xiaoka)；音乐和卡点 [曲风环游](https://github.com/syydaniel/qufeng-huanyou) · [地理线作曲](https://github.com/syydaniel/dilixian-zuoqu) · [人脸对齐快剪](https://github.com/syydaniel/face-aligned-montage)；整条流程 [套娃](https://github.com/syydaniel/taowa) · [剧组](https://github.com/syydaniel/juzu) · [对话变技能](https://github.com/syydaniel/duihua-bian-jineng)。拿不准用哪个，看[怎么选](https://github.com/syydaniel/skills#怎么选)。</sub>
<!-- /series:foot -->

## 许可

MIT。
