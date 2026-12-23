"""Empirical interval-aware MOS. No fitted constants shipped.
Group by lead window + raw visibility category, with lead-only fallback.
Threshold probability bounds include ambiguous censored observations.
"""
import math
from collections import defaultdict
from datetime import timezone,timedelta
from statistics import median
from .calibration import aware
from .physics import finite
from .verification import continuous,below
VERSION="interval-mos-2.1"
THRESHOLDS={"visibility":[200,500,800,1000,1500,3000,5000,10000],
            "ceiling":[100,200,300,500,1000,1500,3000,5000],"ts":[1]}
LEADS=((0,2),(2,6),(6,12),(12,24),(24,48),(48,72))
VIS_BINS=(500,1000,3000,5000,10000)

def band(x,edges):return sum(x>=e for e in edges)
def lead_band(lead):
    for a,b in LEADS:
        if a<=lead<b or (b==72 and lead==72):return f"{a}-{b}"
    return None

def bounds(row,target):
    if target=="ts":
        y=row.get("ts")
        return (int(y),int(y)) if type(y) is bool else (None,None)
    a,b=("vis_lower_m","vis_upper_m") if target=="visibility" else ("ceiling_lower_ft","ceiling_upper_ft")
    lo,hi=row.get(a),row.get(b)
    if lo is not None and (not finite(lo) or lo<0):raise ValueError("invalid lower bound")
    if hi is not None and (not finite(hi) or hi<0):raise ValueError("invalid upper bound")
    if lo is not None and hi is not None and lo>hi:raise ValueError("inverted interval")
    return lo,hi

def event(lo,hi,threshold,target):
    # Non-exact finite intervals are lower inclusive, upper exclusive.
    if target=="ts":return lo if lo is not None else None
    if lo is not None and hi==lo:return int(lo<threshold)
    if hi is not None and hi<=threshold:return 1
    if lo is not None and lo>=threshold:return 0
    return None

def validate(row):
    times=[aware(row[k]) for k in ("init","issued","valid","observed_at","available_at")]
    init,issued,valid,obs,avail=times
    if not init<=issued<=valid==obs<=avail:raise ValueError("time leakage or unmatched observation")
    if not row["airport"] or not row["source"]:raise ValueError("missing station/source")
    v=row.get("raw_visibility_m")
    if not finite(v) or v<=0:raise ValueError("invalid raw visibility")
    for target in THRESHOLDS:bounds(row,target)
    return times,(valid-init).total_seconds()/3600

def regime_features(valid,t,td,low_cloud):
    # Fixed research bin definitions, not calibrated physical thresholds.
    month=aware(valid).astimezone(timezone(timedelta(hours=7))).month
    season=(month%12)//3  # DJF, MAM, JJA, SON
    if not finite(t,td,low_cloud) or td>t or not 0<=low_cloud<=100:return None
    return f"q{season}:spread{band(t-td,(1,3))}:cloud{band(low_cloud,(25,75))}"

def key(row,lead):
    return (row["airport"],row["source"],lead_band(lead))

def summarize(rows):
    out={"n":len(rows),"events":{}}
    for target,limits in THRESHOLDS.items():
        labels=[bounds(r,target) for r in rows]
        labels=[x for x in labels if x!=(None,None)]
        for threshold in limits:
            flags=[event(*x,threshold,target) for x in labels]
            n=len(flags);yes=flags.count(1);unknown=flags.count(None)
            out["events"][f"{target}:{threshold}"]={"n":n,"yes":yes,"ambiguous":unknown,
                "p_lower":yes/n if n else None,"p_upper":(yes+unknown)/n if n else None}
    # Median log residual partially identified by interval endpoints. Censoring never converted to exact.
    los=[];his=[]
    for r in rows:
        lo,hi=bounds(r,"visibility");base=r["raw_visibility_m"]
        if lo is None and hi is None:continue
        los.append(math.log(lo/base) if lo is not None and lo>0 else -math.inf)
        his.append(math.log(hi/base) if hi is not None and hi>0 else math.inf if hi is None else -math.inf)
    def as_num(v):return v if math.isfinite(v) else None
    if los:out["log_median_bounds"]=[as_num(median(los)),as_num(median(his))]
    out["residual_n"]=len(los)
    return out

def train(rows,cutoff,min_samples):
    if type(min_samples) is not int or min_samples<1:raise ValueError("min_samples must be positive integer")
    stop=aware(cutoff);groups=defaultdict(list);seen=set()
    for row in rows:
        times,h=validate(row);init,issued,valid,obs,avail=times
        if avail>=stop or lead_band(h) is None:continue
        ident=(row["airport"],row["source"],init,valid)
        if ident in seen:raise ValueError("duplicate issued forecast pair")
        seen.add(ident)
        k=key(row,h)
        groups[k+("*",)].append(row)
        visband=str(band(row["raw_visibility_m"],VIS_BINS))
        groups[k+(visband,)].append(row)
        regime=regime_features(row["valid"],row.get("raw_temperature_c"),row.get("raw_dewpoint_c"),row.get("raw_low_cloud_pct"))
        if regime:groups[k+(visband+"|"+regime,)].append(row)
    return {"version":VERSION,"status":"UNVALIDATED_RESEARCH","cutoff":cutoff,"min_samples":min_samples,
            "groups":[{"key":list(k),**summarize(v)} for k,v in sorted(groups.items()) if len(v)>=min_samples]}

