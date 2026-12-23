"""Observation persistence benchmark only. No fitted extrapolation or blending."""
from .calibration import aware
from .mos21 import bounds
from .physics import finite

def persistence(observations,airport,issue,valid,max_age_minutes):
    if not finite(max_age_minutes) or max_age_minutes<0:raise ValueError("invalid observation age policy")
    issued,when=aware(issue),aware(valid)
    if not 0<=(when-issued).total_seconds()<=7200:
        return {"status":"OUTSIDE_0_2H_WINDOW"}
    candidates=[]
    for o in observations:
        if o.get("airport")!=airport:continue
        observed,available=aware(o["observed_at"]),aware(o["available_at"])
        if observed<=available<=issued and (issued-observed).total_seconds()/60<=max_age_minutes:
            lo,hi=bounds(o,"visibility")
            if (lo,hi)!=(None,None):candidates.append((observed,available,lo,hi))
    if not candidates:return {"status":"NO_FRESH_AVAILABLE_OBSERVATION"}
    best=max(candidates,key=lambda x:x[:2])
    return dict(status="PERSISTENCE_BENCHMARK_NOT_CALIBRATED",observed_at=best[0].isoformat(),
                available_at=best[1].isoformat(),visibility_interval_m=[best[2],best[3]])
