"""往个人表达库里记一条改法，再按类别统计。只用标准库。

用法：
  python3 scripts/log_fix.py --orig "AI 写的原句" --mine "我自己的说法" --why "问题在哪" --cat 用词 [--src 出处] [--date 2026-11-28] [--lib 我的表达库.md]
  python3 scripts/log_fix.py --stats [--lib 我的表达库.md]      只看统计，不记

表达库是一个 Markdown 文件，里面有一张表：原句｜我的说法｜问题在哪｜类别｜日期｜出处。
  - --lib 不写，就用 config.json 里的 expression_library；那里也没写，就是当前文件夹的「我的表达库.md」。
  - 文件不存在就新建一个，只有表头，没有示例。templates/我的表达库.md 是带示例的版本，可以先复制过去再记。
  - 表格单元格里不能有「|」，会被换成「/」；换行会被换成空格。

类别用这五个：说话人、衔接、逻辑结构、用词、配音。写别的也能记，会提醒一句。
统计会列出每一类有几条、最常出现的「问题在哪」，攒够 20 条左右就该回头归纳成自己的规则（见 SKILL.md 第 7 步）。
"""
import argparse
import datetime
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import cfg  # noqa: E402

CATS = ['说话人', '衔接', '逻辑结构', '用词', '配音']
HEAD = ['原句', '我的说法', '问题在哪', '类别', '日期', '出处']
NEW_FILE = """# 我的表达库

一行一条：AI 写的原句、我自己重说的说法、问题在哪、属于哪一类、日期、出处。
类别：说话人、衔接、逻辑结构、用词、配音。写稿前先读这张表；攒够二十条左右，归纳成自己的规则。

## 条目

| 原句 | 我的说法 | 问题在哪 | 类别 | 日期 | 出处 |
|---|---|---|---|---|---|
"""


def cell(s):
    return re.sub(r'\s+', ' ', (s or '').replace('|', '/')).strip()


def rows(text):
    """读出表达库表格里的条目（跳过表头和分隔线）。只认六列的表。"""
    out = []
    for line in text.splitlines():
        if not line.startswith('|'):
            continue
        cells = [c.strip() for c in line.strip().strip('|').split('|')]
        if len(cells) != 6 or cells[0] == '原句' or set(''.join(cells)) <= set('-: '):
            continue
        out.append(dict(zip(HEAD, cells)))
    return out


def add_row(text, row):
    """接在条目那张表的最后一行后面（表后面可能还有「我的规则」）；找不到表头就接在文件末尾。"""
    lines = text.rstrip('\n').split('\n')
    k = next((i for i, l in enumerate(lines) if re.match(r'\|\s*原句\s*\|', l)), len(lines) - 1)
    while k + 1 < len(lines) and lines[k + 1].startswith('|'):
        k += 1
    return '\n'.join(lines[:k + 1] + [row] + lines[k + 1:]) + '\n'


def stats(lib):
    items = rows(lib.read_text(encoding='utf-8')) if lib.exists() else []
    demo = sum(r['日期'] == '示例' for r in items)      # 模板自带的示例不算你的
    items = [r for r in items if r['日期'] != '示例']
    c = Counter(r['类别'] for r in items)
    lines = [f'表达库：{lib.name}，共 {len(items)} 条' + (f'（另有 {demo} 条示例，不算在内）' if demo else '')]
    for cat in CATS + sorted(k for k in c if k not in CATS):
        if c.get(cat):
            lines.append(f'  {cat:4s} {c[cat]:3d}  ' + '■' * c[cat])
    why = Counter()
    for r in items:
        for w in re.split(r'[，、；;,/]', r['问题在哪']):
            w = w.strip()
            if w:
                why[w] += 1
    rep = [(w, n) for w, n in why.most_common(5) if n > 1]
    if rep:
        lines.append('  反复出现的问题：' + '  '.join(f'{w}×{n}' for w, n in rep))
    if len(items) >= 20:
        lines.append('  已经攒了二十条以上，可以归纳一次个人规则了（SKILL.md 第 7 步），顺便查一下有没有改过头（reference/改过头.md）')
    return lines


def main():
    ap = argparse.ArgumentParser(description='往表达库记一条改法，并按类别统计')
    ap.add_argument('--orig', help='AI 写的原句')
    ap.add_argument('--mine', help='我自己的说法；整句删掉就写「删」')
    ap.add_argument('--why', help='问题在哪，几个字就行，多个用顿号隔开')
    ap.add_argument('--cat', help='类别：' + '、'.join(CATS))
    ap.add_argument('--src', default='', help='出处：哪一期、哪一版、哪一句')
    ap.add_argument('--date', default=datetime.date.today().isoformat())
    ap.add_argument('--lib', help='表达库文件')
    ap.add_argument('--stats', action='store_true', help='只看统计')
    a = ap.parse_args()

    lib = Path(a.lib or cfg().get('expression_library') or '我的表达库.md')
    if a.stats:
        print('\n'.join(stats(lib)))
        return
    if not (a.orig and a.mine and a.cat):
        ap.error('要记一条，至少写 --orig、--mine 和 --cat')
    if a.cat not in CATS:
        print(f'提醒：类别「{a.cat}」不在 {"、".join(CATS)} 里，照样记下了')
    if not lib.exists():
        lib.write_text(NEW_FILE, encoding='utf-8')
        print(f'新建了 {lib.name}')
    text = lib.read_text(encoding='utf-8')
    row = '| ' + ' | '.join(cell(x) for x in (a.orig, a.mine, a.why, a.cat, a.date, a.src)) + ' |'
    if row in text:
        print('这一条已经记过了，没有重复写')
    else:
        lib.write_text(add_row(text, row), encoding='utf-8')
        print(f'记下了：{cell(a.orig)} → {cell(a.mine)}（{a.cat}）')
    print('\n'.join(stats(lib)))


if __name__ == '__main__':
    main()
