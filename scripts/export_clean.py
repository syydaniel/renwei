"""导出一份可以公开的干净版：  python3 scripts/export_clean.py <目标目录> [额外要搜的词…]
复制 skill 目录，去掉本机配置（config.json）、你自己的内容（表达库、我的多音字、念稿版）、本机素材（local/）、依赖和缓存；
然后逐个文件搜个人路径、邮箱、音频文件、密钥样式的字符串，有一处就报错。只导出，不提交、不推送。
目标可以是上次导出过的文件夹：里面的 .git、.github、README.md、LICENSE 不动，别的换成新的。
有哪个文件不是上次导出来的，或者导出以后改过，就停下来告诉你，不删。"""
import hashlib, json, re, shutil, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from common import SKILL, cfg

assert len(sys.argv) > 1, __doc__
D = Path(sys.argv[1]).expanduser().resolve()
extra = [w for w in sys.argv[2:]]          # 额外要搜的词（比如自己的名字、账号名）
KEEP = ('.git', '.github', 'README.md', 'LICENSE')   # 仓库自己的文件：目标里已经有就留着
LIST = '.导出清单.json'                                # 记下这次导出了哪些文件、内容是什么，下次好认
sha = lambda p: hashlib.sha1(p.read_bytes()).hexdigest()
same = lambda a, b: a.exists() and a.samefile(b)
if same(D, SKILL) or any(same(q, SKILL) for q in D.parents) or any(same(D, q) for q in SKILL.parents):
    sys.exit(f'不能导到 {D}：它就是这个 skill 自己，或者在它里面、把它包在里面，会删到原件。换一个外面的空文件夹。')
if D.exists():
    last = json.loads((D / LIST).read_text(encoding='utf-8')) if (D / LIST).exists() else {}
    odd = []
    for p in sorted(D.rglob('*')):
        r = p.relative_to(D)
        if r.parts[0] in KEEP or r.name in (LIST, '.DS_Store') or '__pycache__' in r.parts: continue
        if p.is_symlink() or not p.is_dir():
            if p.is_symlink() or last.get(r.as_posix()) != sha(p): odd.append(str(r))
    if odd:
        sys.exit(f'{D} 里有 {len(odd)} 个文件不是上次导出来的，或者导出以后改过，不敢删：\n  ' + '\n  '.join(odd[:10])
                 + ('\n  ……' if len(odd) > 10 else '') + f'\n确认都不要了，就自己先清掉（{"、".join(KEEP)} 不用动），再导一次。')
    for p in D.iterdir():
        if p.name in KEEP: continue
        shutil.rmtree(p) if p.is_dir() else p.unlink()
D.mkdir(parents=True, exist_ok=True)
# 不公开的东西，和 .gitignore 对着写；templates/ 里那份同名的表达库是模板，要带上，所以「我的表达库.md」只在最外层跳过
skip = shutil.ignore_patterns('.git', 'config.json', 'local', 'node_modules', '__pycache__', '.DS_Store', '*.pyc', '.cache', 'out',
                              '我的多音字.md', 'private_words*', '*_念稿版.txt', '*.json.out', LIST)
drop = skip(SKILL, [p.name for p in SKILL.iterdir()]) | {'我的表达库.md', Path(cfg().get('expression_library') or '').name}
for p in SKILL.iterdir():
    if p.name in drop or (p.name in KEEP and (D / p.name).exists()): continue
    (shutil.copytree(p, D / p.name, ignore=skip) if p.is_dir() else shutil.copyfile(p, D / p.name))
out = {p.relative_to(D).as_posix(): sha(p) for p in sorted(D.rglob('*')) if p.is_file() and p.relative_to(D).parts[0] not in KEEP}
(D / LIST).write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding='utf-8')

pats = [(r'/Users/[A-Za-z0-9_.-]+', '个人路径'), (r'/home/[a-z][A-Za-z0-9_.-]+/', '个人路径'), (r'[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.(?:com|net|org|cn|io)\b', '邮箱'),
        (r'(?:sk|pk|ghp|gho|xox[bp])[-_][A-Za-z0-9_-]{16,}', '密钥'), (r'(?i)(?:api[_-]?key|secret|token|password)\s*[:=]\s*["\'][^"\']{8,}["\']', '密钥')]
pats += [(re.escape(w), '指定的词') for w in extra]
allow_mail = {'noreply@anthropic.com'}
bad, n = [], 0
for p in sorted(D.rglob('*')):
    if '.git' in p.parts or p.name == LIST or not p.is_file(): continue
    n += 1
    if p.suffix.lower() in ('.wav', '.mp3', '.m4a', '.flac', '.npy', '.mp4', '.mov'):
        bad.append(f'{p.relative_to(D)}：音视频文件不该在公开版里'); continue
    if p.suffix.lower() in ('.otf', '.ttf', '.woff2', '.png', '.jpg'): continue
    try: txt = p.read_text()
    except UnicodeDecodeError: continue
    for pat, what in pats:
        for m in re.finditer(pat, txt):
            if m.group(0) in allow_mail: continue
            bad.append(f'{p.relative_to(D)}：{what} {m.group(0)[:60]}')
print(f'导出 {n} 个文件 → {D}')
if bad:
    print('不干净，下面这些要处理：'); [print('  ', b) for b in bad]; sys.exit(1)
print('检查通过：没有个人路径、邮箱、音视频文件和密钥样式的字符串。')