def predict(profile,airport,source,init,lead,raw_visibility_m, *,valid=None,t=None,td=None,low_cloud=None):
    if not finite(raw_visibility_m,lead) or raw_visibility_m<=0 or lead_band(lead) is None:
        return {"status":"INSUFFICIENT_INPUT"}
    if not profile:return {"status":"UNCALIBRATED"}
    if profile.get("version")!=VERSION or aware(profile["cutoff"])>aware(init):
        return {"status":"PROFILE_MISMATCH"}
    k=[airport,source,lead_band(lead)]
    groups={tuple(g["key"]):g for g in profile["groups"]}
    visband=str(band(raw_visibility_m,VIS_BINS))
    regime=regime_features(valid,t,td,low_cloud) if valid else None
    g=(groups.get(tuple(k+[visband+"|"+regime])) if regime else None) or groups.get(tuple(k+[visband])) or groups.get(tuple(k+["*"]))
    if not g:return {"status":"INSUFFICIENT_TRAINING"}
    d={"status":"SHADOW_UNVALIDATED","group":g["key"],"n":g["n"],"events":{
        k:v for k,v in g["events"].items() if v["n"]>=profile["min_samples"]}}
    lo,hi=g.get("log_median_bounds",[None,None])
    def scaled(x):return raw_visibility_m*math.exp(x) if x is not None else None
    if g["residual_n"]>=profile["min_samples"]:
        d["visibility_median_interval_m"]=[scaled(lo),scaled(hi)]
        if lo is not None and hi is not None:d["visibility_candidate_m"]=scaled((lo+hi)/2)
    return d

def evaluate(rows,profile):
    """Independent temporal holdout, same paired known events for baseline and candidate.
    Probability range scored via interval of squared error, not fabricated midpoint."""
    scores=defaultdict(lambda:{"n":0,"brier_min_sum":0.,"brier_max_sum":0.,"baseline_brier_sum":0.})
    counts={"holdout_rows":0,"fitted_rows":0}
    stop=aware(profile["cutoff"]); seen=set(); exact_obs=[]; exact_raw=[]; exact_candidate=[]; categorical=defaultdict(lambda:[[],[],[]])
    for row in rows:
        times,h=validate(row);init,_,valid,_,_=times
        if init<stop:continue
        ident=(row["airport"],row["source"],init,valid)
        if ident in seen:raise ValueError("duplicate holdout pair")
        seen.add(ident);counts["holdout_rows"]+=1
        d=predict(profile,row["airport"],row["source"],row["init"],h,row["raw_visibility_m"],
                  valid=row["valid"],t=row.get("raw_temperature_c"),td=row.get("raw_dewpoint_c"),low_cloud=row.get("raw_low_cloud_pct"))
        if d["status"]!="SHADOW_UNVALIDATED":continue
        counts["fitted_rows"]+=1
        candidate=d.get("visibility_candidate_m")
        vlo,vhi=bounds(row,"visibility")
        if finite(candidate):
            if vlo is not None and vlo==vhi:
                exact_obs.append(vlo);exact_raw.append(row["raw_visibility_m"]);exact_candidate.append(candidate)
            for threshold in THRESHOLDS["visibility"]:
                label=event(vlo,vhi,threshold,"visibility")
                if label is not None:
                    obs,raw,cand=categorical[threshold]
                    # encode true event as 0 and non-event as 1 for below(...,.5)
                    obs.append(1-label);raw.append(int(row["raw_visibility_m"]>=threshold));cand.append(int(candidate>=threshold))
        for name,event_data in d["events"].items():
            target,t=name.split(":");t=int(t)
            y=event(*bounds(row,target),t,target)
            if y is None:continue
            lo,hi=event_data["p_lower"],event_data["p_upper"]
            score=scores[name];score["n"]+=1
            a,b=(lo-y)**2,(hi-y)**2
            score["brier_min_sum"]+=min(a,b);score["brier_max_sum"]+=max(a,b)
            if target=="visibility":score["baseline_brier_sum"]+=(int(row["raw_visibility_m"]<t)-y)**2
    result={}
    for name,s in sorted(scores.items()):
        n=s["n"]
        result[name]={"n":n,"brier_lower":s["brier_min_sum"]/n,"brier_upper":s["brier_max_sum"]/n,
                      "raw_deterministic_brier":s["baseline_brier_sum"]/n if name.startswith("visibility:") else None}
    return dict(status="RESEARCH_HOLDOUT",**counts,events=result,
                continuous_exact_only={"raw":continuous(exact_obs,exact_raw),"candidate":continuous(exact_obs,exact_candidate)},
                categorical_candidate={str(k):{"raw":below(v[0],v[1],.5),"candidate":below(v[0],v[2],.5)} for k,v in categorical.items()})
