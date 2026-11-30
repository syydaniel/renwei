"""各脚本共用：读配置、读稿子、数汉字、切句子。只用标准库。

读稿子认四种格式：
  键|文本        一行一句，比如 a01|这段时间呢，我做了挺多视频。
  Markdown 表格  表头里有「口播」（或「文本」「台词」「文案」）这一列，就只取这一列；有「键」列就用它当键
  lines.py       LINES = {键: (章节, 配音文本, 句后停顿, 字幕)}，取配音文本
  纯文本         一行算一句，键记成 L行号；Markdown 标题、代码块跳过
【…】里是写给自己的备注，**［…］** 这种加粗的方括号标记也算备注，读进来时都去掉。

章节（给「段落结论」用）：
  键|文本 的稿子按键的第一个字母分章（a01、a02 是一章，b01 起是下一章）；
  Markdown 按 ## 标题分章；纯文本按空行分段。
"""
import importlib.util
import json
import os
import re
from pathlib import Path

SKILL = Path(__file__).resolve().parent.parent

KEYED = re.compile(r'^\s*([A-Za-z0-9_.\-]+)\s*\|(.*)$')
NOTE = re.compile(r'【.*?】|\*\*［.*?］\*\*|［.*?］')
HAN = re.compile(r'[一-鿿]')
TEXT_COLS = ('口播', '文本', '台词', '文案', '字幕')


def cfg():
    """config.example.json 打底，config.json 覆盖。两个都读不到就用空配置。"""
    c = {}
    for name in ('config.example.json', 'config.json'):
        p = SKILL / name
        if p.exists():
            try:
                c.update(json.load(open(p, encoding='utf-8')))
            except json.JSONDecodeError as e:
                raise SystemExit(f'{name} 不是合法的 JSON：{e}')
    return {k: (os.path.expanduser(v) if isinstance(v, str) and v.startswith('~') else v)
            for k, v in c.items() if not k.startswith('_')}


def drop_notes(s):
    return NOTE.sub('', s).replace('**', '').strip()


def han(s):
    return len(HAN.findall(s))


def _split_row(line):
    cells = line.strip().strip('|').split('|')
    return [c.strip() for c in cells]


def load_script(path):
    """返回 (格式, [(键, 文本, 章节名)…])。格式是 keyed、table、py 或 plain。文本已去掉备注，空行不收。"""
    p = Path(path)
    if p.suffix == '.py':
        spec = importlib.util.spec_from_file_location('lines', p)
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        items = [(str(k), drop_notes(v[1]), str(k)[:1]) for k, v in m.LINES.items()]
        return 'py', [x for x in items if x[1]]
    raw = p.read_text(encoding='utf-8')
    lines = raw.splitlines()

    keyed = [KEYED.match(l) for l in lines]
    if any(keyed):
        out = [(m.group(1), drop_notes(m.group(2)), m.group(1)[:1]) for m in keyed if m]
        return 'keyed', [x for x in out if x[1]]

    # Markdown 表格：找表头里有口播列的表
    out, section, col, kcol, in_table = [], '', None, None, False
    for i, line in enumerate(lines):
        s = line.strip()
        if s.startswith('#'):
            section = s.lstrip('#').strip()
            in_table = False
            continue
        if s.startswith('|'):
            cells = _split_row(s)
            if not in_table:
                in_table = True
                col = next((j for j, c in enumerate(cells) if c in TEXT_COLS), None)
                kcol = next((j for j, c in enumerate(cells) if c in ('键', '编号', 'ID', 'id')), None)
                continue
            if set(s.replace('|', '').strip()) <= set('-: '):
                continue
            if col is not None and col < len(cells):
                t = drop_notes(cells[col])
                k = cells[kcol] if kcol is not None and kcol < len(cells) else f'L{i + 1}'
                if t:
                    out.append((k, t, section))
        else:
            in_table = False
    if out:
        return 'table', out

    # 纯文本：空行分段
    out, para, fence = [], 1, False
    for i, line in enumerate(lines):
        s = line.strip()
        if s.startswith('```'):
            fence = not fence
            continue
        if fence:
            continue
        if not s:
            para += 1
            continue
        if s.startswith('#') or s.startswith('|'):
            continue
        t = drop_notes(s)
        if t:
            out.append((f'L{i + 1}', t, f'第{para}段'))
    # 段号重新排成连续的
    names, seen = {}, []
    for _, _, sec in out:
        if sec not in names:
            names[sec] = f'第{len(names) + 1}段'
    return 'plain', [(k, t, names[s]) for k, t, s in out]


def sentences(text):
    """按句号、问号、叹号、分号和换行切句，只留有汉字的句子。"""
    return [s.strip() for s in re.split(r'[。！？!?；;\n]', text) if han(s)]


def label_of(path):
    """给一个稿子起短名：文件名太普通（草稿、口播、lines）就往上找文件夹名。"""
    p = Path(os.path.abspath(path))   # 不解析软链接，免得两期共用一个文件时名字变成别的期
    generic = {'草稿', '口播', '稿子', '文案', 'lines', 'script', 'draft', 'vo', '剧组', '04_剪辑工程',
               '02_脚本与分镜', 'scripts', '定稿', '终稿'}
    if p.stem not in generic:
        return p.stem
    for d in p.parents:
        if d.name and d.name not in generic:
            return d.name
    return p.name
