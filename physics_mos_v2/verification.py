from math import sqrt
from .physics import finite

def ratio(a,b): return a/b if b else None

def continuous(obs,pred):
    if len(obs)!=len(pred):raise ValueError("length mismatch")
    errors=[p-o for o,p in zip(obs,pred) if finite(o,p)]
    n=len(errors)
    return dict(n=n,bias=ratio(sum(errors),n),mae=ratio(sum(map(abs,errors)),n),rmse=sqrt(sum(e*e for e in errors)/n) if n else None)

def below(obs,pred,threshold):
    if len(obs)!=len(pred):raise ValueError("length mismatch")
    a=[(o<threshold,p<threshold) for o,p in zip(obs,pred) if finite(o,p)]
    h=sum(o and p for o,p in a);m=sum(o and not p for o,p in a)
    f=sum(not o and p for o,p in a);c=len(a)-h-m-f
    hr=ratio((h+m)*(h+f),len(a))
    return dict(n=len(a),hits=h,misses=m,false_alarms=f,correct_negatives=c,pod=ratio(h,h+m),far=ratio(f,h+f),csi=ratio(h,h+m+f),ets=ratio(h-hr,h+m+f-hr) if hr is not None else None)

def brier(obs,prob):
    if len(obs)!=len(prob):raise ValueError("length mismatch")
    values=[(o,p) for o,p in zip(obs,prob) if finite(o,p)]
    if any(o not in (0,1) or not 0<=p<=1 for o,p in values):raise ValueError("invalid probability")
    return dict(n=len(values),brier=ratio(sum((p-o)**2 for o,p in values),len(values)))
