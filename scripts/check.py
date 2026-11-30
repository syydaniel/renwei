"""人味检查：一条命令把机器能查的都过一遍。只用标准库。

用法：
  python3 scripts/check.py 稿子.txt                         查这一篇
  python3 scripts/check.py 稿子.txt --before 改稿前.txt      再对比改稿前后，看「一」和量词有没有被删
  python3 scripts/check.py 稿子.txt --history 往期1.txt 往期2.txt …   再把往期定稿放在一起查口头禅
  python3 scripts/check.py 稿子.txt --outline 主旨提纲.md    段落结论和自己定的提纲对一下
  python3 scripts/check.py --crossep 稿1.txt 稿2.txt 稿3.txt …       只做跨期口头禅查重
  其他选项：--all 列出全部条目（默认每项最多列 12 条）；--json 文件 另存一份统计

稿子格式见 scripts/common.py：「键|文本」、带「口播」列的 Markdown 表格、lines.py 或纯文本都认。

查这些（只有第 9 项套话检查算硬指标，其余都是提示，要人看）：
  1 句子     句数、字数、平均句长、8 个字以内的短句占比
  2 单字     单字动词的密度和清单，附双字写法；单字意象（可能是比喻）。词表口径见 scripts/danzi.py
  3 一和量词 给了 --before 才查：改稿后哪些句子把「一个」「一下」这类说法删了，逗号少了多少
  4 口头禅   本篇里重复的口头禅；「说白了、说到底、简单说、换句话说」这一组合起来算；规矩里不用的说法
  5 转折     「但是」、单字「但」、句首「可」各几次。规矩是转折用「但是」
  6 多音字   表里能换的、要用耳朵听的（scripts/polyphone.py）
  7 段落     每段最后一句（结论候选），相邻两段的交接处有没有共同的词；给了 --outline 再和提纲对
  8 跨期     给了 --history 才查：同一个口头禅在几期里都出现
  9 套话     flavor.py 的全部规则，原样照搬。config.json 的 allow_words 里写了「最后」「首先」，这两个就不报
退出码：套话检查有问题是 1，没有是 0。
"""
import difflib
import json
import re
import statistics
import sys
from collections import Counter, OrderedDict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from common import cfg, han, label_of, load_script, sentences  # noqa: E402
import danzi  # noqa: E402
import polyphone  # noqa: E402
import flavor  # noqa: E402

TOP = 12

# 跨期容易连着出现的口头禅。来自作者过去几期定稿里真的重复过的说法，可以在 config.json 的 catchphrases 里加
CATCH = OrderedDict([
    ('我想了很久', r'我?想了(?:很|挺|好)久'),
    ('好家伙', r'好家伙'),
    ('扎心', r'扎心'),
    ('烧心', r'烧心'),
    ('你品', r'你品'),
    ('最拧巴的', r'最拧巴的'),
    ('我都会看', r'我都会看'),
    ('技术已经下放', r'技术(?:已经)?下放'),
    ('问得非常好', r'问得(?:非常|特别|很)好'),
    ('说实话', r'说实话'),
    ('不得不说', r'不得不说'),
    ('讲真', r'讲真'),
    ('离谱', r'离谱'),
    ('拿捏', r'拿捏'),
    ('破防', r'破防'),
    ('家人们', r'家人们'),
])
# 同义口头禅：换个样子再来，要合起来数
SYNONYM = OrderedDict([
    ('说白了', r'说白了'), ('说到底', r'说到底'), ('简单说', r'简单(?:来)?说'), ('换句话说', r'换句话说'),
    ('换个说法', r'换个说法'), ('说穿了', r'说穿了'), ('归根结底', r'归根结底'),
])
# 规矩里不用的说法（出现一次就报）
NEVER = OrderedDict([('你猜怎么着', r'你猜怎么着')])

# 交接处算「共同的词」时不算的两字组合
STOP2 = set('我们 你们 他们 这个 那个 一个 就是 什么 自己 因为 所以 但是 如果 还是 可以 没有 不是 这些 那些 已经 时候 '
            '大家 现在 然后 其实 觉得 知道 这样 那样 这么 那么 怎么 一下 一点 起来 出来 的人 了一 是一 也是 都是 就会 我们的 '
            '一种 这种 那种 这件 事情 东西 还有 只是 可能 应该 真的 一样'.split())


