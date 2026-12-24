"""Every number in Tables 2-5 of paper.docx, from the saved per-image predictions. Usage: python paper_stats.py"""
import os
import numpy as np, pandas as pd
K=('independent','anchored','none');D=os.path.join(os.path.dirname(os.path.abspath(__file__)),'results_partB_cpu','')
P={k:pd.read_csv(D+f'{k}-s0/predictions.csv').rename(columns={'gt':'true'}) for k in K};Q={k:pd.read_csv(D+f'{k}-s0/sites.csv') for k in K}
ims=sorted(P['none'].image.unique());N=len(ims);r=np.random.default_rng(0);B=r.integers(0,N,(5000,N))
def ci(num,den=None):
    a=num.reindex(ims).fillna(0).values;b=None if den is None else den.reindex(ims).fillna(0).values
    f=lambda i:a[i].sum(-1)/(b[i].sum(-1) if b is not None else N)
    return f(np.arange(N)),*np.percentile(f(B),[2.5,97.5])
F=lambda t:f'{t[0]:.2f} [{t[1]:.2f}, {t[2]:.2f}]'
if __name__=='__main__':
    for k in K:
        q=Q[k];h=q[q.hidden>0].groupby('image');e=q[q.hidden==0].groupby('image');g=q.groupby('image')
        print(k,'recovery',F(ci(h.pred_hidden.sum(),h.hidden.sum())),'halluc',F(ci(e.pred_hidden.sum(),e.size())),'total ratio',F(ci(g.pred_hidden.sum(),g.hidden.sum())),'n',len(q),'hidden',q.hidden.sum())
        for lo,hi in((1,1),(2,3),(4,7),(8,999)):
            z=q[(q.hidden>=lo)&(q.hidden<=hi)];print('   hidden',lo,hi,len(z),'true',round(z.hidden.mean(),2),'pred',round(z.pred_hidden.mean(),2))
        p=P[k]
        print('  sev: ratio hidden / ratio visible / MAE');
        for s,z in p.groupby('severity'):
            v=z.true-z.hidden;pv=z['pred']-z.pred_hidden;zz=z.set_index('image')
            print('  ',s,'%.2f'%(z.pred_hidden.sum()/z.hidden.sum()) if s else '-','%.2f'%(pv.sum()/v.sum()),F(ci((zz['pred']-zz.true).abs())),'RMSE %.1f bias %.1f'%(((z['pred']-z.true)**2).mean()**.5,(z['pred']-z.true).mean()))
    m=lambda k,s:P[k][P[k].severity==s].set_index('image').pipe(lambda z:(z['pred']-z.true).abs())
    for s in(0,10,20,30,40,50,60,70):print(s,'anch-ind',F(ci(m('anchored',s)-m('independent',s))),'none-ind',F(ci(m('none',s)-m('independent',s))))
    for k in K:
        o=P[k][P[k].severity>0];print(k,'MAE over 10-70% covered',F(ci(o.assign(e=(o['pred']-o.true).abs()).groupby('image').e.mean())))
    occ=lambda k:(lambda o:o.assign(e=(o['pred']-o.true).abs()).groupby('image').e.mean())(P[k][P[k].severity>0])
    print('occluded, anch-ind',F(ci(occ('anchored')-occ('independent'))),'none-ind',F(ci(occ('none')-occ('independent'))))
    g=P['none'][P['none'].severity==0].set_index('image').true;q=pd.qcut(g,4,labels=False);r=np.random.default_rng(0)
    for b in range(4):
        i=g.index[q==b];e={k:m(k,0).loc[i].values for k in K};d=e['none']-e['independent']
        lo,hi=np.percentile([d[r.integers(0,len(d),len(d))].mean() for _ in range(5000)],[2.5,97.5])
        print(f'crowding quarter {b+1}: {g[i].min()}-{g[i].max()} people, {len(i)} images,',{k:round(float(v.mean()),2) for k,v in e.items()},f'none-ind {d.mean():.2f} [{lo:.2f}, {hi:.2f}]')
