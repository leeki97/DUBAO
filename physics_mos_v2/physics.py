"""SI physics; explicit units in public function names. No trained coefficients."""
import math
G=9.80665
RD=287.05
RV=461.5
T0=288.15
P0=101325.
LAPSE=.0065
FT=1/.3048
KT=3600/1852
K=-math.log(.05)

def finite(*x):
    return all(type(v) in (float,int) and math.isfinite(v) for v in x)

def require(condition):
    if not condition: raise ValueError("Invalid or missing physical input")

def es_hpa(t_c, phase="water"):
    """Magnus approximation, water -45..60 C; ice -65..0 C."""
    require(finite(t_c))
    if phase=="water":
        require(-45<=t_c<=60); a,b=17.62,243.12
    elif phase=="ice":
        require(-65<=t_c<=0); a,b=22.46,272.62
    else: raise ValueError("unknown phase")
    return 6.112*math.exp(a*t_c/(b+t_c))

def humidity(t_c,td_c):
    require(finite(t_c,td_c) and td_c<=t_c)
    return 100*es_hpa(td_c)/es_hpa(t_c)

def q_kgkg(e_hpa,p_hpa):
    require(finite(e_hpa,p_hpa) and 0<=e_hpa<p_hpa)
    return .622*e_hpa/(p_hpa-.378*e_hpa)

def lcl_m(t_c,td_c):
    """Bolton LCL temperature, dry adiabatic height approximation; not ceiling."""
    humidity(t_c,td_c)
    t,td=t_c+273.15,td_c+273.15
    tl=1/(1/(td-56)+math.log(t/td)/800)+56
    return max(0,(t-tl)*1004./G)

def pressure(p_hpa,t_c,td_c,sensor_m=None,reference_m=None):
    """Station pressure, ideal humid-air density, ISA troposphere inverse."""
    require(finite(p_hpa,t_c,td_c) and p_hpa>0)
    humidity(t_c,td_c); e=es_hpa(td_c)
    require(e<p_hpa)
    t=t_c+273.15
    rho=100*((p_hpa-e)/RD+e/RV)/t
    n=G/(RD*LAPSE)
    pa=T0/LAPSE*(1-(p_hpa*100/P0)**(1/n))
    da=T0/LAPSE*(1-(rho/(P0/(RD*T0)))**(1/(n-1)))
    require(pa<=11000 and da<=11000)
    result=dict(density_kg_m3=rho,pressure_altitude_ft=pa*FT,density_altitude_ft=da*FT,isa_deviation_c=t-(T0-LAPSE*pa))
    if sensor_m is not None or reference_m is not None:
        require(finite(sensor_m,reference_m) and reference_m<11000)
        tv=p_hpa*100/(RD*rho)
        qfe=p_hpa*math.exp(-G*(reference_m-sensor_m)/(RD*tv))
        result.update(qfe_hpa=qfe,qnh_hpa=qfe*(1-LAPSE*reference_m/T0)**(-n))
    return result

def uv(speed_ms,from_deg):
    require(finite(speed_ms) and speed_ms>=0)
    if speed_ms==0: return (0.,0.)
    require(finite(from_deg) and 0<=from_deg<=360)
    a=math.radians(from_deg)
    return -speed_ms*math.sin(a),-speed_ms*math.cos(a)

def wind(u,v):
    require(finite(u,v))
    s=math.hypot(u,v)
    return s, None if s<1e-12 else math.degrees(math.atan2(-u,-v))%360

def runway(speed_ms,from_deg,heading_true_deg):
    require(finite(heading_true_deg) and 0<=heading_true_deg<=360)
    u,v=uv(speed_ms,from_deg); a=math.radians(heading_true_deg)
    h=-(u*math.sin(a)+v*math.cos(a))*KT
    c=-(u*math.cos(a)-v*math.sin(a))*KT
    return dict(headwind_kt=max(0,h),tailwind_kt=max(0,-h),crosswind_from_right_kt=c)

def shear(u1,v1,u2,v2,z1,z2):
    require(finite(u1,v1,u2,v2,z1,z2) and z2>z1)
    delta=math.hypot(u2-u1,v2-v1)
    return dict(delta_kt=delta*KT,gradient_s_inv=delta/(z2-z1))

def richardson(theta1,theta2,u1,v1,u2,v2,z1,z2):
    s=shear(u1,v1,u2,v2,z1,z2)
    require(finite(theta1,theta2) and min(theta1,theta2)>0)
    dv=s["delta_kt"]/KT
    return None if dv==0 else G*(theta2-theta1)*(z2-z1)/((theta1+theta2)/2*dv**2)

def neutral_wind(speed_ms,z1,z2,z0,d=0):
    require(finite(speed_ms,z1,z2,z0,d) and speed_ms>=0 and z0>0 and min(z1,z2)>d+z0)
    return speed_ms*math.log((z2-d)/z0)/math.log((z1-d)/z0)

def froude(speed_perp_ms,n_s_inv,height_m):
    require(finite(speed_perp_ms,n_s_inv,height_m) and n_s_inv>=0 and height_m>=0)
    return None if n_s_inv*height_m==0 else abs(speed_perp_ms)/(n_s_inv*height_m)

def orographic_lift(u,v,dhdx,dhdy):
    require(finite(u,v,dhdx,dhdy))
    return u*dhdx+v*dhdy

def fog_beta(lwc_kg_m3,r_m):
    require(finite(lwc_kg_m3,r_m) and lwc_kg_m3>=0 and r_m>0)
    return 3*lwc_kg_m3/(2*1000*r_m)

def mor_m(beta_m_inv):
    require(finite(beta_m_inv) and beta_m_inv>=0)
    return None if beta_m_inv==0 else K/beta_m_inv

def light_range_m(beta_m_inv,intensity_cd,threshold_lux):
    require(finite(beta_m_inv,intensity_cd,threshold_lux) and beta_m_inv>=0 and intensity_cd>0 and threshold_lux>0)
    hi=math.sqrt(intensity_cd/threshold_lux); lo=0.
    if beta_m_inv==0:return hi
    target=math.log(intensity_cd)-math.log(threshold_lux)
    for _ in range(80):
        mid=(hi+lo)/2
        if 2*math.log(mid)+beta_m_inv*mid>target:hi=mid
        else:lo=mid
    return (hi+lo)/2

def ceiling(layers,vertical_visibility_ft=None,complete=False):
    """Layers (base_ft_agl, okta); no ceiling only if complete profile/report."""
    if vertical_visibility_ft is not None:
        require(finite(vertical_visibility_ft) and vertical_visibility_ft>=0)
        return dict(status="OBSCURED",ft=vertical_visibility_ft)
    bases=[]
    for base,okta in layers:
        require(finite(base,okta) and base>=0 and 0<=okta<=8 and int(okta)==okta)
        if okta>=5:bases.append(base)
    return dict(status="CEILING" if bases else "NO_CEILING" if complete else "UNKNOWN",ft=min(bases) if bases else None)

def omega_to_w(omega_pa_s,p_hpa,tv_k):
    require(finite(omega_pa_s,p_hpa,tv_k) and p_hpa>0 and tv_k>0)
    return -omega_pa_s*RD*tv_k/(p_hpa*100*G)

def ideal_updraft_ms(cape_j_kg):
    require(finite(cape_j_kg) and cape_j_kg>=0)
    return math.sqrt(2*cape_j_kg)