def compile_list(base, extra):
    d = OrderedDict(base)
    for w in extra or []:
        d.setdefault(w, re.escape(w))
    return d


def count_map(text, table):
    return OrderedDict((name, len(re.findall(pat, text))) for name, pat in table.items())


# ---------- 1 句子 ----------
def sec_sentences(items):
    text = '\n'.join(t for _, t, _ in items)
    sents = sentences(text)
    lens = [han(s) for s in sents]
    total = han(text)
    short = sum(1 for n in lens if n <= 8)
    mean = statistics.mean(lens) if lens else 0
    lines = [f'口播 {len(items)} 行，{total} 字，{len(sents)} 句；平均句长 {mean:.1f} 字，8 字以内的短句 {short} 句（{short * 100 / max(1, len(sents)):.1f}%）']
    return lines, {'行数': len(items), '字数': total, '句数': len(sents), '平均句长': round(mean, 1),
                   '短句占比': round(short * 100 / max(1, len(sents)), 1)}


# ---------- 3 一和量词 ----------
YI = re.compile(r'一[个下次种点些句遍条位件把张段回声眼步天份层套批群道场项样招拍口趟番阵]')


def _sents_keyed(items):
    out = []
    for k, t, _ in items:
        for s in sentences(t):
            out.append((k, s))
    return out


def sec_yi(before_items, after_items):
    A, B = _sents_keyed(before_items), _sents_keyed(after_items)
    sm = difflib.SequenceMatcher(None, [s for _, s in A], [s for _, s in B], autojunk=False)
    pairs = []
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag != 'replace':
            continue
        used = set()
        for i in range(i1, i2):
            best, bj = 0.0, None
            for j in range(j1, j2):
                if j in used:
                    continue
                r = difflib.SequenceMatcher(None, A[i][1], B[j][1]).ratio()
                if r > best:
                    best, bj = r, j
            if bj is not None and best >= 0.5:
                used.add(bj)
                pairs.append((A[i], B[bj]))
    dropped, added, comma_less = [], 0, 0
    for (ka, a), (kb, b) in pairs:
        ya, yb = YI.findall(a), YI.findall(b)
        if len(yb) < len(ya):
            gone = list((Counter(ya) - Counter(yb)).elements())
            dropped.append((kb, a, b, gone))
        elif len(yb) > len(ya):
            added += 1
        if b.count('，') < a.count('，'):
            comma_less += 1
    n_gone = sum(len(g) for *_, g in dropped)
    lines = [f'改动的句子 {len(pairs)} 对：{len(dropped)} 句删了「一 + 量词」（共 {n_gone} 处），{added} 句补了回来；{comma_less} 句少了逗号']
    for kb, a, b, gone in dropped[:TOP]:
        lines.append(f'  {kb:6s} 删了 {"、".join(gone)}')
        lines.append(f'         前：{a}')
        lines.append(f'         后：{b}')
    if len(dropped) > TOP:
        lines.append(f'  ……另有 {len(dropped) - TOP} 句')
    return lines, {'改动句对': len(pairs), '删一量词的句子': len(dropped), '删掉的一量词': n_gone,
                   '补回一量词的句子': added, '少了逗号的句子': comma_less}


# ---------- 4 口头禅 ----------
def sec_catch(items, conf):
    text = '\n'.join(t for _, t, _ in items)
    catch = compile_list(CATCH, conf.get('catchphrases'))
    never = compile_list(NEVER, conf.get('never_say'))
    c = count_map(text, catch)
    s = count_map(text, SYNONYM)
    nv = count_map(text, never)
    lines = []
    rep = [(w, n) for w, n in c.items() if n >= 2]
    lines.append('本篇重复的口头禅：' + ('  '.join(f'{w}×{n}' for w, n in rep) if rep else '没有'))
    syn_total = sum(s.values())
    used = [(w, n) for w, n in s.items() if n]
    lines.append(f'同义口头禅组（说白了/说到底/简单说/换句话说…）合计 {syn_total} 次' +
                 ('：' + '  '.join(f'{w}×{n}' for w, n in used) if used else ''))
    bad = [(w, n) for w, n in nv.items() if n]
    if bad:
        lines.append('规矩里不用的说法：' + '  '.join(f'{w}×{n}' for w, n in bad))
    hits = []
    for k, t, _ in items:
        for name, pat in list(SYNONYM.items()) + list(never.items()) + [(w, catch[w]) for w, _ in rep]:
            if re.search(pat, t):
                hits.append(f'  {k:6s} {name}：{t[:40]}{"…" if len(t) > 40 else ""}')
    lines += hits[:TOP]
    if len(hits) > TOP:
        lines.append(f'  ……另有 {len(hits) - TOP} 句')
    return lines, {'重复口头禅': dict(rep), '同义口头禅合计': syn_total, '不用的说法': dict(bad)}


