"""Cash spells with a positive close-to-close move, separated from intraday peaks."""
from bisect import bisect_left
from .longcash import *


def main():
    rows=[]
    for asset,parent in PARENTS:
        m=primary(asset);dates=m.dates
        a=bisect_left(dates,START);b=bisect_left(dates,END)
        px=m.series.prices[a:b+1];domain=dates[a:b+1]
        w=m.weights[parent][m.ordinals[a:b+1]];spells=[];i=0
        while i<len(w)-1:
            if w[i]!=0:
                i+=1
                continue
            j=i+1
            while j<len(w)-1 and w[j]==0:j+=1
            s=px[i:j+1];peak=int(np.argmax(s));end=s[-1]/s[0]-1
            spells.append(dict(start=str(domain[i]),end=str(domain[j]),open_at_cutoff=bool(j==len(w)-1 and w[j]==0),
                  bars=j-i,return_while_flat=float(end),peak_price_gain=float(s[peak]/s[0]-1),peak_day=str(domain[i+peak])))
            i=j
        rows.append(dict(asset=asset,parent=parent,spells=spells,counts=dict(total=len(spells),positive=sum(s['return_while_flat']>0 for s in spells),gained_over_10pct=sum(s['return_while_flat']>.1 for s in spells))))
    save(OUT/'rialzi-in-liquidita.json',dict(period=[str(START),str(END)],definition='Asset price result from the exit fill until the next entry fill or cut-off. A missed advance is measured over the full flat interval; a maximum favourable excursion is separately labelled. A hindsight comparison only, no assumed fill at the peak.',rows=rows))

if __name__=='__main__':main()
