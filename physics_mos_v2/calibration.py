"""Single residual model. Train only on archived issued forecasts, not analysis."""
from dataclasses import dataclass
from datetime import datetime
import math
from statistics import median
from .physics import finite

def aware(s):
    dt=datetime.fromisoformat(s.replace("Z","+00:00"))
    if dt.tzinfo is None: raise ValueError("Explicit UTC offset required")
    return dt

@dataclass(frozen=True)
class Pair:
    airport:str
    source:str
    init:str
    issued:str
    valid:str
    observed_at:str
    available_at:str
    base:float
    observed:float
    censored:bool=False

def fit_visibility(pairs, *, train_end, airport, source, lead_min, lead_max, min_samples):
    """Median log(Vobs/Vraw), exact uncensored pairs. Output research candidate only.
    Cutoff excludes delayed obs and later forecasts. min_samples is caller policy."""
    stop=aware(train_end)
    if min_samples<1 or not 0<=lead_min<=lead_max:raise ValueError("Invalid training policy")
    residuals=[]; keys=set()
    for r in pairs:
        if r.airport!=airport or r.source!=source:continue
        init,issued,valid,obs,available=map(aware,(r.init,r.issued,r.valid,r.observed_at,r.available_at))
        lead=(valid-init).total_seconds()/3600
        if not init<=issued<=valid==obs<=available<stop or not lead_min<=lead<=lead_max:continue
        if r.censored or not finite(r.base,r.observed) or min(r.base,r.observed)<=0:continue
        key=(init,valid)
        if key in keys:raise ValueError("Duplicate cycle/valid pair")
        keys.add(key);residuals.append(math.log(r.observed/r.base))
    if len(residuals)<min_samples:return None
    return dict(airport=airport,source=source,lead_min=lead_min,lead_max=lead_max,
                train_end=train_end,n=len(residuals),log_visibility_bias=median(residuals),
                status="UNVALIDATED",version="vvtx-logbias-v1")

def apply_visibility(base,profile,*,airport,source,init,lead):
    if not finite(base) or base<=0:return None,"INSUFFICIENT_INPUT"
    if not profile:return base,"UNCALIBRATED"
    if (profile.get("airport")!=airport or profile.get("source")!=source or
        profile.get("version")!="vvtx-logbias-v1" or not profile["lead_min"]<=lead<=profile["lead_max"] or
        aware(profile["train_end"])>aware(init)):
        return base,"PROFILE_MISMATCH"
    bias=profile.get("log_visibility_bias")
    if not finite(bias):return base,"INVALID_PROFILE"
    try: value=base*math.exp(bias)
    except OverflowError:return base,"INVALID_PROFILE"
    if not finite(value) or value<=0:return base,"INVALID_PROFILE"
    return value,"SHADOW_UNVALIDATED"

@dataclass
class BiasKalman:
    """Scalar residual update; Q and R supplied/estimated by caller."""
    bias:float
    variance:float
    def update(self,residual,q,r):
        if not finite(self.bias,self.variance,residual,q,r) or min(self.variance,q)<0 or r<=0:
            raise ValueError("Invalid covariance")
        p=self.variance+q;k=p/(p+r)
        self.bias+=k*(residual-self.bias);self.variance=(1-k)*p
        return self.bias
