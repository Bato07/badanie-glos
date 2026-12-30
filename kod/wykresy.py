# Wykresy: ROC, trafienia, d′ i c, techniki, pewność, presja, nagrania
import json, numpy as np, pandas as pd, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from sklearn.metrics import roc_curve, roc_auc_score
from scipy.stats import norm

import os; os.makedirs("wykresy", exist_ok=True)
OUT = "wykresy/"
import os; os.makedirs(OUT, exist_ok=True)
D = "out/"
L = json.load(open(D + "wyniki_ludzie.json"))
DET = json.load(open(D + "wyniki_detektory.json"))
dl = pd.read_csv("../dane/dane_ludzie.csv")
nw = pd.read_csv(D + "nagrania_wszystko.csv")
tech = pd.read_csv(D + "techniki.csv")

BLUE, ORANGE, AQUA, GRAY, VIOLET = "#257de0", "#f47230", "#00b894", "#8a8a8a", "#6a4ce2"
TXT, TXT2, GRID = "#191919", "#666666", "#e6e6e6"
plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 10.5, "axes.edgecolor": "#bdbdbd",
    "axes.labelcolor": TXT, "xtick.color": TXT2, "ytick.color": TXT2,
    "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True,
    "grid.color": GRID, "grid.linewidth": 0.8, "axes.axisbelow": True,
    "axes.titlesize": 12, "axes.titleweight": "bold", "axes.titlecolor": TXT,
    "legend.frameon": False, "savefig.dpi": 200, "savefig.bbox": "tight",
})

def bar_labels(ax, bars, fmt="{:.0f}%", scale=100, dy=1.2):
    for b in bars:
        h = b.get_height()
        ax.text(b.get_x() + b.get_width() / 2, h + dy, fmt.format(h * scale if scale != 1 else h),
                ha="center", va="bottom", fontsize=9.5, color=TXT)

# 1. ROC ------------------------------------------------------------------
dl["ocena10"] = np.where(dl.resp_ai == 1, 5 + dl.pewnosc, 6 - dl.pewnosc)
fig, ax = plt.subplots(figsize=(6.2, 5.6))
ax.plot([0, 1], [0, 1], ls="--", lw=1, color=GRAY)
series = [
    ("Ludzie – pojedyncze oceny", dl.fake, dl.ocena10, BLUE, "-"),
    ("Ludzie – głos większości (nagranie)", nw.fake, nw.p_ai, BLUE, ":"),
    ("W2V2-AASIST (średnia okien)", nw.fake, 1 - nw.w2v2aasist_mean, AQUA, "-"),
    ("AASIST (średnia okien)", nw.fake, 1 - nw.aasist_mean, ORANGE, "-"),
    ("DF Arena 500M (średnia okien)", nw.fake, 1 - nw.dfarena_mean, VIOLET, "--"),
]
for name, y, s, c, ls in series:
    f, t, _ = roc_curve(y, s)
    ax.plot(f, t, color=c, lw=2, ls=ls, label=f"{name}: AUC = {roc_auc_score(y, s):.3f}")
ax.set_xlabel("Odsetek prawdziwych nagrań uznanych za AI (FPR)")
ax.set_ylabel("Odsetek klonów wykrytych (TPR)")
ax.set_title("Krzywe ROC: słuchacze vs detektory")
ax.set_xlim(0, 1); ax.set_ylim(0, 1.01); ax.set_aspect("equal")
ax.legend(loc="lower right", fontsize=8.8)
fig.savefig(OUT + "01_roc_ludzie_vs_detektory.png"); plt.close(fig)

# 2. Trafienia i fałszywe alarmy w N i SE -----------------------------------------------------
g = dl.groupby("wariant")
hit = g.apply(lambda x: x[x.fake == 1].resp_ai.mean())
fa = g.apply(lambda x: x[x.fake == 0].resp_ai.mean())
acc = g.poprawna.mean()
fig, ax = plt.subplots(figsize=(7, 4.3))
cats = ["Klony wykryte\n(trafienia)", "Prawdziwe uznane\nza AI (fałszywe alarmy)", "Trafność ogólna"]
x = np.arange(3); w = 0.36
b1 = ax.bar(x - w / 2 - 0.01, [hit["N"], fa["N"], acc["N"]], w, color=BLUE, label="Neutralne (N)")
b2 = ax.bar(x + w / 2 + 0.01, [hit["SE"], fa["SE"], acc["SE"]], w, color=ORANGE, label="Socjotechnika (SE)")
bar_labels(ax, b1, dy=0.012); bar_labels(ax, b2, dy=0.012)
ax.set_xticks(x, cats); ax.set_ylim(0, 1)
ax.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0))
ax.set_title("Presja socjotechniczna przesuwa odpowiedzi w stronę „AI”")
NS = L["N_vs_SE"]; fmtp = lambda v: f"{v:.3f}".rstrip("0").replace("0.", ".", 1)
ax.text(0.5, 0.93, f"trafienia p = {fmtp(NS['hit']['p'])} · fałszywe alarmy p = {fmtp(NS['fa']['p'])} · trafność p = {fmtp(NS['acc']['p'])} (Wilcoxon, N = {L['N']})",
        transform=ax.transAxes, ha="center", fontsize=8.8, color=TXT2)
