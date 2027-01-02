#!/usr/bin/env python3
"""한 번에 올리기 — 이 저장소에 모아 둔 번역 메모리·온톨로지 색인으로 콘텐츠 저장소마다
외국어판(en·zh·ja·ru·uz·vi)을 조립하고, 지식 색인(#kg)을 붙여 커밋·푸시한다.

필요: git, python3 (외부 패키지 없음). 푸시 권한이 있는 GitHub 로그인(집 컴퓨터) 또는 토큰.

  python3 tools/apply_to_repos.py                 # 전부 (이미 반영된 저장소는 바뀐 것이 없으면 건너뜀)
  python3 tools/apply_to_repos.py --only a,b,c    # 몇 곳만
  python3 tools/apply_to_repos.py --dry           # 커밋·푸시 없이 조립만 (work/ 아래에 결과)
  python3 tools/apply_to_repos.py --token-env GH_TOKEN   # 토큰으로 푸시 (Actions)

저장소마다 하는 일
  1. git clone --depth 1
  2. repos/<저장소>/kg/ 가 있으면 저장소 kg/ 로 복사하고 kg/reapply.py 로 원본(한국어) 페이지에 지식 색인을 붙임 (본문은 그대로)
  3. 언어팩(tools/langpack)과 번역 메모리(repos/<저장소>/tm/<언어>.json)로 extract → merge
  4. dist/ 결과(외국어판 6개·언어 전환이 붙은 한국어판·7개 언어 README)를 저장소에 덮어씀
  5. 유실 검사(tools/loss_guard.py): 자동 작업 전에 있던 내용이 하나라도 사라졌으면 그 저장소만 '멈춤'으로 두고 올리지 않음
     (정말 지워도 되는 경우만 --allow-loss 저장소이름)
     저장소에 tools/sync_library.py 가 있으면 1과 2 사이에(새 그림 더하기), tools/build_manga.py 가 있으면 5 바로 앞에(만화 다시 넣기) 부른다
  6. 커밋 작성자·커미터 adminmrobo <sangsun.ahn@gmail.com>, 메시지 한 줄 → push
결과 기록: work/apply_log.json (저장소별 상태·번역 없는 문장 수)
"""
import argparse, glob, json, os, re, shutil, subprocess, sys, datetime

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OWNER = 'adminmrobo'
NAME, EMAIL = 'adminmrobo', 'sangsun.ahn@gmail.com'
LANGS = ['en', 'zh', 'ja', 'ru', 'uz', 'vi']


def run(cmd, cwd=None, check=True):
    r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, encoding='utf-8', errors='replace')
    if check and r.returncode:
        raise RuntimeError('%s\n%s' % (' '.join(cmd), (r.stdout + r.stderr)[-1500:]))
    return r


def git(args, cwd, check=True):
    return run(['git', '-c', 'user.name=' + NAME, '-c', 'user.email=' + EMAIL] + args, cwd, check)


# 번역판 전용 줄바꿈 보정 — 긴 외국어 낱말이 휴대폰 화면 밖으로 밀리지 않게 (한국어 원본에는 넣지 않음)
WRAP_CSS = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'i18n_wrap.html'), encoding='utf-8').read().strip()


def apply_patches(d, name):
    """patches/<저장소>.json 의 원본(한국어) 고치기를 적용한다. 이미 고쳐져 있으면 건너뛴다(몇 번 다시 올려도 같음)."""
    f = os.path.join(ROOT, 'patches', name + '.json')
    if not os.path.exists(f):
        return 0
    n = 0
    for p in json.load(open(f, encoding='utf-8')):
        fp = os.path.join(d, p['file'])
        if not os.path.exists(fp):
            print('  고치기 건너뜀(파일 없음):', p['file']); continue
        t = open(fp, encoding='utf-8').read()
        if p['replace'] in t:
            pass
        elif t.count(p['find']) == 1:
            open(fp, 'w', encoding='utf-8').write(t.replace(p['find'], p['replace'], 1)); n += 1
        else:
            print('  고치기 건너뜀(원문이 바뀜):', p['file'], p.get('why', ''))
    if n:
        print('  원본 고치기', n, '건')
    return n


