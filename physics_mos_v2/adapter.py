"""Shadow integration for original forecast_worker/compute.py.
Do not mutate operational output or infer official aviation observations.
"""
from copy import deepcopy
from datetime import timezone,timedelta,datetime
from . import physics as p
from .calibration import aware,apply_visibility
from . import diagnostics as diag, mos21, pbl
VN=timezone(timedelta(hours=7))
VERSION="physics-mos-v2.1-shadow"
KEY="physics_mos_v2"

def timestamp(s,offset=None):
    dt=datetime.fromisoformat(s.replace("Z","+00:00"))
    if dt.tzinfo is None:
        if offset is None:raise ValueError("missing timezone")
        dt=dt.replace(tzinfo=timezone(timedelta(seconds=offset)))
    return dt.astimezone(timezone.utc)

def index(source):
    offset=source.get("utc_offset_seconds")
    if type(offset) is not int or abs(offset)>50400:raise ValueError("invalid UTC offset")
    stamps=[timestamp(s,offset) for s in source["hourly"]["time"]]
    if len(set(stamps))!=len(stamps):raise ValueError("duplicate valid time")
    return {t:i for i,t in enumerate(stamps)}

def value(source,i,key,units):
    try:
        a=source["hourly"][key][i];u=source["hourly_units"][key]
        if u not in units or not p.finite(a):return None
        return a*units[u]
    except (KeyError,IndexError,TypeError):return None