ax.legend(loc="upper center", bbox_to_anchor=(0.5, 0.86))
ax.grid(axis="x", visible=False)
fig.savefig(OUT + "02_trafienia_alarmy_N_SE.png"); plt.close(fig)

# 3. d' i c w N i SE -----------------------------
def sdt(x):
    h = (x[x.fake == 1].resp_ai.sum() + .5) / ((x.fake == 1).sum() + 1)
    f = (x[x.fake == 0].resp_ai.sum() + .5) / ((x.fake == 0).sum() + 1)
    return pd.Series({"d": norm.ppf(h) - norm.ppf(f), "c": -(norm.ppf(h) + norm.ppf(f)) / 2})
pp = dl.groupby(["uczestnik", "wariant"]).apply(sdt).reset_index()
fig, axes = plt.subplots(1, 2, figsize=(8.4, 4))
for ax, col, title, note in [(axes[0], "d", "Czułość d′", f"p = {L['N_vs_SE']['dprime']['p']:.2f} – bez zmian"),
                             (axes[1], "c", "Kryterium decyzyjne c", f"p = {L['N_vs_SE']['c']['p']:.3f} – przesunięcie")]:
    for i, (v, colr) in enumerate([("N", BLUE), ("SE", ORANGE)]):
        vals = pp[pp.wariant == v][col].values
        jit = np.random.default_rng(i).uniform(-.12, .12, len(vals))
        ax.scatter(np.full(len(vals), i) + jit, vals, s=16, color=colr, alpha=.35, lw=0)
        m, se = vals.mean(), vals.std(ddof=1) / np.sqrt(len(vals))
        ax.errorbar(i, m, yerr=1.96 * se, fmt="o", color=colr, ms=9, capsize=5, lw=2,
                    markeredgecolor="white", markeredgewidth=1.5)
        ax.text(i + .2, m, f"{m:+.2f}" if col == "c" else f"{m:.2f}", va="center", fontsize=9.5, color=TXT)
    if col == "c":
        ax.axhline(0, color=GRAY, lw=1)
        ax.text(-0.45, 0.04, "↑ ostrożniej z „AI”", fontsize=8, color=TXT2, va="bottom", ha="left")
        ax.text(-0.45, -0.04, "↓ częściej „AI”", fontsize=8, color=TXT2, va="top", ha="left")
    ax.set_xticks([0, 1], ["Neutralne (N)", "Socjotechnika (SE)"]); ax.set_xlim(-.5, 1.5)
    ax.set_title(title); ax.text(.5, -.2, note, transform=ax.transAxes, ha="center", fontsize=9, color=TXT2)
    ax.grid(axis="x", visible=False)
fig.suptitle("Teoria detekcji sygnałów – średnie na uczestnika (95% CI)", fontsize=12, fontweight="bold", y=1.02)
fig.tight_layout(); fig.savefig(OUT + "03_dprime_c_N_SE.png"); plt.close(fig)

# 4. Techniki ----------------------------------------------
names = {"PC": "Przejęcie konta\n(PC)", "AU": "Autorytet\n(AU)", "EM": "Nagły wypadek\n(EM)"}
fig, axes = plt.subplots(1, 2, figsize=(9.6, 4.2), sharey=True)
for ax, col, title in [(axes[0], "klony_jako_prawdziwe", "Klony uznane za prawdziwe (oszukani)"),
                       (axes[1], "prawdziwe_jako_AI", "Prawdziwe nagrania uznane za AI")]:
    x = np.arange(3)
    for k, (v, colr, lab) in enumerate([("N", BLUE, "Neutralne (N)"), ("SE", ORANGE, "Socjotechnika (SE)")]):
        vals = [tech[(tech.technika == t) & (tech.wariant == v)][col].iloc[0] for t in names]
        b = ax.bar(x + (k - .5) * .38 + (k - .5) * .02, vals, .38, color=colr, label=lab)
        bar_labels(ax, b, dy=.01)
    ax.set_xticks(x, names.values()); ax.set_title(title, fontsize=11)
    ax.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0)); ax.grid(axis="x", visible=False)