# ---------- 5 转折 ----------
KE = re.compile(r'(?:^|[，。！？；：,\s])可(?![以能怕惜爱见靠观谓行笑口乐信控视用选是])')
DAN = re.compile(r'但(?!是|凡|愿)')


def sec_turn(items):
    text = '\n'.join(t for _, t, _ in items)
    danshi = text.count('但是')
    dan = len(DAN.findall(text))
    ke = len(KE.findall(text))
    kes = len(re.findall(r'(?:^|[，。！？；：,\s])可是', text))
    lines = [f'「但是」{danshi} 次，单字「但」{dan} 次，句首「可」{ke} 次，「可是」{kes} 次（规矩：转折用「但是」）']
    shown = 0
    for k, t, _ in items:
        if KE.search(t) and shown < 6:
            lines.append(f'  {k:6s} {t[:40]}{"…" if len(t) > 40 else ""}')
            shown += 1
    return lines, {'但是': danshi, '单字但': dan, '句首可': ke, '可是': kes}


# ---------- 7 段落 ----------
def bigrams(s):
    h = ''.join(re.findall(r'[一-鿿]+', s))
    return {h[i:i + 2] for i in range(len(h) - 1)} - STOP2


def read_outline(path):
    """读主旨提纲：「一句话主张」下面第一行非空文字，「因果链」下面的编号行。"""
    claim, chain, mode = '', [], None
    for line in Path(path).read_text(encoding='utf-8').splitlines():
        s = line.strip()
        if s.startswith('#'):
            mode = 'claim' if '主张' in s else 'chain' if '因果链' in s else None
            continue
        if not s or s.startswith(('>', '<!--', '（', '(')):
            continue
        if mode == 'claim' and not claim:
            claim = s.lstrip('-* ').strip()
        elif mode == 'chain' and re.match(r'^(\d+[.、)]|[-*])\s*', s):
            item = re.sub(r'^(\d+[.、)]|[-*])\s*', '', s)
            if item and '（' not in item[:1]:
                chain.append(item)
    return claim, chain


def sec_paragraphs(items, outline=None):
    secs = OrderedDict()
    for k, t, sec in items:
        secs.setdefault(sec, []).append((k, t))
    names = list(secs)
    lines = [f'{len(names)} 段。下面是每段最后一句（结论候选）和段与段的交接；有没有少一步推理、前后矛盾，要人看（reference/通篇检查.md）']
    no_link = 0
    claim, chain = read_outline(outline) if outline else ('', [])
    for n, name in enumerate(names, 1):
        rows = secs[name]
        k_last, last = rows[-1]
        title = name if len(name) <= 18 else name[:18] + '…'
        lines.append(f'  {n:2d} {title}｜{len(rows)} 行')
        lines.append(f'     结论：{last}')
        if n < len(names):
            k_next, first = secs[names[n]][0]
            common = bigrams(last) & bigrams(first)
            asks = last.rstrip().endswith(('？', '?'))
            if common:
                tag = '共同的词：' + '、'.join(sorted(common)[:4])
            else:
                tag = '没有共同的词，看看接不接得上'
                no_link += 1
            lines.append(f'     ↳ 下一段开头：{first[:30]}{"…" if len(first) > 30 else ""}（{tag}{"；上一段以问句收尾" if asks else ""}）')
        if chain:
            seg = bigrams(''.join(t for _, t in rows))
            score = [(len(seg & bigrams(c)), c) for c in chain]
            best = max(score)
            lines.append(f'     提纲：{best[1][:24] if best[0] >= 2 else "对不上提纲里的任何一条"}')
    stats = {'段数': len(names), '交接处没有共同的词': no_link}
    if claim:
        first_seg = bigrams(''.join(t for _, t in secs[names[0]]))
        last_seg = bigrams(''.join(t for _, t in secs[names[-1]]))
        c = bigrams(claim)
        lines.append(f'  主张：{claim}')
        lines.append(f'  开头和主张共同的词 {len(first_seg & c)} 个，结尾 {len(last_seg & c)} 个（0 个要特别看一下点题和回扣）')
        stats.update({'开头点题词': len(first_seg & c), '结尾回扣词': len(last_seg & c)})
    return lines, stats


