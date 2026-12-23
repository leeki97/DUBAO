"""Offline archive pairing: exact UTC valid time, explicitly logged issue time."""
from .adapter import index,value,timestamp
from .calibration import aware
from .metar import parse
from .physics import finite

def archive_rows(inputs,airport,issued_at):
    source=inputs["ifs"];ix=index(source);init=aware(inputs["_model_cycles"]["ecmwf_ifs"])
    issued=aware(issued_at)
    if issued<init:raise ValueError("issued precedes init")
    rows=[]
    for when,i in sorted(ix.items()):
        if when<issued:continue
        v=value(source,i,"visibility",{"m":1})
        if not finite(v) or v<=0:continue
        rows.append(dict(airport=airport,source="ecmwf_ifs",init=init.isoformat(),issued=issued.isoformat(),valid=when.isoformat(),raw_visibility_m=v,
                         raw_temperature_c=value(source,i,"temperature_2m",{"°C":1}),
                         raw_dewpoint_c=value(source,i,"dew_point_2m",{"°C":1}),
                         raw_low_cloud_pct=value(source,i,"cloud_cover_low",{"%":1})))
    return rows

def join(forecasts,observations):
    idx={}
    for o in observations:
        k=(o["airport"],aware(o["observed_at"]))
        if k in idx:raise ValueError("multiple observations for identical time; resolve corrections explicitly")
        idx[k]=o
    rows=[]
    for f in forecasts:
        o=idx.get((f["airport"],aware(f["valid"])))
        if o:
            cols=("observed_at","available_at","vis_lower_m","vis_upper_m","ceiling_lower_ft","ceiling_upper_ft","ts")
            rows.append(dict(f,**{k:o.get(k) for k in cols}))
    return rows
