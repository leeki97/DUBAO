"""Research surface-layer diagnostic, not a runway wind forecast.
Businger-Dyer/Paulson integrated momentum function; stable linear coefficient 5
is a conventional approximation, not VVTX trained. Explicit applicability guard
(-2 <= z/L <= 1) is a conservative software policy, not a universal physical limit.
"""
import math
from .physics import G,finite,require

def psi_m(zeta):
    require(finite(zeta) and -2<=zeta<=1)
    if zeta>=0:return -5*zeta
    x=(1-16*zeta)**.25
    return 2*math.log((1+x)/2)+math.log((1+x*x)/2)-2*math.atan(x)+math.pi/2

def obukhov_length(u_star_ms,theta_v_k,w_theta_v_k_ms):
    require(finite(u_star_ms,theta_v_k,w_theta_v_k_ms) and u_star_ms>0 and theta_v_k>0)
    if w_theta_v_k_ms==0:return None  # explicit neutral limit
    return -u_star_ms**3*theta_v_k/(.4*G*w_theta_v_k_ms)

def wind_at_height(speed_ms,z_from_m,z_to_m,z0_m,displacement_m=0,*,length_m, surface_layer_top_m):
    require(finite(speed_ms,z_from_m,z_to_m,z0_m,displacement_m,surface_layer_top_m)
            and speed_ms>=0 and z0_m>0 and displacement_m>=0
            and min(z_from_m,z_to_m)>displacement_m+z0_m
            and max(z_from_m,z_to_m)<=surface_layer_top_m)
    if length_m is not None:require(finite(length_m) and length_m!=0)
    def f(z):
        h=z-displacement_m
        factor=math.log(h/z0_m)
        if length_m is not None:factor-=psi_m(h/length_m)-psi_m(z0_m/length_m)
        require(factor>0)
        return factor
    return speed_ms*f(z_to_m)/f(z_from_m)
