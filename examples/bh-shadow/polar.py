"""Producer: ray envelope of the geometrical rim and separate quartic Sturm count."""
from fractions import Fraction as Q
import sympy as sp
from protocol import CFG, Stop, pack, require


def derive():
    r, a, p, k, v = sp.symbols("r a p k v")
    delta = r*r-2*r+a*a
    n = r*r-3*r+2*a*a
    checks = {}
    def identity(key, left, right):
        require(sp.cancel(left-right)==0, key)
        checks[key] = [str(left),str(right)]
    identity("envelope_derivative", r*(r-1)-2*delta, -n)
    identity("angular_slope", sp.diff(n,r)*delta-(r-1)*n, (r-1)**3+1-a*a)
    identity("upper_bracket", (4+2*a*a)**2-4*a*a*(8+a*a), 16*(1-a*a))
    identity("weight", v**3+(1-v)**3, sp.Rational(1,4)+3*(v-sp.Rational(1,2))**2)
    ap = 2*r*delta/(r-1)-r*r
    critical_k = 4*r*r*delta/(r-1)**2
    identity("critical_R", (r*r+ap)**2-critical_k*delta, 0)
    identity("critical_R_prime", 4*r*(r*r+ap)-2*(r-1)*critical_k, 0)
    identity("bardeen_alpha", ap-a*a, (r*r*(r-3)+a*a*(r+1))/(r-1))
    identity("bardeen_beta_squared", a*a*critical_k-ap**2, r**3*(4*a*a-r*(r-3)**2)/(r-1)**2)
    identity("horizon_line", (r*r+a*p).subs(a*p, -r*r), 0)
    return checks


def bounds(left,right):
    half = Q(1,2)
    near = 0 if left<=half<=right else min(abs(left-half),abs(right-half))
    far = max(abs(left-half),abs(right-half))
    return Q(1,4)+3*near**2, Q(1,4)+3*far**2


def table():
    # Counts on the h-decreasing, h-increasing and j-decreasing branches.
    inside = (0,0,0)
    above_endpoint = (1,1,0)
    below_endpoint = (1,0,1)
    at_endpoint = (1,0,0)
    require(sum(above_endpoint)==sum(below_endpoint),"two outer regimes")
    return {"inside":sum(inside),"outside":sum(above_endpoint),"horizon":sum(at_endpoint),"rim":None}


def sign(x):
    return (x>0)-(x<0)


def compare_radicals(a, square_a, b, square_b):
    """Sign of a sqrt(square_a) - b sqrt(square_b), including zero."""
    sa = sign(a) if square_a else 0
    sb = sign(b) if square_b else 0
    if sa != sb:
        return sign(sa-sb)
    return sa*sign(a*a*square_a-b*b*square_b)


def positive_roots(poly):
    # count_roots includes the finite endpoint; remove precisely its factors.
    z = poly.gens[0]
    while poly.degree()>0 and poly.eval(0)==0:
        poly = poly.exquo(sp.Poly(z,z,domain="QQ"))
    return int(poly.sqf_part().count_roots(0,sp.oo)) if poly.degree()>0 else 0


def point(j, alpha, beta):
    j, alpha, beta = map(Q,(j,alpha,beta))
    a = 2*j/(1+j*j)
    horizon = 2/(1+j*j)
    p = alpha+a
    k = p*p+beta*beta
    z = sp.Symbol("z")
    r = z+horizon
    quartic = sp.Poly((r*r+a*p)**2-k*(r*r-2*r+a*a), z, domain="QQ")
    count = positive_roots(quartic)
    detail = {"quartic_in_r_minus_horizon":list(map(str,quartic.all_coeffs())),"sturm_count":count}
    if horizon*horizon+a*p == 0:
        side = "horizon"
    elif not k:
        side = "inside"
    elif not a:
        side = "inside" if k<27 else "outside" if k>27 else "rim"
    elif positive_roots(quartic.gcd(quartic.diff())):
        side = "rim"
    else:
        def delta(x):
            return x*x-2*x+a*a
        left, right = horizon, Q(4)
        for i in range(CFG["ray_bisections"]):
            mid = (left+right)/2
            n = mid*mid-3*mid+2*a*a
            slope = compare_radicals(n,k,2*a*p,delta(mid))
            if slope <= 0:
                left = mid
            if slope >= 0:
                right = mid
            lo = compare_radicals(1,k*delta(left),right*right+a*p,1)
            hi = compare_radicals(1,k*delta(right),left*left+a*p,1)
            if lo>0 or hi<0:
                side = "outside" if lo>0 else "inside"
                detail.update(critical_radius=pack((left,right)), envelope_signs=[lo,hi], bisections=i+1)
                break
        else:
            raise Stop("UNRESOLVED")
    return {"side":side,"count":None if side=="rim" else count,"detail":detail}
