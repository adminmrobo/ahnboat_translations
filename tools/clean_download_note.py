#!/usr/bin/env python3
"""내려받기 안내 문구 정리 — 지식 색인 꾸러미의 "…에서는 .txt가 붙습니다" 안내와 그 전용 코드를 저장소마다 뺀다.

  python3 tools/clean_download_note.py --dry              # 세어 보기만 (올리지 않음)
  python3 tools/clean_download_note.py                    # 전부 고치고 올림 (이미 고친 곳은 건너뜀)
  python3 tools/clean_download_note.py --only a,b         # 몇 곳만
  python3 tools/clean_download_note.py --token-env GH_TOKEN   # 토큰으로 올림 (Actions)

바꾸는 것은 안내 문단 하나와 내려받기 함수뿐이다. 코드 모양이 다르면 함수는 두고 안내만 뺀다.
저장소마다 그때의 최신 판을 새로 받아서 고치므로 다른 작업을 덮어쓰지 않는다.
커밋 작성자·커미터: adminmrobo <sangsun.ahn@gmail.com>. 기록: work/clean_log.json
"""
import argparse, json, os, pathlib, re, shutil, subprocess, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
NAME, EMAIL = 'adminmrobo', 'sangsun.ahn@gmail.com'
MSG = '내려받기 안내 문구 정리와 내려받기 코드 단순화'
REPOS = """
AI_Model_Review
AI_Model_Review_Fruit_fly_special
AI_for_cement_produce
AI_image_classification
Automate_prompt_lab
CNN-neural-network-tutorial
DL_model_hiring_committee
Data_visuialization_lecture_lab
Distance-metrics-tutorial
Dropout-neural-network-tutorial
Fish_Market_Data_Machine_Learning
Gen_AI_Hannam_univ
LLM_evaluation
LLM_summary_note
LoRA-fine-tuning-tutorial
ML_00_Algorithm-family-build_01
ML_00_Algorithm-family-build_02
ML_00_Algorithm-family-build_03
ML_model_hiring_committee
Over_fitting_lab
Recursive-Self-Improvement
Regression_ridge_lasso
Reinforcement-Learning-lab_project_01
Stochastic_labs
Tokenization-BPE-tutorial
adminmrobo-lhopital_lab
adminmrobo-structure_first_drawing_lab
agentic_ai_crash_guide
aging_ai_labor_research
ahns_rewards_lab
ai_crime_lab
ai_cube_lab
ai_in_3d
ai_rendering
ai_series_03
ai_text_read_ability
air_flow_lab
ax_for_product_lab
ax_for_ulsan_lab
backprop_lab
basic_economic_lab
basic_statistics_lab
bayesian-statistics-for-data-scientists
blockchain_finance_ch01
blockchain_finance_ch02
blockchain_finance_ch03
catch_phishing
character_x_ai
character_x_ai_classify
character_x_ai_generate
cnn_face_game_lab
cost_theory_economic_view_lab
covariant_chase_lab
creature_math_01_jellyfish
creature_math_02_slime
creature_math_03_amoeba
creature_math_04_virus
creature_math_05_firefly
creature_math_06_ant
creature_math_07_starling
creature_math_08_snake
creature_math_09_octopus
curved_space_lab
data_base_design
data_science_for_business
data_to_numbers_lab
data_visualization_lab
deep_learning_00_neural_net_learns
deep_learning_100min_lab
deep_learning_class_lab
deep_learning_model_design_lab_01
defense_for_ai_lab
discrete_topology_lab
drawing_lab_16
drawing_lab_engine_part01
drawing_lab_engine_part02
drawing_lab_prompt_design_00
first_principles_lab
fish_market_learning_epoch_etc
fof-money-meridian-
formula_discovery_lab
fruitfly-lab-expressions
fruitfly_special_04
functional_analysis_lab
generative-ai-prompt-strategy
gradient_descent_zero_lab
graph_theory_lab
greek_letters_lab
haru_3d_classic_learning_model_02_lab
haru_3d_reinforcement_learning_01_lab
heat_wave_lab
hello_space_lab
hilbert_space_lab
how_to_make_ai_model_factory_version
how_to_start_db
industrial-accident-prediction
inference_engineering_study
inference_engineering_study_week_01_textbook_ch01
inference_engineering_study_week_02_textbook_ch02_p3_to_end_slide
inference_engineering_study_week_03_article_01
inference_korea_study_page
insurtech__case_classification_model_01
insurtech__case_classification_model_02
insurtech__case_regreesion_model_01
insurtech__case_regreesion_model_02
kalman_mpc_lab
karpathy_method_korean
kmeans_clustering_lab
knn_svc_svm_lab
labor_economics
lagrange_multiplier_lab
learn-pandas-visually_korean
learn-python-by-doing_Korean
likelihood_vs_probability
llm_applied_lab
llm_memory_trilogy
lock_and_key_lab
machine_learning_in_3d
machine_learning_model_atlas
markov_player
math_basic_for_ai_dictionary
math_for_ai_lab
math_map_lab
micro_economics
minkowski_space_lab
ml_project_lab
motion_ai_series_01
motion_ai_series_lab
movie_x_ai
moving_factory_dashboard
mrobo_legacy_01_kisa
mrobo_legacy_02_kca
mrobo_legacy_03_bigkinds
mrobo_legacy_04_startup
my_article_00_Korean_stockmarket_volatility_study
my_article_07_media_blockchain
my_article_08_poll_reweighting_lab
my_article_09_color_vector_vs_text_lab
nabla_field_lab
neural_net_from_scratch_lab
neural_network_atlas
neural_see_lab
neuralink_animal_brain_ai
neuron_reaction
nlp20_five_floor_map
numpy_basic_lab
ontology_kg_vfx
ontology_review
ontology_second_barin_os
ontology_trend_report
optimization_3d_map
optimization_test_lab
patent_lab
polygon_series_lab
probability_distribution_dictionary
python-accounting-analytics
python_library_lab
python_machine_learning_lab
reinforcement_learning_incentive_lab
riemann_frontiers_lab
riemann_hypothesis_lab
rulebase_to_agent
semi_supervised_fish_lab
smart_factory_world
smart_product
sphere_tag_lab
statistics_note
stokes_theorem_lab
technomagia_chronicles
timeseries-trilogy
topology_ai_lab
unsupervised_fish_lab
valuation_without_revenue
vector_analysis_lab
vector_db_lab
voice_x_ai
what_is_tensor
""".split()