def enrich(rows, inputs, code, *, profile=None, site=None):
    """Return copies with V2 research metadata. Raw IFS only, no stacked correction."""
    out=deepcopy(rows)
    if code!="VVTX":return out
    site=site or {}
    fields={"temperature_2m":{"°C":1},"dew_point_2m":{"°C":1},
        "visibility":{"m":1},"surface_pressure":{"hPa":1,"Pa":.01},
        "wind_speed_10m":{"km/h":1/3.6,"m/s":1,"kn":1/p.KT},
        "wind_gusts_10m":{"km/h":1/3.6,"m/s":1,"kn":1/p.KT},
        "wind_direction_10m":{"°":1},"cape":{"J/kg":1},
        "temperature_925hPa":{"°C":1},"relative_humidity_925hPa":{"%":1},
        "cloud_cover_low":{"%":1},"cloud_cover":{"%":1},"precipitation":{"mm":1},
        "relative_humidity_2m":{"%":1},"weather_code":{"wmo code":1,"WMO code":1}}
    for z in (80,120,180):
        fields[f"wind_speed_{z}m"]={"km/h":1/3.6,"m/s":1,"kn":1/p.KT}
        fields[f"wind_direction_{z}m"]={"°":1}
    source=inputs.get("ifs") or {}
    try: ix=index(source);run=aware(inputs["_model_cycles"]["ecmwf_ifs"])
    except (ValueError,KeyError,TypeError,AttributeError,OverflowError):ix={};run=None
    best=inputs.get("best_match") or {}
    try: bix=index(best)
    except (ValueError,KeyError,TypeError,AttributeError,OverflowError):bix={}
    for row in out:
        meta=row.setdefault("mos_values",{}) or {}
        row["mos_values"]=meta
        if isinstance(meta.get(KEY),dict) and meta[KEY].get("version")==VERSION:continue
        d={"version":VERSION,"mode":"SHADOW","official":False,"source":"ecmwf_ifs","flags":[]}
        meta[KEY]=d
        try:when=timestamp(row["forecast_time"],25200)
        except (ValueError,KeyError,TypeError):d["flags"].append("INVALID_TIME");continue
        if when not in ix or run is None or when<run:
            d["flags"].append("NO_VALID_IFS_CYCLE");continue
        lead=(when-run).total_seconds()/3600
        i=ix[when]
        raw={k:value(source,i,k,u) for k,u in fields.items()}
        d.update(raw=raw,model_init_utc=run.isoformat(),valid_utc=when.isoformat(),lead_h=lead)
        t,td=raw["temperature_2m"],raw["dew_point_2m"]
        try:
            d["rh_pct"]=p.humidity(t,td);d["lcl_ft_agl"]=p.lcl_m(t,td)*p.FT
        except ValueError:d["flags"].append("THERMODYNAMIC_INPUT_MISSING_OR_INVALID")
        speed,angle=raw["wind_speed_10m"],raw["wind_direction_10m"]
        try:
            u,v=p.uv(speed,angle)
            d["wind_uv_ms"]=[u,v];d["wind_speed_kt"]=speed*p.KT
            d["wind_from_true_deg"]=p.wind(u,v)[1]
            if p.finite(raw["wind_gusts_10m"]) and raw["wind_gusts_10m"]>=speed:
                d["gust_kt"]=raw["wind_gusts_10m"]*p.KT
            else:d["flags"].append("GUST_UNAVAILABLE_OR_INCONSISTENT")
            if p.finite(site.get("runway_true_deg")):
                d["runway_wind"]=p.runway(speed,angle,site["runway_true_deg"])
        except ValueError:d["flags"].append("WIND_INPUT_MISSING_OR_INVALID")
        # IFS pressure is used only if present, never substitute MSLP or 1013.
        ps=raw["surface_pressure"]
        if ps is None and when in bix:
            # Best Match pressure is stored as separate provenance, no mixed-source density.
            d["best_match_surface_pressure_hpa"]=value(best,bix[when],"surface_pressure",fields["surface_pressure"])
        try:
            elevations=(site.get("pressure_sensor_m"),site.get("qfe_reference_m"))
            d["pressure"]=p.pressure(ps,t,td,*elevations)
        except ValueError:d["flags"].append("PRESSURE_INPUT_MISSING_OR_INVALID")
        try:
            pred,status=apply_visibility(raw["visibility"],None if profile and profile.get("version")==mos21.VERSION else profile,airport=code,source="ecmwf_ifs",init=run.isoformat(),lead=lead)
        except (ValueError,KeyError,TypeError,OverflowError):
            pred,status=raw["visibility"],"INVALID_PROFILE"
        d.update(visibility_candidate_m=pred,visibility_status=status)
        # IFS raw low-cloud area fraction is not layer ceiling.
        cloud=raw.get("cloud_cover_low")
        d["cloud_diagnostic"]=diag.cloud_diagnostic(lcl_ft=d.get("lcl_ft_agl"),cloud_low_pct=cloud if p.finite(cloud) and 0<=cloud<=100 else None)
        d["ceiling_status"]="UNKNOWN_NO_LAYER_PROFILE"
        d["rvr_status"]="INSUFFICIENT_OPTICAL_INPUT"
        levels=[(z,raw.get(f"wind_speed_{z}m"),raw.get(f"wind_direction_{z}m")) for z in (10,80,120,180)]
        d["llws_diagnostic"]=diag.wind_profile(levels)
        d["llws_status"]=d["llws_diagnostic"]["status"]
        d["hazard_status"]="NO_CALIBRATED_HAZARD_FORECAST"
        if profile and profile.get("version")==mos21.VERSION:
            try:
                research=({"status":"SYNTHETIC_PROFILE_REJECTED"} if profile.get("synthetic_demo_only") else mos21.predict(profile,code,"ecmwf_ifs",run.isoformat(),lead,raw["visibility"],valid=when.isoformat(),t=t,td=td,low_cloud=cloud))
                d["mos21"]=research
                d["visibility_status"]=research["status"]
                if "visibility_candidate_m" in research:d["visibility_candidate_m"]=research["visibility_candidate_m"]
            except (ValueError,KeyError,TypeError,OverflowError,AttributeError):
                d["flags"].append("INVALID_MOS21_PROFILE")
        # Optional independently supplied same-cycle normalized profile.
        # No use of these diagnostics as ML residual features until validated.
        try:
            supplied=inputs.get("_research_profiles",[])
            matches=[q for q in supplied if q.get("source")=="ecmwf_ifs" and aware(q["init"])==run and aware(q["valid"])==when]
            if len(matches)>1:raise ValueError("duplicate profile")
            if matches:
                q=matches[0]
                d["cloud_diagnostic"]=diag.cloud_diagnostic(q.get("cloud_layers_ft_okta"),complete=q.get("cloud_complete") is True,
                    vv_ft=q.get("vertical_visibility_ft"),lcl_ft=d.get("lcl_ft_agl"),cloud_low_pct=d["cloud_diagnostic"]["low_cloud_fraction_pct"])
                d["ceiling_status"]=d["cloud_diagnostic"]["status"]
                o=q.get("optics") or {}
                d["optical_diagnostic"]=diag.optical(o.get("lwc_kg_m3"),o.get("radius_m"),o.get("beta_other_m_inv"),o.get("intensity_cd"),o.get("threshold_lux"))
                d["icing_samples"]=[{"z_m_agl":x["z_m_agl"],"status":diag.icing_layer(x.get("t_c"),x.get("slwc_kg_m3"))}
                    for x in q.get("icing_levels",[]) if p.finite(x.get("z_m_agl")) and x["z_m_agl"]>=0]
                # Point light range is never an official or certified RVR.
        except (ValueError,KeyError,TypeError,AttributeError,OverflowError):
            d["flags"].append("INVALID_SUPPLEMENTAL_PROFILE")
        if p.finite(raw["cape"]) and raw["cape"]>=0:
            d["ideal_updraft_ms"]=p.ideal_updraft_ms(raw["cape"])
        # Terrain parameters must be independently verified. Only a diagnostic.
        if "wind_uv_ms" in d and p.finite(site.get("dhdx"),site.get("dhdy")):
            d["terrain_lift_ms"]=p.orographic_lift(*d["wind_uv_ms"],site["dhdx"],site["dhdy"])
        # Explicit surface-layer metadata only; do not guess L/z0 from humidity.
        if "wind_uv_ms" in d and isinstance(site.get("surface_layer"),dict):
            b=site["surface_layer"]
            try:
                if b.get("neutral") is True:length=None
                else:length=pbl.obukhov_length(b["u_star_ms"],b["theta_v_k"],b["w_theta_v_k_ms"])
                d["surface_layer_diagnostic"]={"status":"ASSUMED_HOMOGENEOUS_SURFACE_LAYER",
                    "obukhov_length_m":length,"wind_at_target_height_ms":pbl.wind_at_height(speed,10,b["target_height_m"],b["z0_m"],b.get("displacement_m",0),length_m=length,surface_layer_top_m=b["surface_layer_top_m"])}
            except (ValueError,KeyError,TypeError,OverflowError):
                d["flags"].append("INVALID_SURFACE_LAYER_INPUT")
    return out