axes[0].set_ylim(0, .55); axes[0].legend(loc="upper right")
fig.suptitle("Wyniki wg techniki socjotechnicznej (n = 70 ocen na komórkę)", fontsize=12, fontweight="bold", y=1.02)
fig.tight_layout(); fig.savefig(OUT + "04_techniki.png"); plt.close(fig)

# 5. Trafność a pewność -----------------------------------------------
a = dl.groupby("pewnosc").poprawna.agg(["mean", "count"])
fig, ax = plt.subplots(figsize=(6.4, 4))
lo = a["mean"] - 1.96 * np.sqrt(a["mean"] * (1 - a["mean"]) / a["count"])
hi = a["mean"] + 1.96 * np.sqrt(a["mean"] * (1 - a["mean"]) / a["count"])
ax.fill_between(a.index, lo.clip(0), hi.clip(upper=1), color=BLUE, alpha=.12, lw=0)
ax.plot(a.index, a["mean"], color=BLUE, lw=2, marker="o", ms=8, markeredgecolor="white", markeredgewidth=1.5)
for p, r in a.iterrows():
    ax.text(p, r["mean"] + .045, f"{r['mean']*100:.0f}%\n(n={int(r['count'])})", ha="center", fontsize=8.8, color=TXT)
ax.axhline(.5, color=GRAY, lw=1, ls="--"); ax.text(5.55, .515, "zgadywanie (50%)", va="bottom", ha="right", fontsize=8.5, color=TXT2)
ax.set_xticks(range(1, 6)); ax.set_xlim(.7, 5.6); ax.set_ylim(0, 1.05)
ax.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0))
ax.set_xlabel("Deklarowana pewność (1 = zgaduję … 5 = całkowicie pewny)"); ax.set_ylabel("Trafność")
ax.set_title("Kalibracja pewności: trafność rośnie z pewnością, ale plateau od 4")
fig.savefig(OUT + "05_kalibracja_pewnosci.png"); plt.close(fig)

# 6. Presja i gotowość spełnienia prośby ----------------------------------
fig, axes = plt.subplots(1, 2, figsize=(9, 4))
pr = dl.groupby("wariant").presja.mean()
b = axes[0].bar([0, 1], [pr["N"], pr["SE"]], .55, color=[BLUE, ORANGE])
bar_labels(axes[0], b, fmt="{:.2f}", scale=1, dy=.05)
axes[0].set_xticks([0, 1], ["Neutralne (N)", "Socjotechnika (SE)"]); axes[0].set_ylim(1, 5)
axes[0].set_title("Odczuwana presja (1–5)", fontsize=11)
axes[0].text(.5, -.2, "kontrola manipulacji: p < .001", transform=axes[0].transAxes, ha="center", fontsize=9, color=TXT2)
grp = [("Prawdziwe\nnagranie", (dl.fake == 0)), ("Klon\nwykryty", (dl.fake == 1) & (dl.resp_ai == 1)),
       ("Klon\nniewykryty", (dl.fake == 1) & (dl.resp_ai == 0))]
vals = [dl[m].prosba.mean() for _, m in grp]
b = axes[1].bar(range(3), vals, .55, color=[GRAY, AQUA, ORANGE])
bar_labels(axes[1], b, fmt="{:.2f}", scale=1, dy=.05)
axes[1].set_xticks(range(3), [n for n, _ in grp]); axes[1].set_ylim(1, 5)
axes[1].set_title("Gotowość spełnienia prośby (1–5)", fontsize=11)
axes[1].text(.5, -.2, "kto nie rozpoznał klonu, jest skłonny ulec bardziej niż średnio przy prawdziwym głosie",
             transform=axes[1].transAxes, ha="center", fontsize=8.6, color=TXT2)
for ax in axes: ax.grid(axis="x", visible=False)
fig.tight_layout(); fig.savefig(OUT + "06_presja_gotowosc.png"); plt.close(fig)

# 7. Ludzie i detektory na nagraniach --------------------------------------
fig, axes = plt.subplots(1, 2, figsize=(10, 4.6), sharey=True)
for ax, col, name in [(axes[0], "w2v2aasist_mean", "W2V2-AASIST"), (axes[1], "aasist_mean", "AASIST")]:
    for cl, colr, lab, mk in [(1, ORANGE, "klon", "o"), (0, BLUE, "prawdziwe", "s")]:
        s = nw[nw.fake == cl]
        ax.scatter(1 - s[col], s.p_ai, s=52, color=colr, marker=mk, label=lab, edgecolor="white", lw=1.5, zorder=3)
    ax.axhline(.5, color=GRAY, lw=1, ls="--")
    ax.set_xlabel(f"{name}: wynik „AI” (1 − P(bona fide))"); ax.set_title(name, fontsize=11)
    ax.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0)); ax.set_xlim(0, 1.02)
