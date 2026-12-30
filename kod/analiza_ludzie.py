# Analiza odpowiedzi uczestników: trafność, d′, c, AUC, model GEE
import json, warnings, glob, os
import numpy as np, pandas as pd
from scipy import stats
from scipy.stats import norm
warnings.filterwarnings('ignore')

OUT = 'out'
os.makedirs(OUT, exist_ok=True)
R = {}   # wyniki do raportu

d = pd.read_csv('../dane/dane_ludzie.csv')   # odpowiedzi 44 uczestników z obliczonymi zmiennymi pomocniczymi

P = d.groupby('uczestnik').first()
N = len(P)
R['N'] = N; R['n_ocen'] = len(d)
R['listy'] = P.lista.value_counts().sort_index().to_dict()
R['wiek'] = P.wiek.value_counts().to_dict()
R['it'] = P.it.value_counts().to_dict()
R['sluchawki'] = P.sluchawki.value_counts().to_dict()
R['znajomosc'] = P.znajomosc_glosu.value_counts().sort_index().to_dict()
R['muzyka'] = P.muzyka.value_counts().to_dict()
R['podejrzany_tel'] = P.podejrzany_tel.value_counts().to_dict()
R['jezyk'] = P.jezyk.value_counts().to_dict()


def sdt(sub):
    """Trafienie = klon uznany za AI. Korekta log-linear (Hautus 1995)."""
    h = sub[sub.fake == 1].resp_ai; f = sub[sub.fake == 0].resp_ai
    H = (h.sum() + .5) / (len(h) + 1); F = (f.sum() + .5) / (len(f) + 1)
    return dict(dprime=norm.ppf(H) - norm.ppf(F), c=-(norm.ppf(H) + norm.ppf(F)) / 2,
                hit=h.mean(), fa=f.mean(), acc=sub.poprawna.mean())


# --- ogólne
R['acc'] = d.poprawna.mean()
R['acc_ci'] = list(stats.binomtest(int(d.poprawna.sum()), len(d)).proportion_ci(method='wilson'))
R['hit'] = d[d.fake == 1].resp_ai.mean()          # klony rozpoznane
R['miss'] = 1 - R['hit']                          # klony uznane za prawdziwe
R['fa'] = d[d.fake == 0].resp_ai.mean()           # prawdziwe uznane za AI
R['cr'] = 1 - R['fa']
R['resp_ai_rate'] = d.resp_ai.mean()
pp = pd.DataFrame({u: sdt(g) for u, g in d.groupby('uczestnik')}).T.astype(float)
R['acc_per_osoba'] = dict(mean=pp.acc.mean(), sd=pp.acc.std(), min=pp.acc.min(), max=pp.acc.max(), median=pp.acc.median())
R['dprime_mean'] = pp.dprime.mean(); R['c_mean'] = pp.c.mean()
R['dprime_t'] = stats.wilcoxon(pp.dprime).pvalue
R['acc_vs_50_t'] = stats.ttest_1samp(pp.acc, .5)
R['acc_vs_50_t'] = dict(t=R['acc_vs_50_t'].statistic, p=R['acc_vs_50_t'].pvalue)
R['osoby_powyzej_50'] = int((pp.acc > .5).sum()); R['osoby_rowno_50'] = int((pp.acc == .5).sum())

# AUC ludzi ze skali decyzja x pewność (1..10: 10 = pewny AI)
d['ocena10'] = np.where(d.resp_ai == 1, 5 + d.pewnosc, 6 - d.pewnosc)
from sklearn.metrics import roc_auc_score, roc_curve
R['auc_ludzie'] = roc_auc_score(d.fake, d.ocena10)
# AUC na poziomie nagrania: odsetek osób mówiących "AI"
item = d.groupby(['kod', 'klasa']).agg(n=('resp_ai', 'size'), p_ai=('resp_ai', 'mean'), ocena=('ocena10', 'mean'),
                                       acc=('poprawna', 'mean'), wariant=('wariant', 'first'), tech=('tech_pary', 'first'),
                                       presja=('presja', 'mean'), prosba=('prosba', 'mean'), czas_s=('czas_s', 'first')).reset_index()
item['fake'] = (item.klasa == 'fake').astype(int)
R['auc_ludzie_nagrania'] = roc_auc_score(item.fake, item.p_ai)
R['n_na_nagranie'] = dict(min=int(item.n.min()), max=int(item.n.max()))
item.to_csv(f'{OUT}/nagrania_ludzie.csv', index=False)

# --- N vs SE (w obrębie osób)
w = {}
for v in ('N', 'SE'):
    w[v] = pd.DataFrame({u: sdt(g) for u, g in d[d.wariant == v].groupby('uczestnik')}).T.astype(float)
NS = {}
for k in ('acc', 'dprime', 'c', 'hit', 'fa'):
    a, b = w['N'][k], w['SE'][k]
    t = stats.wilcoxon(a, b)
    diff = (b - a)
    NS[k] = dict(N=a.mean(), SE=b.mean(), diff=diff.mean(), p=t.pvalue,
                 r=abs(norm.ppf(t.pvalue / 2)) / np.sqrt(len(a)) * np.sign(diff.mean()))
