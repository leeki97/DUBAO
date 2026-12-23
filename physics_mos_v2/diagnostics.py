"""Conditional diagnostics, never official alerts or inferred certified RVR."""
import math
from . import physics as p

def theta_v_k(t_c, rh_pct, pressure_hpa):
    p.require(p.finite(t_c,rh_pct,pressure_hpa) and 0<=rh_pct<=100 and pressure_hpa>0)
    e=p.es_hpa(t_c)*rh_pct/100
    q=p.q_kgkg(e,pressure_hpa)
    return (t_c+273.15)*(1000/pressure_hpa)**(p.RD/1004.)*(1+(p.RV/p.RD-1)*q)

def wind_profile(levels):
    """AGL in m, known same-run winds; sampled vector changes, not LLWS alerts."""
    points=[]
    for z,s,d in levels:
        if p.finite(z) and z>=0 and p.finite(s) and s>=0:
            try: points.append((z,*p.uv(s,d)))
            except ValueError: pass
    points.sort()
    if len(set(x[0] for x in points))!=len(points):
        raise ValueError("duplicate wind heights")
    if len(points)<2:
        return {"status":"INSUFFICIENT_WIND_PROFILE","layers":[]}
    layers=[]
    for a,b in zip(points,points[1:]):
        layers.append(dict(lower_m_agl=a[0],upper_m_agl=b[0],**p.shear(a[1],a[2],b[1],b[2],a[0],b[0])))
    return dict(status="SAMPLED_NWP_NOT_ALERT",layers=layers,
                max_adjacent_delta_kt=max(x["delta_kt"] for x in layers),
                max_adjacent_gradient_s_inv=max(x["gradient_s_inv"] for x in layers),
                coverage_m_agl=[points[0][0],points[-1][0]])

def optical(lwc,radius,beta_other=None,light_cd=None,threshold_lux=None):
    """Only compute total MOR if independent non-fog extinction explicitly supplied.
    light range is optical point-source estimate, not a certified RVR."""
    try: fog=p.fog_beta(lwc,radius)
    except ValueError:return {"status":"INSUFFICIENT_OPTICAL_INPUT"}
    d={"status":"FOG_COMPONENT_ONLY","fog_extinction_m_inv":fog}
    if not p.finite(beta_other) or beta_other<0:return d
    beta=fog+beta_other
    d.update(status="ESTIMATED_HOMOGENEOUS_MOR",total_extinction_m_inv=beta,mor_m=p.mor_m(beta))
    if p.finite(light_cd,threshold_lux) and min(light_cd,threshold_lux)>0:
        d.update(estimated_light_range_m=p.light_range_m(beta,light_cd,threshold_lux))
    return d

def cloud_diagnostic(layers=None, *, complete=False, vv_ft=None, lcl_ft=None, cloud_low_pct=None):
    """Only explicit cloud layer bases and oktas can determine sampled ceiling.
    Low cloud fraction (0-3km) cannot locate cloud base or determine ceiling."""
    d={"lcl_ft_agl":lcl_ft,"low_cloud_fraction_pct":cloud_low_pct}
    try:
        d.update(p.ceiling(layers or [],vv_ft,complete))
    except (ValueError,TypeError):
        d.update(status="INVALID_LAYER_INPUT",ft=None)
    if d["status"]=="CEILING":d["status"]="SAMPLED_LAYER_CEILING"
    return d

def icing_layer(t_c,slwc_kg_m3):
    if not p.finite(t_c,slwc_kg_m3) or slwc_kg_m3<0:
        return "INSUFFICIENT_SUPERCOOLED_WATER_INPUT"
    if t_c<=0 and slwc_kg_m3>0:return "MODEL_SUPERCOOLED_LIQUID_PRESENT"
    if t_c>0 and slwc_kg_m3>0:return "INCONSISTENT_PHASE_INPUT"
    return "NO_SIGNAL_IN_THIS_SAMPLE_NOT_CLEARANCE"

def stability(z1,z2,t1,t2,rh1,rh2,p1,p2,s1,d1,s2,d2):
    th1,th2=theta_v_k(t1,rh1,p1),theta_v_k(t2,rh2,p2)
    u1,v1=p.uv(s1,d1);u2,v2=p.uv(s2,d2)
    p.require(p.finite(z1,z2) and z2>z1)
    n2=p.G*(th2-th1)/((th1+th2)/2*(z2-z1))
    return dict(n_squared_s_inv2=n2,bulk_richardson=p.richardson(th1,th2,u1,v1,u2,v2,z1,z2),
                status="PROFILE_DIAGNOSTIC_NOT_TURBULENCE_ALERT")