HEAD=re.compile(r"/\* 내려받기:[^\n]*claude\.ai[^\n]*\*/\r?\n");DLP=re.compile(r"var DLP=\(window\.claude[^\n]*\n");OKX=re.compile(r"var OKX=[^\n]*\n")
NOTE=re.compile(r'<p class="note">(?=(?:(?!</p>)[^\n])*\.ttl)(?=(?:(?!</p>)[^\n])*\.txt)(?:(?!</p>)[^\n])*claude\.ai(?:(?!</p>)[^\n])*</p>')
def body(s,i):
    d=0
    for k in range(i,len(s)):
        d+=(s[k]=='{')-(s[k]=='}')
        if s[k]=='}' and d==0:return k+1


def fix(s):
    s=HEAD.sub('/* 내려받기: 브라우저의 일반 내려받기 */\n',s)
    if DLP.search(s):
        if s.count('function download(blob,name){')!=1 or s.count('function anchorSave(')!=1: raise ValueError('함수 꼴이 다름')
        i=s.index('function download(blob,name){');e=body(s,i)
        if 'DLP.then' not in s[i:e] or e-i>900: raise ValueError('몸통이 다름')
        s=s[:i]+'function download(blob,name){anchorSave(blob,name); return Promise.resolve();}'+s[e:]
        s=DLP.sub('',s);s=OKX.sub('',s)
        if re.search(r'\bDLP\s*[.=]|\bOKX\s*[.=]',s): raise ValueError('다른 곳에서도 씀')
    return NOTE.sub('',s)


