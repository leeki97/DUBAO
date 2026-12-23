"""Restricted ICAO metric METAR tokenizer; no decoding of US SM or RVR.
Explicit full observation timestamp required (month cannot be inferred safely).
Unknown or unsupported elements stay null. Never reconstruct official reports.
"""
import re
from datetime import timezone
from .calibration import aware

def parse(report, observed_at, available_at):
    obs,avail=aware(observed_at),aware(available_at)
    if avail<obs:raise ValueError("observation available before observed")
    tokens=report.strip().rstrip("=").split()
    if tokens and tokens[0] in ("METAR","SPECI"):tokens=tokens[1:]
    if tokens and tokens[0] in ("COR","AUTO"):tokens=tokens[1:]
    if len(tokens)<2 or not re.fullmatch("[A-Z]{4}",tokens[0]):raise ValueError("missing station")
    station=tokens[0];stamp=tokens[1]
    if stamp!=obs.astimezone(timezone.utc).strftime("%d%H%MZ"):
        raise ValueError("METAR day/time does not match full timestamp")
    tokens=tokens[2:];body=[]
    for t in tokens:
        if t in ("RMK","BECMG","TEMPO","NOSIG","PROB30","PROB40") or re.fullmatch(r"(?:FM|TL|AT)\d{4,6}",t):break
        body.append(t)
    out=dict(airport=station,observed_at=observed_at,available_at=available_at,
             vis_lower_m=None,vis_upper_m=None,ceiling_lower_ft=None,ceiling_upper_ft=None,
             ceiling_state="UNKNOWN",ts=None,weather_tokens=[])
    if "NIL" in body:return out
    # Prevailing visibility only: first group following the wind (optional directional variation).
    wind_i=next((i for i,t in enumerate(body) if re.fullmatch(r"(?:\d{3}|VRB|///)(?:\d{2,3}|//)(?:G\d{2,3})?(?:KT|MPS)",t)),None)
    tail=body[wind_i+1:] if wind_i is not None else []
    if tail and re.fullmatch(r"\d{3}V\d{3}",tail[0]):tail=tail[1:]
    first=tail[0] if tail else ""
    if first=="CAVOK":
        out.update(vis_lower_m=10000,ceiling_state="CAVOK_NO_LOW_CEILING",ceiling_lower_ft=5000,ts=False)
    elif re.fullmatch(r"\d{4}",first):
        n=int(first)
        # 0000 means below 50 m; 9999 is 10 km or more. Others are reported bins.
        if n==9999:out["vis_lower_m"]=10000
        elif n==0:out.update(vis_lower_m=0,vis_upper_m=50)
        elif n<=9998:
            step=50 if n<800 else 100 if n<5000 else 1000
            if n%step==0:out.update(vis_lower_m=n,vis_upper_m=n+step)
    bases=[];partial=False;cloud_seen=False
    for t in tail:
        m=re.fullmatch(r"(FEW|SCT|BKN|OVC|VV)(\d{3}|///)(?:CB|TCU|///)?",t)
        if m:
            cloud_seen=True
            if m[1] in ("BKN","OVC","VV"):
                if m[2]=="///":partial=True
                else:bases.append(int(m[2])*100)
    if partial:out["ceiling_state"]="UNKNOWN_LAYER_HEIGHT"
    elif bases and first!="CAVOK":
        base=min(bases);out.update(ceiling_state="REPORTED",ceiling_lower_ft=base,ceiling_upper_ft=base+100)
    elif first!="CAVOK" and ("NSC" in tail or "SKC" in tail or "NCD" in tail):
        # NSC/NCD/SKC do not prove absence at every altitude.
        out["ceiling_state"]="NO_REPORTED_SIGNIFICANT_CEILING"
        if "NSC" in tail:out["ceiling_lower_ft"]=5000
    elif cloud_seen and first!="CAVOK":out["ceiling_state"]="NO_REPORTED_CEILING"
    if first!="CAVOK":
        weather=[t for t in tail if re.fullmatch(r"(?:[+-]|VC)?(?:MI|PR|BC|DR|BL|SH|TS|FZ)?(?:DZ|RA|SN|SG|IC|PL|GR|GS|UP|BR|FG|FU|VA|DU|SA|HZ|PY|PO|SQ|FC|SS|DS)+|TS|VCTS",t)]
        out["weather_tokens"]=weather
        if any(t.lstrip("+-").startswith("TS") for t in weather):out["ts"]=True
        # No infer false from a missing weather token; explicit negatives can be supplied in normalized labels.
        elif weather and not any(t.startswith("VC") for t in weather):out["ts"]=False
    return out