def fix_cur(d):
    """저장소가 직접 만든 번역판의 언어 전환 설정이 '현재 언어 = ko'로 잘못 남아 있으면(자기 자신으로 계속 이동) 그 파일의 언어로 바로잡는다."""
    n = 0
    for f in glob.glob(os.path.join(d, '**', '*.html'), recursive=True):
        if '/.git/' in f or '/.lp_tmp/' in f:
            continue
        rel = os.path.relpath(f, d)
        m = re.search(r'\.(en|zh|ja|uz|ru|vi)\.html$', rel) or re.search(r'(?:^|/)(en|zh|ja|uz|ru|vi)/[^/]+\.html$', rel)
        if not m:
            continue
        t = open(f, encoding='utf-8', errors='ignore').read()
        if '<!-- i18n:switcher -->' not in t or '"cur": "%s"' % m.group(1) in t:
            continue
        t2 = re.sub(r'"cur": "\w+"', '"cur": "%s"' % m.group(1), t, count=1)
        if t2 != t:
            open(f, 'w', encoding='utf-8').write(t2); n += 1
    if n:
        print('  언어 전환 설정 바로잡음:', n, '쪽')


def make_ext(d, ext):
    """바깥 스크립트(assets/*.js)의 한국어 화면 글을 사전(ext_ui.json)으로 바꾼 언어별 사본 이름.<언어>.js 를 만든다."""
    import importlib.util
    spec = importlib.util.spec_from_file_location('kgxi', os.path.join(HERE, 'kgx_i18n.py'))
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    for js in ext.get('files', []):
        f = os.path.join(d, js)
        if not os.path.exists(f):
            continue
        src = open(f, encoding='utf-8').read()
        for L in LANGS:
            open(f[:-3] + '.%s.js' % L, 'w', encoding='utf-8').write(m.localize(src, ext.get('dict', {}).get(L, {})))


def make_kgx(files):
    """kg/kgx.js 의 한국어 화면 글을 tools/kgx_ui.json 사전으로 바꾼 언어별 사본을 만든다(조회 열쇠는 그대로)."""
    sys.path.insert(0, os.path.join(HERE, 'langpack'))
    os.environ.setdefault('LANGPACK_NO_CONFIG', '1')
    import importlib.util
    spec = importlib.util.spec_from_file_location('lpfun', os.path.join(HERE, 'kgx_i18n.py'))
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    ui = json.load(open(os.path.join(HERE, 'kgx_ui.json'), encoding='utf-8'))
    for f in files:
        src = open(f, encoding='utf-8').read()
        for L in LANGS:
            open(f[:-3] + '.%s.js' % L, 'w', encoding='utf-8').write(m.localize(src, ui.get(L, {}), L))


def copy_kg(src, dst):
    """지식 색인 사본을 저장소에 넣는다. 저장소의 JSON 항목이 더 많으면(나중에 장을 더한 경우) 저장소 것을 그대로 둔다."""
    def size(f):
        try:
            v = json.load(open(f, encoding='utf-8'))
        except Exception:
            return -1
        return sum(len(a) for a in v.values() if isinstance(a, (list, dict))) if isinstance(v, dict) else len(v) if isinstance(v, list) else 0
    kept = []
    for r, _, fs in os.walk(src):
        for f in fs:
            s = os.path.join(r, f); t = os.path.join(dst, os.path.relpath(s, src))
            if f.endswith('.json') and os.path.exists(t) and size(t) > size(s):
                kept.append(os.path.relpath(t, dst)); continue
            os.makedirs(os.path.dirname(t), exist_ok=True)
            shutil.copy(s, t)
    if kept:
        print('  지식 색인: 저장소 쪽이 더 새것이라 그대로 둠', len(kept), kept[:4], flush=True)


def run_hook(d, script):
    """저장소가 스스로 가진 갱신 도구를 부른다. 없으면 건너뛴다. 실패하면 그 저장소는 '실패'로 기록되고 올라가지 않는다."""
    if not os.path.exists(os.path.join(d, script)):
        return False
    r = run([sys.executable, script], d)
    print('  ' + script + ':', ' / '.join(r.stdout.strip().splitlines()[:5])[:300], flush=True)
    for c in glob.glob(os.path.join(d, 'tools', '__pycache__')):
        if not git(['ls-files', 'tools/__pycache__'], d).stdout.strip():
            shutil.rmtree(c)
    return True