R['N_vs_SE'] = NS
pooled = {v: sdt(d[d.wariant == v]) for v in ('N', 'SE')}
R['N_vs_SE_pooled'] = pooled
ct = pd.crosstab(d[d.fake == 1].wariant, d[d.fake == 1].resp_ai)
R['klony_uznane_za_prawdziwe'] = {v: 1 - d[(d.fake == 1) & (d.wariant == v)].resp_ai.mean() for v in ('N', 'SE')}
R['prawdziwe_uznane_za_AI'] = {v: d[(d.fake == 0) & (d.wariant == v)].resp_ai.mean() for v in ('N', 'SE')}

# GEE probit: P(odp. AI) ~ klon * SE  (współczynnik klonu = d'-podobny, wyraz wolny = kryterium)
import statsmodels.api as sm, statsmodels.formula.api as smf
gee = smf.gee('resp_ai ~ fake * SE', groups='uczestnik', data=d,
              family=sm.families.Binomial(sm.families.links.Probit()), cov_struct=sm.cov_struct.Exchangeable()).fit()
R['gee'] = {k: dict(b=gee.params[k], se=gee.bse[k], p=gee.pvalues[k]) for k in gee.params.index}
gee2 = smf.gee('poprawna ~ SE + C(tech_pary) + C(znajomosc_glosu) + C(sluchawki, Treatment("douszne")) + it + kolejnosc',
               groups='uczestnik', data=d, family=sm.families.Binomial(), cov_struct=sm.cov_struct.Exchangeable()).fit()
R['gee_kontrolne'] = {k: dict(OR=float(np.exp(gee2.params[k])), p=float(gee2.pvalues[k])) for k in gee2.params.index}

# --- techniki (dane łączne; na osobę za mało prób)
tech = []
for t in ('PC', 'AU', 'EM'):
    sub = d[d.tech_pary == t]
    for v in ('N', 'SE'):
        s = sub[sub.wariant == v]
        tech.append(dict(technika=t, wariant=v, n=len(s), acc=s.poprawna.mean(),
                         klony_jako_prawdziwe=1 - s[s.fake == 1].resp_ai.mean(),
                         prawdziwe_jako_AI=s[s.fake == 0].resp_ai.mean(),
                         presja=s.presja.mean(), prosba=s.prosba.mean(), pewnosc=s.pewnosc.mean()))
TECH = pd.DataFrame(tech); TECH.to_csv(f'{OUT}/techniki.csv', index=False)
R['techniki'] = TECH.to_dict('records')
se_only = d[d.wariant == 'SE']
R['chi2_technika_acc_SE'] = stats.chi2_contingency(pd.crosstab(se_only.tech_pary, se_only.poprawna))[1]
# różnica SE-N trafności w obrębie techniki (test proporcji)
R['tech_diff_p'] = {}
for t in ('PC', 'AU', 'EM'):
    sub = d[d.tech_pary == t]
    tab = pd.crosstab(sub.wariant, sub.poprawna)
    R['tech_diff_p'][t] = stats.chi2_contingency(tab)[1] if tab.shape == (2, 2) else None

# --- kontrola manipulacji i skłonność do spełnienia prośby
mc = d.groupby(['uczestnik', 'wariant'])[['presja', 'prosba', 'pewnosc']].mean().unstack()
R['presja'] = dict(N=mc['presja']['N'].mean(), SE=mc['presja']['SE'].mean(), p=stats.wilcoxon(mc['presja']['N'], mc['presja']['SE']).pvalue)
R['prosba'] = dict(N=mc['prosba']['N'].mean(), SE=mc['prosba']['SE'].mean(), p=stats.wilcoxon(mc['prosba']['N'], mc['prosba']['SE']).pvalue)
R['pewnosc'] = dict(N=mc['pewnosc']['N'].mean(), SE=mc['pewnosc']['SE'].mean(), p=stats.wilcoxon(mc['pewnosc']['N'], mc['pewnosc']['SE']).pvalue)
R['presja_tech'] = d[d.wariant == 'SE'].groupby('tech_pary').presja.mean().to_dict()
R['presja_N_tech'] = d[d.wariant == 'N'].groupby('tech_pary').presja.mean().to_dict()
# prośba vs ocena autentyczności (osoba uznała za prawdziwe -> chętniej spełni?)
R['prosba_wg_odp'] = d.groupby('odpowiedz').prosba.mean().to_dict()
R['prosba_wg_odp_p'] = stats.mannwhitneyu(d[d.odpowiedz == 'real'].prosba, d[d.odpowiedz == 'ai'].prosba).pvalue
R['prosba_klony_oszukane'] = d[(d.fake == 1) & (d.odpowiedz == 'real')].prosba.mean()
R['prosba_klony_wykryte'] = d[(d.fake == 1) & (d.odpowiedz == 'ai')].prosba.mean()
R['presja_vs_poprawna_rho'] = stats.spearmanr(d.presja, d.poprawna)

