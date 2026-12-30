# Analiza detektorów i porównanie z ludźmi: AUC, EER, McNemar, bootstrap
import json, sys, warnings
import numpy as np, pandas as pd
from scipy import stats
from sklearn.metrics import roc_auc_score, roc_curve
warnings.filterwarnings('ignore')
from detect_common import metrics

OUT = 'out'
s = pd.read_csv('../dane/detector_scores.csv')
s = s[(s.para != 'PR2') & (s.generator.fillna('') != 'xtts')].copy()
item = pd.read_csv(f'{OUT}/nagrania_ludzie.csv')
s = s.merge(item[['kod', 'klasa', 'p_ai', 'ocena', 'n', 'acc', 'roznica_dl', 'czas_s']], on=['kod', 'klasa'], how='left')
s['fake'] = (s.klasa == 'fake').astype(int)
DET = {'aasist': 'AASIST', 'w2v2aasist': 'W2V2-AASIST', 'dfarena': 'DF Arena 500M'}
R = {}


def eer_threshold(y, susp):
    fpr, tpr, thr = roc_curve(y, susp)
    i = int(np.nanargmin(np.abs((1 - tpr) - fpr)))
    return thr[i]


for k, name in DET.items():
    col = f'{k}_mean'
    m = metrics(s, col)
    y = s.fake.values; susp = 1 - s[col].values
    thr = eer_threshold(y, susp)
    pred_eer = susp >= thr
    m['trafnosc_prog_EER'] = float(np.mean(pred_eer == (y == 1)))
    m['prog_EER_P_bona'] = float(1 - thr)
    m['min'] = metrics(s, f'{k}_min')
    m['sredni_wynik'] = s.groupby('klasa')[col].mean().to_dict()
    # H4
    h4 = {}
    for kl in ('fake', 'real'):
        p = s[s.klasa == kl].pivot_table(index='para', columns='wariant', values=col)
        h4[kl] = dict(N=p['N'].mean(), SE=p['SE'].mean(), p=stats.wilcoxon(p['N'], p['SE']).pvalue)
    m['H4'] = h4
    m['auc_N'] = roc_auc_score(s[s.wariant == 'N'].fake, 1 - s[s.wariant == 'N'][col])
    m['auc_SE'] = roc_auc_score(s[s.wariant == 'SE'].fake, 1 - s[s.wariant == 'SE'][col])
    # zgodność z ludźmi: czy mylą się na tych samych nagraniach
    m['rho_z_ludzmi_klony'] = dict(zip(('rho', 'p'), stats.spearmanr(s[s.fake == 1].p_ai, 1 - s[s.fake == 1][col])))
    m['rho_z_ludzmi_prawdziwe'] = dict(zip(('rho', 'p'), stats.spearmanr(s[s.fake == 0].p_ai, 1 - s[s.fake == 0][col])))
    m['rho_tempo_klony'] = dict(zip(('rho', 'p'), stats.spearmanr(s[s.fake == 1].roznica_dl, 1 - s[s.fake == 1][col])))
    R[name] = m

# ludzie na poziomie nagrania (głos większości) – na tych samych 48 nagraniach
y = s.fake.values
R['Ludzie'] = dict(AUC_trial=json.load(open(f'{OUT}/wyniki_ludzie.json'))['auc_ludzie'],
                   AUC_nagrania=roc_auc_score(y, s.p_ai))
fpr, tpr, _ = roc_curve(y, s.p_ai)
i = int(np.nanargmin(np.abs((1 - tpr) - fpr)))
R['Ludzie']['EER_nagrania'] = float((fpr[i] + 1 - tpr[i]) / 2)
maj = (s.p_ai > .5).astype(int)
R['Ludzie']['trafnosc_wiekszosc'] = float(np.mean(maj == y))   # remis (0,5) = "prawdziwe"

# bootstrap różnicy AUC (ludzie-nagrania minus detektor), losowanie nagrań
rng = np.random.default_rng(1)
for k, name in DET.items():
    col = f'{k}_mean'
    diffs = []
    for _ in range(5000):
        idx = rng.integers(0, len(s), len(s))
        yy = y[idx]
        if yy.min() == yy.max():
            continue
        diffs.append(roc_auc_score(yy, s.p_ai.values[idx]) - roc_auc_score(yy, 1 - s[col].values[idx]))
    R[name]['roznica_AUC_ludzie_minus_det'] = dict(mean=float(np.mean(diffs)), ci=[float(np.percentile(diffs, 2.5)), float(np.percentile(diffs, 97.5))])
    # McNemar: głos większości vs detektor przy progu EER
    thr = eer_threshold(y, 1 - s[col].values)
    det_ok = ((1 - s[col].values) >= thr) == (y == 1)
    hum_ok = maj.values == y
    b = int(np.sum(hum_ok & ~det_ok)); c = int(np.sum(~hum_ok & det_ok))
    R[name]['mcnemar'] = dict(tylko_ludzie_dobrze=b, tylko_detektor_dobrze=c, p=float(stats.binomtest(b, b + c).pvalue) if b + c else 1.0)
    # fuzja: średnia rang
    fused = (stats.rankdata(s.p_ai) + stats.rankdata(1 - s[col])) / 2
    R[name]['AUC_fuzja_z_ludzmi'] = roc_auc_score(y, fused)

# dwa detektory razem
fused = (stats.rankdata(1 - s.aasist_mean) + stats.rankdata(1 - s.w2v2aasist_mean)) / 2
R['AUC_fuzja_detektorow'] = roc_auc_score(y, fused)
R['korelacja_detektorow'] = dict(zip(('rho', 'p'), stats.spearmanr(s.aasist_mean, s.w2v2aasist_mean)))
s.to_csv(f'{OUT}/nagrania_wszystko.csv', index=False)
json.dump(R, open(f'{OUT}/wyniki_detektory.json', 'w'), indent=1, default=float, ensure_ascii=False)
print(json.dumps(R, indent=1, default=lambda o: round(float(o), 4), ensure_ascii=False))
