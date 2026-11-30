"""可选模块：给配乐和音效做个体检。要装 ffmpeg（命令行能跑 ffmpeg 和 ffprobe），Python 只用标准库。

用法：
  python3 scripts/audio_check.py 文件.wav [更多文件…] [--kind bed|sfx]

--kind 不写时按长度猜：10 秒以内当音效（sfx），更长的当配乐铺底（bed）。
量这些，后面是提醒线和它的来历（详见 reference/声音清单.md）：
  积分响度     LUFS。铺底母带的基准是 -20 LUFS，各段一样响，换段时不跳
  最大瞬时响度 LUFS。柔和音效每个文件校到 -30 LUFS 再摆，不按峰值拉响
  人声带       1 到 4 kHz 的能量占比（%）。铺底在这里越少越不抢人声，30 以上提醒
  3k以上       3 kHz 以上的能量占比（%）。柔和音效的规矩是这里几乎没有能量；5 以上提醒（这条线是本仓库暂定的，没有拿成片校过）
  起音毫秒     从包络升到峰值的 10% 到 90% 用了多久。音效不短于 8 毫秒，不然会「啪」的一下
  断掉秒       铺底中途响度掉到 -50 dBFS 以下的总秒数，开头 3 秒和结尾的淡出不算；4 秒以上提醒

没做的：拍子感、高频毛刺、循环感这几项要做频谱分析，标准库做太慢，这里不量。要量就用作者的剧组技能（juzu）里的 screen_beds。
"""
import array
import math
import re
import shutil
import subprocess
import sys


def run(cmd):
    return subprocess.run(cmd, capture_output=True, text=True, errors='ignore')


def duration(f):
    r = run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'default=nw=1:nk=1', f])
    return float(r.stdout.strip() or 0)


def loudness(f):
    """返回 (积分响度, 最大瞬时响度)。用 ffmpeg 的 ebur128。"""
    r = run(['ffmpeg', '-hide_banner', '-nostats', '-i', f, '-af', 'ebur128=framelog=info', '-f', 'null', '-'])
    I = re.findall(r'I:\s+(-?[\d.]+) LUFS', r.stderr)
    M = [float(x) for x in re.findall(r'M:\s*(-?[\d.]+)', r.stderr)]
    return (float(I[-1]) if I else float('nan')), (max(M) if M else float('nan'))


def rms_db(f, af=None):
    chain = (af + ',' if af else '') + 'astats=metadata=0'
    r = run(['ffmpeg', '-hide_banner', '-nostats', '-i', f, '-af', chain, '-f', 'null', '-'])
    v = re.findall(r'RMS level dB:\s*(-?[\d.]+|-inf)', r.stderr)
    if not v:
        return float('-inf')
    x = v[-1]   # 最后一个是 Overall
    return float('-inf') if x == '-inf' else float(x)


def share(f, af, full):
    d = rms_db(f, af)
    if d == float('-inf') or full == float('-inf'):
        return 0.0
    return 100 * 10 ** ((d - full) / 10)


def envelope(f, sr=16000, win_ms=1):
    """解码成单声道 16 位，算每 win_ms 毫秒的 RMS（dBFS）。"""
    r = subprocess.run(['ffmpeg', '-v', 'error', '-i', f, '-ac', '1', '-ar', str(sr), '-f', 's16le', '-'], capture_output=True)
    a = array.array('h')
    a.frombytes(r.stdout[: len(r.stdout) // 2 * 2])
    n = max(1, sr * win_ms // 1000)
    env = []
    for i in range(0, len(a) - n + 1, n):
        s = sum(x * x for x in a[i:i + n]) / n
        env.append(20 * math.log10(math.sqrt(s) / 32768 + 1e-9))
    return env


def attack_ms(f):
    env = envelope(f, win_ms=1)
    if not env:
        return float('nan')
    lin = [10 ** (d / 20) for d in env]
    peak = max(lin)
    i10 = next(i for i, v in enumerate(lin) if v >= 0.1 * peak)
    i90 = next(i for i, v in enumerate(lin) if v >= 0.9 * peak)
    return float(i90 - i10)


def gap_seconds(f):
    env = envelope(f, sr=8000, win_ms=100)
    run_, cut = 0, len(env)
    for i in range(len(env) - 1, -1, -1):        # 从后往前找最后一段连着 1 秒有声的地方，之后算淡出
        run_ = run_ + 1 if env[i] >= -50 else 0
        if run_ >= 10:
            cut = i + 10
            break
    body = env[30:cut]
    return sum(1 for d in body if d < -50) / 10


def check(f, kind=None):
    dur = duration(f)
    kind = kind or ('sfx' if dur <= 10 else 'bed')
    I, Mmax = loudness(f)
    full = rms_db(f)
    voice = share(f, 'highpass=f=1000:poles=2,highpass=f=1000:poles=2,lowpass=f=4000:poles=2,lowpass=f=4000:poles=2', full)
    hi = share(f, 'highpass=f=3000:poles=2,highpass=f=3000:poles=2', full)
    m = {'时长秒': round(dur, 2), '积分响度': round(I, 1), '最大瞬时响度': round(Mmax, 1), '人声带%': round(voice, 1), '3k以上%': round(hi, 1)}
    warn = []
    if kind == 'sfx':
        m['起音毫秒'] = attack_ms(f)
        if m['起音毫秒'] < 8:
            warn.append('起音太快，可能「啪」的一下')
        if hi > 5:
            warn.append('3 kHz 以上能量偏多，可能刺耳')
        if not math.isnan(Mmax) and abs(Mmax + 30) > 3:
            warn.append(f'最大瞬时响度离 -30 LUFS 差 {Mmax + 30:+.1f} LU，摆之前先校一下')
    else:
        m['断掉秒'] = gap_seconds(f)
        if voice > 30:
            warn.append('人声带能量偏多，会抢人声')
        if m['断掉秒'] >= 4:
            warn.append('中间断了')
        if not math.isnan(I) and abs(I + 20) > 2:
            warn.append(f'积分响度离 -20 LUFS 差 {I + 20:+.1f} LU，母带时拉齐')
    return kind, m, warn


def main(argv):
    files = [a for a in argv if not a.startswith('--') and a not in ('bed', 'sfx')]
    kind = argv[argv.index('--kind') + 1] if '--kind' in argv else None
    if not files:
        sys.exit(__doc__)
    if not (shutil.which('ffmpeg') and shutil.which('ffprobe')):
        sys.exit('没找到 ffmpeg / ffprobe。这个模块是可选的，装好 ffmpeg 再用。')
    bad = 0
    for f in files:
        k, m, warn = check(f, kind)
        print(f'{f}（按{"音效" if k == "sfx" else "铺底"}量）')
        print('  ' + '  '.join(f'{a} {b}' for a, b in m.items()))
        for w in warn:
            print(f'  提醒：{w}')
        bad += bool(warn)
    print(f'\n{len(files)} 个文件，{bad} 个有提醒。机器只做初筛，定下来靠耳朵。')


if __name__ == '__main__':
    main(sys.argv[1:])