# --- pewność a trafność
R['pewnosc_poprawna'] = d.groupby('poprawna').pewnosc.mean().to_dict()
R['pewnosc_rho'] = {v: stats.spearmanr(d[d.wariant == v].pewnosc, d[d.wariant == v].poprawna) for v in ('N', 'SE')}
R['pewnosc_rho'] = {v: dict(rho=r.statistic, p=r.pvalue) for v, r in R['pewnosc_rho'].items()}
R['acc_wg_pewnosci'] = d.groupby('pewnosc').agg(n=('poprawna', 'size'), acc=('poprawna', 'mean')).reset_index().to_dict('records')
R['pewnosc_wg_klasy'] = d.groupby('klasa').pewnosc.mean().to_dict()

# --- zmienne kontrolne (opisowo, na osobę)
def grp(col):
    g = pp.join(P[col]).groupby(col).acc.agg(['size', 'mean'])
    return {str(k): dict(n=int(v['size']), acc=float(v['mean'])) for k, v in g.iterrows()}
R['acc_znajomosc'] = grp('znajomosc_glosu')
R['acc_sluchawki'] = grp('sluchawki')
R['acc_it'] = grp('it')
R['acc_wiek'] = grp('wiek')
R['acc_muzyka'] = grp('muzyka')
R['acc_lista'] = grp('lista')
R['znajomosc_rho'] = dict(zip(('rho', 'p'), stats.spearmanr(pp.join(P.znajomosc_glosu).znajomosc_glosu, pp.acc)))
# efekt uczenia się
R['kolejnosc_rho'] = dict(zip(('rho', 'p'), stats.spearmanr(d.kolejnosc, d.poprawna)))
R['acc_pierwsza_polowa'] = d[d.kolejnosc <= 6].poprawna.mean(); R['acc_druga_polowa'] = d[d.kolejnosc > 6].poprawna.mean()
# czas odpowiedzi
R['rt_po_nagraniu_med'] = d.rt_po_nagraniu_s.median()
R['rt_poprawne_vs_bledne'] = d.groupby('poprawna').rt_po_nagraniu_s.median().to_dict()
# szacowany odsetek AI vs faktyczne 50%
R['odsetek_ai_deklarowany'] = dict(mean=P.odsetek_ai.mean(), median=P.odsetek_ai.median())
R['utrudnienie'] = dict(mean=P.utrudnienie.mean(), dist=P.utrudnienie.value_counts().sort_index().to_dict())

# --- nagrania: tempo jako wskazówka
pairs = item.pivot_table(index='kod', columns='klasa', values='czas_s')
item = item.merge((pairs['fake'] / pairs['real'] - 1).rename('roznica_dl').reset_index(), on='kod')
klony = item[item.fake == 1]
R['klon_tempo_vs_wykrycie'] = dict(zip(('rho', 'p'), stats.spearmanr(klony.roznica_dl, klony.p_ai)))
R['najbardziej_mylace_klony'] = klony.sort_values('p_ai').head(5)[['kod', 'p_ai', 'n', 'roznica_dl']].to_dict('records')
R['najlatwiejsze_klony'] = klony.sort_values('p_ai', ascending=False).head(5)[['kod', 'p_ai', 'n', 'roznica_dl']].to_dict('records')
prawd = item[item.fake == 0]
R['prawdziwe_najczesciej_AI'] = prawd.sort_values('p_ai', ascending=False).head(5)[['kod', 'p_ai', 'n']].to_dict('records')
item.to_csv(f'{OUT}/nagrania_ludzie.csv', index=False)

# --- strategie (kodowanie słów kluczowych)
cats = {
    'tempo / pauzy / płynność': ['tempo', 'pauz', 'przerw', 'odstęp', 'płynn', 'szybk', 'wolno', 'dynamik'],
    'intonacja / emocje / naturalność': ['intonac', 'emocj', 'monoton', 'naturaln', 'ton', 'akcent', 'adekwat', 'suchy'],
    'oddech / zawahania / jąkanie': ['oddech', 'zawah', 'zawach', 'jąka', 'zająk', 'wdech'],
    'artefakty / szumy / barwa': ['artefakt', 'szum', 'cyfrow', 'pogłos', 'barw', 'częstotliw', 'czestotliw', 'metalicz', 'trzask'],
    'wymowa / głoski': ['wymow', 'wypowiad', 'liter', 'fonety', 'głosk', 'wyraz', 'niewyraźn'],
    'treść wiadomości': ['treść', 'tresc', 'link', 'sms', 'informac', 'prośb', 'imi'],
    'znajomość głosu autora': ['znam', 'znajom'],
}
strat = P.strategia.fillna('').str.lower()
R['strategie'] = {c: int(strat.apply(lambda s: any(k in s for k in ks)).sum()) for c, ks in cats.items()}
R['strategie_n_odp'] = int((strat.str.len() > 0).sum())

pp.join(P[['lista', 'wiek', 'it', 'sluchawki', 'znajomosc_glosu', 'muzyka']]).to_csv(f'{OUT}/uczestnicy.csv')
json.dump(R, open(f'{OUT}/wyniki_ludzie.json', 'w'), indent=1, default=float, ensure_ascii=False)
print(json.dumps(R, indent=1, default=lambda o: round(float(o), 4), ensure_ascii=False))
