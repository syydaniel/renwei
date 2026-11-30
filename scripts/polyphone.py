"""多音字：标出容易念错的字，再写一份「念稿版」。字幕照用原稿，念稿版交给克隆声音去念。只用标准库。

用法：
  python3 scripts/polyphone.py 稿子.txt              只报告，不写文件
  python3 scripts/polyphone.py 稿子.txt --write      另外写出 稿子_念稿版.txt（和原稿同一个文件夹）
  python3 scripts/polyphone.py 稿子.txt --out 路径    念稿版写到指定的地方

做两件事：
  1. 替换：按 reference/多音字表.md（和同一个文件夹里的 我的多音字.md，如果有）里的「字幕写法 → 念稿写法」，
     在每一句里找，长的词先换。念稿版里是换过的字，原稿不动。
  2. 提醒：表里没有、但看上去可能念成不常见读音的地方，按下面 RULES 里的规则找出来，列成「要听」。
     这些规则只是常见搭配，没有覆盖全部情况；没被列出来的多音字，模型多半按最常见的读音念。

念稿版的格式：原稿是「键|文本」就照样写「键|文本」；原稿是 Markdown 表格或纯文本，就写成「键|念稿文本」一行一句。
"""
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from common import SKILL, load_script  # noqa: E402

# (字, 正则, 可能的读音, 说明)。正则命中、又没被表里的替换盖住的，就列出来让人听。
RULES = [
    ('行', r'(?:[一哪这那每各同本外内改隔排])行(?![为动走驶程李人使进政星军])|行(?:业|情|家|列|当)|银行|动画行', 'háng', '行业、这一行、改一行'),
    ('长', r'长(?:大|出|成|在|高|个|了|得|胖|势|相|辈|老|官|子|孙|进|满)|成长|生长|增长|助长|滋长|疯长|涨长|家长|校长|部长|市长|县长|班长|组长|队长|院长|董事长|厂长|局长|处长|社长|会长|站长', 'zhǎng', '长大、成长；时长、很长念 cháng'),
    ('长', r'时长|时间一长', 'cháng', '时长也被念错过'),
    ('重', r'重(?:新|复|来|叠|写|做|启|建|演|逢|申|返|回|组|播|看|配|读|置|装|算|跑|排|拍|录|生|现|温|整|设|开)', 'chóng', '重新、重复、重做'),
    ('还', r'(?:归|偿|退|返|借|欠|要|得|去|先|没)还(?=[钱款债给回了，。])|还(?:钱|款|债|贷|清|原|击|手|嘴|房贷|车贷|信用卡|利息|贷款)', 'huán', '还钱、归还、还原'),
    ('量', r'量(?:了|一下|一量|过|到|出|着|完|体温|血压|尺寸)|(?:去|再|先|也|都|自己|拿尺子)量', 'liáng', '测量、量一下；数量、质量念 liàng'),
    ('差', r'差(?:不多|点|一点|劲|远|得|在|个|几|一|了|不了)|(?:就|只|还|也|才|不)差', 'chà', '差不多、就差；差别、误差念 chā'),
    ('差', r'出差|差事|差遣|差使|公差|当差', 'chāi', ''),
    ('调', r'调(?:节|整|好|亮|暗|低|高|一|了|多少|参|色|音|皮|和|解|试|教|味|匀|配)|空调|协调|失调|微调|单调|烹调', 'tiáo', '调节、调整；调查、语调念 diào'),
    ('转', r'(?:自|公|旋|打|绕着.{0,4})转|转(?:圈|一圈|了一圈|动|速|盘|椅|悠|台|轴)', 'zhuàn', '转圈、自转；转变、转发念 zhuǎn'),
    ('空', r'(?:有|没|抽|留|填|空|闲|留好)空|空(?:闲|出|白|格|隙|当|位|缺|地方)', 'kòng', '有空、空出来'),
    ('干', r'干(?:活|点|嘛|啥|什么|了|部|掉|事|劲|吗|过|完|成|得|不)|(?:能|苦|实|蛮|硬|单|巧|肯|会|想|在|要|去|来|别|不)干', 'gàn', '干活、能干；干净、干燥念 gān'),
    ('当', r'当(?:成|作|做|真|回事|本钱|理由|铺|年)|(?:上|恰|适|妥|稳|勾|典|顶)当', 'dàng', '当成、恰当；当时、应当念 dāng'),
    ('数', r'数(?:一数|不清|不过来|得着|了|到|着|落|数|一下|过)|(?:屈指可|细|历|点|清)数', 'shǔ', '数一数、数不清；数字念 shù'),
    ('觉', r'(?:睡|补|午|一|觉)觉', 'jiào', '睡觉、补觉；觉得念 jué'),
    ('弹', r'弹(?:琴|回|起|跳|性|簧|奏|出|开|一下)|(?:反|回|动|乱)弹|让.{0,2}弹', 'tán', '弹回、弹琴；子弹、弹幕念 dàn'),
    ('系', r'系(?:着|上|好|紧|鞋带|领带|安全带)', 'jì', '系鞋带；关系念 xì'),
    ('处', r'(?:[零一二两三四五六七八九十百几多每各]|到|好|坏|益|长|短|难|妙|痛|用|住|远|近|深|高|此|别|何|某)处', 'chù', '好处、到处、几处；处理、相处念 chǔ'),
    ('得', r'(?:就|还|也|都|总|可|你|我|他|她|它|们|人|先|又|才|必须|非)得(?=[去来要把先再花做写改说跟给用等找想跑走赶靠是有在多还交])', 'děi', '没有同音字可换，只能听'),
]


