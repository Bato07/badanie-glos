# Trafność według cech uczestników
import pandas as pd, numpy as np, json
from scipy import stats
from scipy.stats import norm
d = pd.read_csv('../dane/dane_ludzie.csv')
def sdt(x):
    nh=(x.fake==1).sum(); nf=(x.fake==0).sum()
    h=(x[x.fake==1].resp_ai.sum()+.5)/(nh+1); f=(x[x.fake==0].resp_ai.sum()+.5)/(nf+1)
    return pd.Series({'acc':x.poprawna.mean(),'hit':x[x.fake==1].resp_ai.mean(),'fa':x[x.fake==0].resp_ai.mean(),
                      'd':norm.ppf(h)-norm.ppf(f),'c':-(norm.ppf(h)+norm.ppf(f))/2,'pewnosc':x.pewnosc.mean(),
                      'prosba':x.prosba.mean()})
osoby = d.groupby('uczestnik').apply(sdt)
meta = d.groupby('uczestnik').first()[['wiek','it','znajomosc_glosu','sluchawki','muzyka','podejrzany_tel','lista']]
P = osoby.join(meta)
P['wiek3'] = P.wiek.replace({'35–49':'35+','50–64':'35+'})
P['muzyka2'] = np.where(P.muzyka.str.contains('kilka godzin'),'kilka godzin dziennie','mniej')
FACT = {'wiek3':('Wiek',['18–24','25–34','35+']),'it':('Związek z IT',['tak','nie']),
        'znajomosc_glosu':('Znajomość głosu autora',[2,1,0]),'sluchawki':('Sposób odsłuchu',['nauszne','douszne','glosniki']),
        'muzyka2':('Słuchanie muzyki',['kilka godzin dziennie','mniej']),'podejrzany_tel':('Podejrzany telefon w przeszłości',['tak','nie'])}
rows=[]; tests={}
for col,(name,order) in FACT.items():
    groups=[]
    for g in order:
        s=P[P[col]==g]
        if len(s)==0: continue
        m=s.acc.mean(); se=s.acc.std(ddof=1)/np.sqrt(len(s)) if len(s)>1 else np.nan
        tcrit=stats.t.ppf(.975,len(s)-1) if len(s)>1 else np.nan
        rows.append({'czynnik':name,'kol':col,'grupa':str(g),'n':len(s),'acc':m,'lo':m-tcrit*se,'hi':m+tcrit*se,
                     'd':s.d.mean(),'c':s.c.mean(),'hit':s.hit.mean(),'fa':s.fa.mean(),'pewnosc':s.pewnosc.mean()})
        groups.append(s)
    if len(groups)==2:
        t={k:stats.mannwhitneyu(groups[0][k],groups[1][k]).pvalue for k in ['acc','d','c']}
    else:
        t={k:stats.kruskal(*[g[k] for g in groups]).pvalue for k in ['acc','d','c']}
    tests[name]=t
R=pd.DataFrame(rows); R.to_csv('out/czynniki_grupy.csv',index=False)
print(R.round(3).to_string()); print(json.dumps(tests,indent=0,ensure_ascii=False))
# korelacja wieku z trafnością
ordmap={'18–24':0,'25–34':1,'35–49':2,'50–64':3}
print('spearman wiek-acc',stats.spearmanr(P.wiek.map(ordmap),P.acc), 'wiek-d',stats.spearmanr(P.wiek.map(ordmap),P.d))
print(pd.crosstab(P.wiek3,P.it)); print(pd.crosstab(P.it,P.znajomosc_glosu))
# wpływ SE według IT i wieku
x=d.copy(); x['wiek3']=x.wiek.replace({'35–49':'35+','50–64':'35+'})
for col in ['it','wiek3']:
    print(x.groupby([col,'wariant']).apply(lambda g: pd.Series({'acc':g.poprawna.mean(),'hit':g[g.fake==1].resp_ai.mean(),'fa':g[g.fake==0].resp_ai.mean()})).round(3))
pp=d.groupby(['uczestnik','wariant']).apply(sdt).reset_index().merge(P[['it','wiek3']].reset_index(),on='uczestnik')
w=pp.pivot_table(index=['uczestnik','it','wiek3'],columns='wariant',values='c').reset_index(); w['dc']=w.SE-w.N
print('shift c by IT', w.groupby('it').dc.mean().round(3).to_dict(), stats.mannwhitneyu(w[w.it=='tak'].dc,w[w.it=='nie'].dc).pvalue)
json.dump({'testy':tests},open('out/czynniki_testy.json','w'),ensure_ascii=False,indent=1)
P.to_csv('out/osoby_metryki.csv')
