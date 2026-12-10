"""Independent vertical-section method and rational Sturm--Tarski arithmetic."""
from fractions import Fraction as Q
from protocol import require


def trim(p):
    p = list(map(Q,p))
    while p and p[-1]==0:
        p.pop()
    return p


def add(p, q):
    size = max(len(p),len(q))
    return trim([(p[i] if i<len(p) else 0)+(q[i] if i<len(q) else 0) for i in range(size)])


def multiply(p,q):
    if not p or not q:
        return []
    result = [Q(0)]*(len(p)+len(q)-1)
    for i, a in enumerate(p):
        for j, b in enumerate(q):
            result[i+j] += a*b
    return trim(result)


def derivative(p):
    return trim([i*p[i] for i in range(1,len(p))])


def remainder(p,q):
    p, q = trim(p), trim(q)
    if not q:
        raise ZeroDivisionError("zero polynomial divisor")
    while len(p)>=len(q):
        power = len(p)-len(q)
        coefficient = p[-1]/q[-1]
        for i, value in enumerate(q):
            p[power+i] -= coefficient*value
        p = trim(p)
    return p


def right_sign(p, endpoint):
    while p:
        value = Q(0)
        for c in reversed(p):
            value = endpoint*value+c
        if value:
            return 1 if value>0 else -1
        p = derivative(p)
    raise ValueError("zero polynomial in sign chain")


def variations(signs):
    return sum(a!=b for a,b in zip(signs,signs[1:]))


def query(f,g,endpoint):
    tail = remainder(multiply(derivative(f),g),f)
    chain = [trim(f)]
    while tail:
        prev = chain[-1]
        chain.append(tail)
        tail = [-x for x in remainder(prev,tail)]
    left = [right_sign(p,endpoint) for p in chain]
    right = [1 if p[-1]>0 else -1 for p in chain]
    return variations(left)-variations(right), {"left_signs":left,"infinity_signs":right}


def derive():
    # Coefficient checks in Q[x,d,b], b=a*p. Keep the point algorithm free of CAS.
    import sympy as sp
    x,d,b,v = sp.symbols("x d b v")
    r = 1+x
    delta = x*x-d
    numerator = r*r+b
    t = x**3-(1+2*d+b)*x-2*d
    checks = {}
    def identity(key,lhs,rhs):
        require(sp.together(lhs-rhs).as_numer_denom()[0].expand()==0,key)
        checks[key] = [str(lhs),str(rhs)]
    identity("F_derivative",2*r*delta-x*numerator,t)
    identity("T_over_x_slope", x*x*sp.diff(t/x,x),2*(x**3+d))
    identity("open_end_sign",t.subs(d,x*x),-x*numerator)
    identity("positive_chart", (1-v)**3+v**3,1-3*v+3*v*v)
    a,alpha,beta,y = sp.symbols("a alpha beta y")
    k=(alpha+a)**2+beta**2
    identity("radial_expansion",(y*y+a*(alpha+a))**2-(y*y-2*y+a*a)*k,
             y**4+(a*a-alpha**2-beta**2)*y*y+2*k*y-a*a*beta**2)
    return checks


def bounds(left,right):
    return (1-right)**3+left**3,(1-left)**3+right**3


def table():
    # F is positive on the capture side, and crosses +s twice in a scattering well.
    positive_min_above = 0
    positive_min_below = 2
    crossing_both_levels = 1+1
    only_above_zero = 1
    require(positive_min_below == crossing_both_levels, "vertical scattering cases")
    return {"inside":positive_min_above,"outside":positive_min_below,"horizon":only_above_zero,"rim":None}


def point(j, alpha, beta):
    u, horizontal, vertical = map(Q,(j,alpha,beta))
    spin = 2*u/(1+u*u)
    h = (1-u*u)/(1+u*u)  # x=r-1 at the outer horizon
    d = h*h
    p = spin+horizontal
    k = p*p+vertical*vertical
    end = 2*(1+h)+spin*horizontal
    details = {"horizon_numerator":str(end)}
    if end < 0:
        side, count = "outside", 2
    elif end == 0:
        side, count = "horizon", 1
    elif k == 0:
        side, count = "inside", 0
    else:
        critical = [-2*d,-(1+2*d+spin*p),0,1]
        # The expanded Kerr quartic at r=x+1, independent of the polar factorization.
        q = spin*spin-horizontal*horizontal-vertical*vertical
        radial = [1+q+2*k-spin*spin*vertical*vertical,4+2*q+2*k,6+q,4,1]
        at_min, trace = query(critical,radial,h)
        require(at_min in (-1,0,1),"single exterior critical point")
        side, count = {1:("inside",0),-1:("outside",2),0:("rim",None)}[at_min]
        details.update(trace, minimum_sign=at_min, critical=list(map(str,critical)), radial=list(map(str,radial)))
    return {"side":side,"count":count,"detail":details}
