"""Presence-area ranks against a full background histogram, not conventional ROC."""
from collections import Counter
from bisect import bisect_left
import math
def evaluate(background_histogram,site_scores):
    hist={float(k):int(v) for k,v in background_histogram.items()}
    if not hist or any(not math.isfinite(k) or not 0<=k<=1 or v<=0 for k,v in hist.items()):raise ValueError('Positive counts and finite scores in [0,1] required')
    sites=[float(v) for v in site_scores]
    if not sites or any(v not in hist for v in sites):raise ValueError('Sites must be exact stored background scores; deduplicate spatial cells before supplying scores')
    levels=sorted(hist,reverse=True);n=sum(hist.values());m=len(sites);area=[0.0];presence=[0.0];used=0
    for level in levels:
        used+=hist[level];area.append(used/n);presence.append(sum(x>=level for x in sites)/m)
    integral=sum((area[i]-area[i-1])*(presence[i]+presence[i-1])/2 for i in range(1,len(area)))
    midrank=sum((sum(count for level,count in hist.items() if level<score)+hist[score]/2)/n for score in sites)/m
    if abs(integral-midrank)>1e-12:raise AssertionError('Tie-aware rank identity failed')
    return {'area':area,'presence':presence,'integral':integral,'mean_midrank':midrank,'n_sites':m,'background_cells':n,'conventional_ROC':False}
