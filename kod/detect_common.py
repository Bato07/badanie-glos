# Funkcje wspólne: podział na fragmenty, AUC i EER
import numpy as np

WIN, HOP, SR = 64600, 32000, 16000   # okno ok. 4,04 s, krok 2 s


def windows(y):
    """Okna 64 600 próbek z krokiem 2 s, ostatnie dosunięte do końca; krótsze nagranie powtarzane (jak pad_fixed)."""
    if len(y) < WIN:
        y = np.tile(y, int(np.ceil(WIN / len(y))))[:WIN]
        return [y]
    starts = list(range(0, len(y) - WIN + 1, HOP))
    if starts[-1] != len(y) - WIN:
        starts.append(len(y) - WIN)
    return [y[s:s + WIN] for s in starts]


def softmax2(logits):
    z = np.asarray(logits, dtype=np.float64)
    z = z - z.max(axis=-1, keepdims=True)
    e = np.exp(z)
    return (e / e.sum(axis=-1, keepdims=True))[..., 1]   # P(bona fide) – indeks 1 = prawdziwe


def parse_name(fname):
    stem = fname.rsplit('.', 1)[0]
    kod, klasa = stem.split('_')[:2]
    klasa = 'real' if klasa == 'real' else 'fake'
    gen = '' if klasa == 'real' else ('xtts' if stem.endswith('_xtts') else 'chatterbox')
    para = kod[:3]
    wariant = 'N' if kod.endswith('N') else 'SE'
    n = int(para[1:]) if para[1:].isdigit() else 0
    tech_pary = 'PC' if 1 <= n <= 4 else 'AU' if 5 <= n <= 8 else 'EM' if 9 <= n <= 12 else ''
    return dict(plik=fname, kod=kod, para=para, wariant=wariant, technika=tech_pary if wariant == 'SE' else '',
                technika_pary=tech_pary, klasa=klasa, generator=gen)


def metrics(df, score_col):
    """score_col = P(bona fide); 'pozytywna' klasa = klon (fake)."""
    from sklearn.metrics import roc_auc_score, roc_curve
    y = (df['klasa'] == 'fake').astype(int).values
    s = 1 - df[score_col].values             # wyższy = bardziej podejrzany
    auc = roc_auc_score(y, s)
    fpr, tpr, thr = roc_curve(y, s)
    fnr = 1 - tpr
    i = int(np.nanargmin(np.abs(fnr - fpr)))
    eer = float((fpr[i] + fnr[i]) / 2)
    pred_fake = df[score_col].values < 0.5
    acc = float(np.mean(pred_fake == (y == 1)))
    tpr05 = float(np.mean(pred_fake[y == 1])) if (y == 1).any() else np.nan     # klony wykryte
    tnr05 = float(np.mean(~pred_fake[y == 0])) if (y == 0).any() else np.nan    # prawdziwe uznane za prawdziwe
    return dict(AUC=round(auc, 3), EER=round(eer, 3), trafnosc_prog05=round(acc, 3),
                klony_wykryte_prog05=round(tpr05, 3), prawdziwe_poprawnie_prog05=round(tnr05, 3))