def _tables():
    """读多音字表。返回 [(字幕写法, 念稿写法, 读音)…]，长的在前。"""
    out = []
    for p in (SKILL / 'reference' / '多音字表.md', SKILL / 'reference' / '我的多音字.md'):
        if not p.exists():
            continue
        for line in p.read_text(encoding='utf-8').splitlines():
            if not line.startswith('|'):
                continue
            cells = [c.strip() for c in line.strip().strip('|').split('|')]
            if len(cells) < 2 or cells[0] in ('字幕写法', '') or set(cells[0]) <= set('-: '):
                continue
            out.append((cells[0], cells[1], cells[2] if len(cells) > 2 else ''))
    seen, uniq = set(), []
    for row in sorted(out, key=lambda r: -len(r[0])):
        if row[0] not in seen:
            seen.add(row[0])
            uniq.append(row)
    return uniq


def convert(text, table):
    """返回 (念稿文本, [(字幕写法, 念稿写法, 读音, 下标)…], 被替换盖住的下标集合)。长的词先换，换过的位置不再换。"""
    taken = [False] * len(text)
    subs = []
    for a, b, py in table:
        start = 0
        while True:
            i = text.find(a, start)
            if i < 0:
                break
            if not any(taken[i:i + len(a)]):
                subs.append((a, b, py, i))
                for j in range(i, i + len(a)):
                    taken[j] = True
            start = i + 1
    out, pos = [], 0
    for a, b, py, i in sorted(subs, key=lambda s: s[3]):
        out.append(text[pos:i])
        out.append(b)
        pos = i + len(a)
    out.append(text[pos:])
    covered = {j for j, t in enumerate(taken) if t}
    return ''.join(out), sorted(subs, key=lambda s: s[3]), covered


def flags(text, covered):
    """表没盖住、又命中 RULES 的地方。返回 [(字, 读音, 说明, 下标)…]，同一个下标只报一次。"""
    out, seen = [], set()
    for ch, pat, py, note in RULES:
        for m in re.finditer(pat, text):
            for j in range(m.start(), m.end()):
                if text[j] == ch and j not in covered and j not in seen:
                    seen.add(j)
                    out.append((ch, py, note, j))
    return sorted(out, key=lambda f: f[3])


def snippet(t, i, width=8):
    a, b = max(0, i - width), min(len(t), i + width + 1)
    return ('…' if a else '') + t[a:i] + '【' + t[i] + '】' + t[i + 1:b] + ('…' if b < len(t) else '')


def analyse(items):
    """items 是 [(键, 文本, 章节)…]。返回 (念稿版 [(键, 念稿文本)…], 替换列表, 提醒列表)。"""
    table = _tables()
    spoken, all_subs, all_flags = [], [], []
    for k, t, _ in items:
        new, subs, covered = convert(t, table)
        spoken.append((k, new))
        all_subs += [(k, a, b, py) for a, b, py, _ in subs]
        all_flags += [(k, ch, py, note, snippet(t, i)) for ch, py, note, i in flags(t, covered)]
    return spoken, all_subs, all_flags


def report(items, top=12):
    spoken, subs, fl = analyse(items)
    lines = [f'多音字：表里替换 {len(subs)} 处，要用耳朵听 {len(fl)} 处']
    for k, a, b, py in subs[:top]:
        lines.append(f'  换  {k:6s} {a} → {b}（{py}）')
    if len(subs) > top:
        lines.append(f'  ……另有 {len(subs) - top} 处替换')
    for k, ch, py, note, snip in fl[:top]:
        lines.append(f'  听  {k:6s} {snip}  {ch} 可能念 {py}' + (f'（{note}）' if note else ''))
    if len(fl) > top:
        lines.append(f'  ……另有 {len(fl) - top} 处要听')
    if fl:
        lines.append('  表里没有的词，确认读音以后可以在 reference/多音字表.md 加一行，下次自动换')
    return lines, {'多音字替换': len(subs), '多音字要听': len(fl)}, spoken


def main(argv):
    args = [a for a in argv if not a.startswith('--')]
    if not args:
        sys.exit(__doc__)
    src = Path(args[0])
    kind, items = load_script(src)
    lines, _, spoken = report(items, top=10 ** 6)
    print('\n'.join(lines))
    out = None
    if '--out' in argv:
        out = Path(argv[argv.index('--out') + 1])
    elif '--write' in argv:
        out = src.with_name(src.stem + '_念稿版.txt')
    if out:
        out.write_text('\n'.join(f'{k}|{t}' for k, t in spoken) + '\n', encoding='utf-8')
        print(f'\n念稿版已写到 {out.name}（{len(spoken)} 句）。字幕照用原稿，念稿版只给配音用。')


if __name__ == '__main__':
    main(sys.argv[1:])