class Loss(Exception):
    """자동 작업이 원래 내용을 지웠다 — 올리지 않고 멈춘다."""


def apply_one(name, work, token, dry, allow_loss=False):
    pkg = os.path.join(ROOT, 'repos', name)
    os.makedirs(pkg, exist_ok=True) if False else None
    d = os.path.join(work, name)
    if os.path.isdir(d):
        shutil.rmtree(d)
    url = 'https://github.com/%s/%s.git' % (OWNER, name)
    if token:
        url = 'https://x-access-token:%s@github.com/%s/%s.git' % (token, OWNER, name)
    git(['clone', '-q', '--filter=blob:none', url, d], work)   # 예전 번역을 찾아야 하므로 기록은 모두, 내용은 필요할 때만
    did = []
    # 1-1. 리뷰 지적 등 원본 고치기 (번역보다 먼저 — 고친 문장이 번역판에도 들어가게)
    if apply_patches(d, name):
        did.append('원본 고치기')
    sys.path.insert(0, HERE)
    import loss_guard
    # 1-2. 그림 모음 저장소: 원본 저장소에 새로 생긴 그림을 먼저 더한다 (번역판에도 새 그림이 함께 들어가게)
    if run_hook(d, 'tools/sync_library.py'):
        did.append('새 그림 반영')
    before = loss_guard.snapshot(d)   # 자동 작업 전 모습 (끝나고 줄어든 것이 있는지 비교)
    # 2. 지식 색인
    if os.path.isdir(os.path.join(pkg, 'kg')):
        copy_kg(os.path.join(pkg, 'kg'), os.path.join(d, 'kg'))
        run([sys.executable, 'kg/reapply.py', '.'], d)
        did.append('지식 색인')
    # 3. 외국어판
    stat = {}
    cfgp = os.path.join(pkg, 'config.json')
    if os.path.exists(cfgp):
        lp = os.path.join(d, '.lp_tmp')
        shutil.copytree(os.path.join(HERE, 'langpack'), lp)
        shutil.copy(cfgp, os.path.join(lp, 'config.json'))
        _c = json.load(open(os.path.join(lp, 'config.json'), encoding='utf-8')); _c['distDir'] = 'dist_lp_tmp'
        json.dump(_c, open(os.path.join(lp, 'config.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        for L in LANGS:
            t = os.path.join(pkg, 'tm', L + '.json')
            if os.path.exists(t):
                os.makedirs(os.path.join(lp, 'work', L), exist_ok=True)
                shutil.copy(t, os.path.join(lp, 'work', L, 'tm.json'))
        # 지식 색인 패널 화면 글(kg/kgx.js): 언어별 사본 kg/kgx.<언어>.js 를 만들고, 번역판이 그 사본을 읽게 한다
        kgx_files = [f for f in glob.glob(os.path.join(d, '**', 'kgx.js'), recursive=True) if '/langpack/' not in f and '/.lp_tmp/' not in f]
        if kgx_files:
            make_kgx(kgx_files)
            cfg = json.load(open(os.path.join(lp, 'config.json'), encoding='utf-8'))
            pr = cfg.setdefault('postReplace', {})
            for L in LANGS:
                pr.setdefault(L, [])
                if ['kgx.js"', 'kgx.%s.js"' % L] not in pr[L]:
                    pr[L].append(['kgx.js"', 'kgx.%s.js"' % L])
            json.dump(cfg, open(os.path.join(lp, 'config.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        # 번역판 전용 보정: (1) 줄바꿈 스타일 (2) 바깥 스크립트 언어별 사본
        cfg = json.load(open(os.path.join(lp, 'config.json'), encoding='utf-8'))
        pr = cfg.setdefault('postReplace', {})
        ext = json.load(open(os.path.join(pkg, 'ext_ui.json'), encoding='utf-8')) if os.path.exists(os.path.join(pkg, 'ext_ui.json')) else {}
        if ext:
            make_ext(d, ext)
        # 바깥 JSON(그림 목록 등)의 글: 언어별 사전 파일을 만든다 (원본 JSON은 그대로)
        ddp = os.path.join(pkg, 'data_dict.json')
        if os.path.exists(ddp):
            sys.path.insert(0, HERE)
            import data_dict
            tms = {L: json.load(open(os.path.join(pkg, 'tm', L + '.json'), encoding='utf-8')) for L in LANGS if os.path.exists(os.path.join(pkg, 'tm', L + '.json'))}
            print('  그림 목록 사전, 번역 없음:', data_dict.write(d, json.load(open(ddp, encoding='utf-8')), tms))
            did.append('그림 목록 사전')
        for L in LANGS:
            pr.setdefault(L, [])
            if ['</head>', WRAP_CSS + '</head>'] not in pr[L]:
                pr[L].append(['</head>', WRAP_CSS + '</head>'])
            for js in ext.get('files', []):
                pair = [os.path.basename(js) + '"', os.path.basename(js)[:-3] + '.%s.js"' % L]
                if pair not in pr[L]:
                    pr[L].append(pair)
        json.dump(cfg, open(os.path.join(lp, 'config.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        run([sys.executable, '.lp_tmp/langpack.py', 'extract'], d)
        m = run([sys.executable, '.lp_tmp/langpack.py', 'merge'], d)
        for line in m.stdout.splitlines():
            if line.startswith('merge ') and '번역 없음' in line:
                p = line.split()
                stat.setdefault(p[1], 0)
                try:
                    stat[p[1]] += int(line.split('번역 없음')[1].split()[0])
                except ValueError:
                    pass
        dist = os.path.join(d, 'dist_lp_tmp')
        # 번역 지키기: 번역 메모리에 없어 한국어로 남은 글은 저장소의 예전 외국어판 번역으로 채운다 (이미 있던 번역을 덮지 않게)
        import keep_translated
        kept, left = 0, []
        for f in sorted(glob.glob(os.path.join(dist, '**', '*.html'), recursive=True)):
            rel = os.path.relpath(f, dist).replace(os.sep, '/')
            if not loss_guard.is_lang(rel):
                continue
            ko_rel = loss_guard.origin(rel)
            ko = os.path.join(d, ko_rel)
            if not os.path.exists(ko):
                continue
            L = re.search(r'(?:\.|^|/)(en|zh|ja|ru|uz|vi)(?:\.html$|/)', rel).group(1)
            new = open(f, encoding='utf-8').read()
            t, n, rest = keep_translated.fill(d, rel, ko_rel, new, open(ko, encoding='utf-8').read(), L)
            if t != new:
                open(f, 'w', encoding='utf-8').write(t)
            kept += n
            left += ['%s: %s' % (rel, s[:60]) for s in rest]
        if kept or left:
            print('  예전 번역으로 채움 %d · 아직 한국어 %d %s' % (kept, len(left), left[:3]), flush=True)
        stat['kept'], stat['korean_left'] = kept, left[:60]
        for f in glob.glob(os.path.join(dist, '**', '*'), recursive=True):
            if os.path.isfile(f):
                dst = os.path.join(d, os.path.relpath(f, dist))
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                shutil.copy(f, dst)
        shutil.rmtree(dist)
        shutil.rmtree(lp)
        did.append('외국어판 6개 언어')
    # 4. 이미 몇 개 언어가 있던 저장소: 빠진 언어만 더하기 (partial/<저장소>)
    part = os.path.join(ROOT, 'partial', name)
    if os.path.isdir(part):
        kf = [f for f in glob.glob(os.path.join(d, '**', 'kgx.js'), recursive=True) if '/langpack/' not in f and '/.lp_tmp/' not in f]
        if kf:
            make_kgx(kf)   # 새로 만드는 언어판도 색인 패널을 자기 언어로
        r = run([sys.executable, os.path.join(HERE, 'add_langs.py'), d, part], check=True)
        fix_cur(d)
        did.append('빠진 언어(' + ','.join(json.load(open(os.path.join(part, 'config.json')))['langs']) + ')')
        stat['added'] = r.stdout.strip()[-300:]
    # 5. 번역판이 없는 쪽으로 가면: 404 대신 그 언어로 안내(한국어 원본·그 언어 목차 링크)
    if os.path.exists(cfgp) or os.path.isdir(part):
        f404 = os.path.join(d, '404.html')
        if not os.path.exists(f404) or 'ahnboat-i18n-404' in open(f404, encoding='utf-8', errors='ignore').read():
            shutil.copy(os.path.join(HERE, '404.html'), f404)
    # 6. 그림 픽셀 깨짐 보정(px-fix v1): 새로 만든 번역판·404를 포함해 보정 코드가 빠진 페이지에 다시 넣는다
    sys.path.insert(0, HERE)
    import pxfix
    if pxfix.sweep(d):
        did.append('그림 보정')
    # 6-1. 저자 이름 고정: 번역판·README의 이름을 모두 Ahn Sangsun으로 (예전 번역을 되살린 글까지)
    if os.path.exists(cfgp) or os.path.isdir(part):
        sys.path.insert(0, os.path.join(HERE, 'langpack'))
        import author_name
        n = author_name.fix_dir(d)
        if n:
            print('  저자 이름 바로잡음:', n, '개 파일', flush=True)
    # 6-2. 만화 대시보드: 조립한 외국어판에 언어마다 준비된 만화 글·그림을 다시 넣는다
    if run_hook(d, 'tools/build_manga.py'):
        did.append('만화 대시보드')
    # 7. 유실 검사: 줄어든 내용이 있으면 커밋하지 않는다
    lost = loss_guard.compare(before, d)
    if lost:
        print(loss_guard.report(lost), flush=True)
        if not allow_loss:
            raise Loss(loss_guard.report(lost))
        print('  --allow-loss 로 허용되어 계속함')
    if not git(['status', '--porcelain'], d).stdout.strip():
        return {'state': '바뀐 것 없음', 'missing': stat}
    if dry:
        return {'state': '조립만(dry)', 'missing': stat, 'files': len(git(['status', '--porcelain'], d).stdout.splitlines())}
    git(['add', '-A'], d)
    git(['commit', '-q', '-m', ' · '.join(did) + ' 추가 (ahnboat_translations)'], d)
    git(['push', '-q', 'origin', 'HEAD'], d)
    sha = git(['rev-parse', '--short', 'HEAD'], d).stdout.strip()
    shutil.rmtree(d)
    return {'state': '올림', 'commit': sha, 'missing': stat}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--only')
    ap.add_argument('--dry', action='store_true')
    ap.add_argument('--token-env')
    ap.add_argument('--allow-loss', default='', help='유실 검사에 걸려도 올릴 저장소 (쉼표로)')
    ap.add_argument('--work', default=os.path.join(ROOT, 'work'))
    a = ap.parse_args()
    token = (os.environ.get(a.token_env) or '').strip() or None if a.token_env else None
    os.makedirs(a.work, exist_ok=True)
    names = sorted(set(os.listdir(os.path.join(ROOT, 'repos'))) | (set(os.listdir(os.path.join(ROOT, 'partial'))) if os.path.isdir(os.path.join(ROOT, 'partial')) else set()))
    if a.only:
        want = set(a.only.split(','))
        names = [n for n in names if n in want]
    logp = os.path.join(a.work, 'apply_log.json')
    log = json.load(open(logp, encoding='utf-8')) if os.path.exists(logp) else {}
    run_fail = 0
    for i, n in enumerate(names, 1):
        try:
            res = apply_one(n, a.work, token, a.dry, n in a.allow_loss.split(','))
        except Loss as e:
            res = {'state': '멈춤', 'error': str(e)[:3000]}
            shutil.rmtree(os.path.join(a.work, n), ignore_errors=True)
        except Exception as e:
            res = {'state': '실패', 'error': str(e)[-800:]}
        res['at'] = datetime.datetime.now().isoformat(timespec='seconds')
        log[n] = res
        json.dump(log, open(logp, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        if res['state'] in ('실패', '멈춤'):
            run_fail += 1
        print('[%d/%d] %s — %s%s' % (i, len(names), n, res['state'],
              (' ' + str(res.get('error', ''))[-200:].replace('\n', ' ')) if res['state'] == '실패' else ''), flush=True)
    c = {}
    for v in log.values():
        c[v['state']] = c.get(v['state'], 0) + 1
    print('끝:', c, '— 기록', logp)
    if run_fail:
        print('이번 실행에서 %d곳 실패·멈춤 (멈춤 = 내용이 줄어들어 올리지 않음)' % run_fail)
        sys.exit(1)


if __name__ == '__main__':
    main()