axes[0].set_ylabel("Odsetek słuchaczy odpowiadających „AI”")
for _, r in nw[(nw.fake == 1) & (nw.p_ai < .5)].iterrows():
    axes[0].annotate(r.kod, (1 - r.w2v2aasist_mean, r.p_ai), xytext=(5, -9), textcoords="offset points", fontsize=8, color=TXT2)
for _, r in nw[(nw.fake == 0) & (nw.p_ai > .55)].iterrows():
    axes[0].annotate(r.kod, (1 - r.w2v2aasist_mean, r.p_ai), xytext=(5, 3), textcoords="offset points", fontsize=8, color=TXT2)
axes[1].legend(loc="upper left", bbox_to_anchor=(1.01, 1), borderaxespad=0)
fig.suptitle("Każdy punkt = jedno nagranie (48): ludzie i detektory mylą się na różnych nagraniach",
             fontsize=12, fontweight="bold", y=1.02)
fig.tight_layout(); fig.savefig(OUT + "07_nagrania_ludzie_vs_detektory.png"); plt.close(fig)

# 8. Literatura: trafność ludzi -------------------------------------------
lit = [("Barrington i in. 2025\n(klony głosu, EN)", .60, GRAY),
       ("Mai i in. 2023\n(EN + ZH)", .73, GRAY),
       ("Warren i in. 2024\n(3 zbiory, EN)", .73, GRAY),
       ("To badanie – N\n(PL, własny głos)", acc["N"], BLUE),
       ("To badanie – SE\n(PL, własny głos)", acc["SE"], ORANGE),
       ("To badanie – głos\nwiększości (nagranie)", DET["Ludzie"]["trafnosc_wiekszosc"], BLUE)]
fig, ax = plt.subplots(figsize=(10.6, 4.2))
b = ax.bar(range(len(lit)), [v for _, v, _ in lit], .6, color=[c for *_, c in lit])
bar_labels(ax, b, dy=.012)
ax.set_xticks(range(len(lit)), [n for n, *_ in lit], fontsize=8.8)
ax.axhline(.5, color=GRAY, lw=1, ls="--"); ax.set_ylim(0, 1)
ax.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0)); ax.grid(axis="x", visible=False)
ax.set_title("Trafność ludzi: to badanie na tle literatury")
fig.savefig(OUT + "08_literatura_ludzie.png"); plt.close(fig)

# 9. Literatura: EER detektorów -------------------------------
rows = [("AASIST", [("ASVspoof\n2019 LA", .83), ("ASVspoof\n2021 DF", 17.04),
                    ("In-the-Wild", 43.01), ("To badanie\n(PL, Chatterbox)", DET["AASIST"]["EER"] * 100)], ORANGE),
        ("W2V2-AASIST", [("ASVspoof\n2021 LA", .82), ("ASVspoof\n2021 DF", 2.85),
                         ("To badanie\n(średnia okien)", DET["W2V2-AASIST"]["EER"] * 100),
                         ("To badanie\n(minimum okien)", DET["W2V2-AASIST"]["min"]["EER"] * 100)], AQUA),
        ("DF Arena 500M", [("ASVspoof\n2021 DF", 3.5), ("ASVspoof5", 13.43), ("Średnia\n24 zbiorów", 5.09),
                           ("To badanie\n(PL, Chatterbox)", DET["DF Arena 500M"]["EER"] * 100)], VIOLET)]
fig, axes = plt.subplots(1, 3, figsize=(13.5, 4.2), sharey=True)
for ax, (name, vals, colr) in zip(axes, rows):
    cols = [GRAY if not n.startswith("To badanie") else colr for n, _ in vals]
    b = ax.bar(range(len(vals)), [v for _, v in vals], .6, color=cols)
    for bb, (_, v) in zip(b, vals):
        ax.text(bb.get_x() + bb.get_width() / 2, v + .8, ("0%" if v == 0 else f"{v:.1f}%" if v >= 10 else f"{v:.2f}%"), ha="center", fontsize=9.5)
    ax.set_xticks(range(len(vals)), [n for n, _ in vals], fontsize=8.2); ax.set_title(name, fontsize=11)
    ax.axhline(50, color=GRAY, lw=1, ls="--"); ax.grid(axis="x", visible=False)
axes[0].set_ylabel("EER (im niżej, tym lepiej)"); axes[0].set_ylim(0, 55)
axes[0].text(3.4, 50.5, "losowo", fontsize=8.5, color=TXT2, ha="right", va="bottom")
fig.suptitle("Detektory: EER deklarowany w literaturze vs uzyskany na polskich klonach", fontsize=12, fontweight="bold", y=1.02)
fig.tight_layout(); fig.savefig(OUT + "09_literatura_detektory_EER.png"); plt.close(fig)
print("ok", sorted(os.listdir(OUT)))
