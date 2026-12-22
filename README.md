# 人味 renwei

<!-- series:head 由 syydaniel/skills 生成，请到那边改 -->
<picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/syydaniel/syydaniel/main/assets/banner/renwei-dark.svg"><img src="https://raw.githubusercontent.com/syydaniel/syydaniel/main/assets/banner/renwei-light.svg" width="100%" alt="人味：把口播稿里的 AI 腔改掉"></picture>
<!-- /series:head -->

我的视频以前被弹幕说过，小短句很密集，AI 味特别重。后来那一个多月我改了十几期稿子，边改边让 AI 把我说过的话记下来，攒出了这个 skill。

[![改稿时 AI 连着换了三个单字，都不对](.github/preview.jpg)](https://www.bilibili.com/video/BV1gf12zEEhs/)

用词上的毛病还好，说一次它基本就记住了。最磨人的是逻辑，这两个字我差不多说了一整个月，下一期它还是会犯。口头禅也是，删掉一个，过几期又冒出个差不多的。有一期修仙的视频我随口说了句「现在技术已经下放了」，后面两期它原封不动地又用了两遍。那句话还是我自己说的，听多了照样烦。

别人的禁用词表可以参考，最好还是自己攒一张。读到别扭的句子，用自己的话重说一遍，告诉 AI 问题在哪，让它记一笔，这个 skill 主要就是帮你做这件事。

## 安装

把这个仓库的链接发给你的 AI 助手，说一句「帮我装上这个 skill」。自己装的话：

```bash
curl -fsSL https://raw.githubusercontent.com/syydaniel/skills/main/install.sh | bash -s -- renwei
cd ~/.claude/skills/renwei && cp config.example.json config.json
```

电脑里要有 Python 3.9 以上。`config.json` 可以先不管，等你想好哪些词坚决不要（`banned_words`）、哪些是自己的口头禅（`catchphrases`），再填进去。「最后」「首先」默认会被抓出来，你平时就这么说话的话，写进 `allow_words` 放开。

## 我自己是这么用的

直接说「用人味帮我改这篇口播稿」。

动笔之前它会问我，这期最想说的那句话是什么。这一步别跳，不然写出来每一段单独看都对，合在一起不知道在讲什么。

初稿出来，我会通读一遍，哪句像 AI 就标出来，用自己的话重说，它记进表达库。攒到二十条左右，可以让它归纳成几条规则，下次写稿直接照着来。

想自己跑检查脚本也可以，稿子存成纯文本就行：

```bash
python3 scripts/check.py 我的稿子.txt                          # 一条命令跑完所有检查
python3 scripts/check.py 新版.txt --before 旧版.txt            # 看改稿时有没有把「一个」「一下」删掉
python3 scripts/check.py --crossep 第1期.txt 第2期.txt 第3期.txt  # 几期放在一起查口头禅
python3 scripts/polyphone.py 我的稿子.txt --write              # 标多音字，写一份给克隆声念的念稿版
python3 scripts/log_fix.py --orig "原句" --mine "我的说法" --why "单字动词" --cat 用词
```

它会数一数单字动词密不密，「一个」「一下」有没有被删掉，口头禅用了几次，段落之间接没接上，还会把容易念错的多音字挑出来。只有套话那一项要清到 0，别的都是提醒。

别太信它。我讲世界分化的那一期，第一版就已经查不出套话了，打分也过了线，可我看完还是觉得不对。单字太多，逻辑也不对。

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

## 例句和数据

例句都是我自己的稿子，AI 写的初稿和我改完的放在一起对照。

另外我还做了一个小研究，拿 34 个知识区账号的 102 篇真人口播，去比 AI 按同样提纲写的稿子。别人的原稿不方便放，仓库里只有统计数字，在 `reference/真人对AI数据.md`。那个「像 AI」打分器是用这批数据训练的，只见过 Claude Opus 直接写的稿子，换个模型准不准我没试过。依赖有 1 GB 左右，嫌大可以不装。

盲测的结果还没收齐，等齐了再补上来。

套话检查的规则是从[剧组](https://github.com/syydaniel/juzu)搬过来的，导出检查来自[套娃](https://github.com/syydaniel/taowa)。声音克隆那边修多音字、剪气口的办法，我也顺手放进来了。

<!-- series:foot 由 syydaniel/skills 生成，请到那边改 -->
讲它的视频在 B 站：[一个视频讲清楚 AI 味到底是什么](https://www.bilibili.com/video/BV1gf12zEEhs/)。

我做视频用的其他 skill 都放在[这里](https://github.com/syydaniel/skills)。

<sub>In English: edits AI-sounding phrasing out of Chinese voice-over scripts. The docs are in Chinese.</sub>
<!-- /series:foot -->

## 许可

MIT。