# ---------- 8 跨期 ----------
def sec_crossep(paths, conf):
    catch = compile_list(CATCH, conf.get('catchphrases'))
    table = OrderedDict(list(catch.items()) + [(k, v) for k, v in SYNONYM.items() if k not in catch])
    data = []
    for p in paths:
        _, items = load_script(p)
        data.append((label_of(p), '\n'.join(t for _, t, _ in items)))
    lines = [f'{len(data)} 篇放在一起查：' + '、'.join(l for l, _ in data)]
    rows = []
    for name, pat in table.items():
        per = [(l, len(re.findall(pat, t))) for l, t in data]
        eps = [(l, n) for l, n in per if n]
        if len(eps) >= 2:
            rows.append((name, sum(n for _, n in eps), eps))
    rows.sort(key=lambda r: (-len(r[2]), -r[1]))
    for name, tot, eps in rows:
        lines.append(f'  {name}：{len(eps)} 期 {tot} 次  ' + '  '.join(f'{l}×{n}' for l, n in eps))
    syn = []
    for l, t in data:
        n = sum(len(re.findall(p, t)) for p in SYNONYM.values())
        if n:
            syn.append((l, n))
    lines.append(f'  同义口头禅组合计：{len(syn)} 期 {sum(n for _, n in syn)} 次  ' + '  '.join(f'{l}×{n}' for l, n in syn))

    # 自动找：四到十个字、在好几期里都出现的说法
    need = max(3, (len(data) + 3) // 4)
    grams = Counter()
    for _, t in data:
        seen = set()
        for run in re.findall(r'[一-鿿]{4,}', t):
            for L in range(4, 11):
                for i in range(len(run) - L + 1):
                    seen.add(run[i:i + L])
        grams.update(seen)
    cand = [(g, n) for g, n in grams.items() if n >= need]
    cand.sort(key=lambda x: (-x[1], -len(x[0])))
    keep = []
    bi = lambda w: {w[i:i + 2] for i in range(len(w) - 1)}
    for g, n in cand:                 # 和已经留下的说法有两个字连着相同的，多半是同一句话的片段，不再列
        if any(bi(g) & bi(k) for k, _ in keep):
            continue
        keep.append((g, n))
    if keep:
        lines.append(f'  机器另外找到的、在 {need} 期以上都出现的说法（专名和话题词也会混进来，要人挑）：')
        lines.append('    ' + '  '.join(f'{g}×{n}期' for g, n in keep[:TOP]))
    return lines, {'篇数': len(data), '跨期口头禅': {name: {'期数': len(eps), '次数': tot} for name, tot, eps in rows},
                   '同义口头禅组': {'期数': len(syn), '次数': sum(n for _, n in syn)}}


# ---------- 9 套话 ----------
def sec_flavor(kind, items, conf):
    allow = set(conf.get('allow_words') or [])
    banned = [w for w in conf.get('banned_words') or [] if w]
    total, lines = 0, []
    for k, t, _ in items:
        view = f'{k}|{t}' if kind in ('keyed', 'table') else t   # 和 flavor.py 默认一样，连键一起查
        fl = [f for f in flavor.lint(view, banned) if not any(f'「{w}」' in f for w in allow)]
        total += len(fl)
        if fl:
            lines.append(f'  {k:6s} {"；".join(fl)}')
            lines.append(f'         {t}')
    lens = [len(f'{k}|{t}' if kind in ('keyed', 'table') else t) for k, t, _ in items]
    if len(lens) > 4:
        cv = statistics.pstdev(lens) / max(1, statistics.mean(lens))
        if cv < 0.25:
            total += 1
            lines.append(f'  句子长度太整齐（变异系数 {cv:.2f}），像套模板')
    head = f'套话检查 {total} 处 / {len(items)} 句' + ('（必须清到 0）' if total else '')
    if allow:
        head += f'；按配置放开了：{"、".join(sorted(allow))}'
    shown = lines[:TOP * 2]
    if len(lines) > TOP * 2:
        shown.append(f'  ……另有 {(len(lines) - TOP * 2) // 2} 句')
    return [head] + shown, {'套话': total}


def section(no, title, body):
    return [f'【{no} {title}】'] + body + ['']


def main(argv):
    global TOP
    if not argv or argv[0] in ('-h', '--help'):
        sys.exit(__doc__)
    conf = cfg()
    if '--all' in argv:
        TOP = 10 ** 6
    opts = {'--before': None, '--outline': None, '--json': None}
    history, files, i, mode = [], [], 0, None
    while i < len(argv):
        a = argv[i]
        if a in opts:
            opts[a] = argv[i + 1]
            i += 2
            mode = None
            continue
        if a in ('--history', '--crossep'):
            mode = a
            i += 1
            continue
        if a == '--all':
            i += 1
            continue
        (history if mode else files).append(a)
        i += 1

    out, stats = [], OrderedDict()
    if '--crossep' in argv:
        paths = files + history
        body, st = sec_crossep(paths, conf)
        out += [f'跨期口头禅查重 · {len(paths)} 篇', ''] + section(8, '跨期', body)
        stats['跨期'] = st
        print('\n'.join(out).rstrip())
        if opts['--json']:
            Path(opts['--json']).write_text(json.dumps(stats, ensure_ascii=False, indent=1), encoding='utf-8')
        return 0

    if not files:
        sys.exit('要给一个稿子文件')
    src = files[0]
    kind, items = load_script(src)
    if not items:
        sys.exit(f'{Path(src).name} 里没读到口播。格式见 scripts/common.py')
    how = {'keyed': '按「键|文本」读', 'table': '读的是 Markdown 表格里的口播列', 'py': '读的是 lines.py', 'plain': '按纯文本读'}[kind]
    out += [f'人味检查 · {Path(src).name}（{how}）', '']

    body, st = sec_sentences(items)
    out += section(1, '句子', body); stats['句子'] = st
    body, st, _ = danzi.report(items, top=TOP)
    body.append('  单字是提示，不强制：单字和双字交替着用，重要的动作说完整')
    out += section(2, '单字', body); stats['单字'] = st
    if opts['--before']:
        _, before = load_script(opts['--before'])
        body, st = sec_yi(before, items)
        out += section(3, f'一和量词（对比 {Path(opts["--before"]).name}）', body); stats['一和量词'] = st
    body, st = sec_catch(items, conf)
    out += section(4, '口头禅', body); stats['口头禅'] = st
    body, st = sec_turn(items)
    out += section(5, '转折', body); stats['转折'] = st
    body, st, _ = polyphone.report(items, top=TOP)
    out += section(6, '多音字', body); stats['多音字'] = st
    body, st = sec_paragraphs(items, opts['--outline'])
    out += section(7, '段落', body); stats['段落'] = st
    if history:
        body, st = sec_crossep([src] + history, conf)
        out += section(8, '跨期', body); stats['跨期'] = st
    body, st = sec_flavor(kind, items, conf)
    out += section(9, '套话', body); stats['套话'] = st

    d = stats
    summary = (f'汇总：单字动词 {d["单字"]["单字动词"]} 处（每千字 {d["单字"]["单字动词每千字"]}），'
               f'同义口头禅 {d["口头禅"]["同义口头禅合计"]} 次，句首「可」{d["转折"]["句首可"]} 次 /「但是」{d["转折"]["但是"]} 次，'
               f'多音字要听 {d["多音字"]["多音字要听"]} 处，套话 {d["套话"]["套话"]} 处')
    out.append(summary)
    print('\n'.join(out))
    if opts['--json']:
        Path(opts['--json']).write_text(json.dumps(stats, ensure_ascii=False, indent=1), encoding='utf-8')
    return 1 if d['套话']['套话'] else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