def clean(d):
    ch, odd = [], []
    for p in sorted(pathlib.Path(d).rglob('*')):
        if '.git' in p.parts or p.suffix not in ('.js', '.html') or p.is_symlink() or not p.is_file():
            continue
        b = p.read_bytes()
        if b'claude.ai' not in b and b'window.claude' not in b:
            continue
        try:
            o = b.decode()
        except UnicodeDecodeError:
            odd.append(str(p.relative_to(d))); continue
        try:
            s = fix(o)
        except ValueError:
            odd.append(str(p.relative_to(d))); s = NOTE.sub('', o)
        if s != o:
            p.write_bytes(s.encode()); ch.append(str(p.relative_to(d)))
    return ch, odd


def sh(args, cwd=None, secret=''):
    r = subprocess.run(args, cwd=cwd, capture_output=True, text=True, errors='replace')
    if r.returncode:
        m = (r.stdout + r.stderr)[-400:]
        raise RuntimeError(m.replace(secret, '***') if secret else m)
    return r.stdout


def one(name, base, tok, dry, work):
    d = work / name
    for turn in (1, 2):
        shutil.rmtree(d, ignore_errors=True)
        sh(['git', '-c', 'core.longpaths=true', 'clone', '-q', '--depth', '1', base + name, str(d)], secret=tok)
        ch, odd = clean(d)
        r = {'repo': name, 'files': len(ch), 'odd': odd}
        if not ch:
            r['state'] = '이미 깨끗함'; break
        if dry:
            r['state'] = '고칠 것 있음'; break
        who = ['-c', 'user.name=' + NAME, '-c', 'user.email=' + EMAIL, '-c', 'core.autocrlf=false']
        sh(['git'] + who + ['add', '-u'], d)
        sh(['git'] + who + ['commit', '-q', '-m', MSG], d)
        try:
            sh(['git', 'push', '-q', 'origin', 'HEAD'], d, tok)
            r['state'] = '올림'; r['commit'] = sh(['git', 'rev-parse', '--short', 'HEAD'], d).strip(); break
        except RuntimeError as e:      # 그 사이 다른 작업이 올라왔으면 새로 받아 한 번 더
            r['state'] = '실패'; r['why'] = str(e)
    shutil.rmtree(d, ignore_errors=True)
    return r


def main():
    a = argparse.ArgumentParser()
    a.add_argument('--only', default=''); a.add_argument('--dry', action='store_true')
    a.add_argument('--token-env', default=''); a.add_argument('--base', default='')
    a = a.parse_args()
    tok = os.environ.get(a.token_env, '').strip() if a.token_env else ''
    base = a.base or ('https://x-access-token:%s@github.com/adminmrobo/' % tok if tok else 'https://github.com/adminmrobo/')
    work = ROOT / 'work' / 'clean'; work.mkdir(parents=True, exist_ok=True)
    L = [x.strip() for x in a.only.split(',') if x.strip()] or REPOS
    log = []
    for i, n in enumerate(L, 1):
        try:
            r = one(n, base, tok, a.dry, work)
        except Exception as e:
            r = {'repo': n, 'state': '실패', 'files': 0, 'why': str(e)[-300:]}
        log.append(r)
        print('%3d/%d %s %s %d개 %s' % (i, len(L), r['state'], n, r['files'], r.get('why', '')), flush=True)
        (ROOT / 'work' / 'clean_log.json').write_text(json.dumps(log, ensure_ascii=False, indent=1), encoding='utf-8')
    c = {}
    for r in log: c[r['state']] = c.get(r['state'], 0) + 1
    print('끝:', c)
    sys.exit(1 if c.get('실패') else 0)


if __name__ == '__main__':
    main()
