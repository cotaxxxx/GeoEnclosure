/* Interval kernel for the Lagrange-point example (DERIVATION.md, sections 0, 4, 5, 7.1).
 *
 * binary64, round-to-nearest operations, then one nextafter step outward after
 * every operation.  No FMA contraction, no fast-math (see build.sh).
 * Every function returns 1 when all outputs are finite and the expression is
 * defined on the whole box, and 0 otherwise ("cannot be evaluated").
 *
 * Box layout: b = {x_lo, x_hi, y_lo, y_hi, mu_lo, mu_hi}  (lk_ge_phi/dphi: {x_lo, x_hi, mu_lo, mu_hi}).
 */
#include <fenv.h>
#include <float.h>
#include <math.h>

typedef struct { double lo, hi; } iv;

static inline double dn(double a) { return nextafter(a, -INFINITY); }
static inline double up(double a) { return nextafter(a, INFINITY); }
static inline double min2(double a, double b) { return a < b ? a : b; }
static inline double max2(double a, double b) { return a > b ? a : b; }

/* Sticky flag: set as soon as any operation yields a non-finite endpoint.  All inputs are
 * finite, so a NaN can only appear after an infinity, and the infinity is caught here. */
static int bad;
static inline iv mk(double lo, double hi) {
    iv r = {lo, hi};
    if (!(isfinite(lo) && isfinite(hi))) bad = 1;
    return r;
}
static inline iv iadd(iv a, iv b) { return mk(dn(a.lo + b.lo), up(a.hi + b.hi)); }
static inline iv isub(iv a, iv b) { return mk(dn(a.lo - b.hi), up(a.hi - b.lo)); }
static inline iv ineg(iv a) { return mk(-a.hi, -a.lo); }
static inline iv imul(iv a, iv b) {
    double p1 = a.lo * b.lo, p2 = a.lo * b.hi, p3 = a.hi * b.lo, p4 = a.hi * b.hi;
    return mk(dn(min2(min2(p1, p2), min2(p3, p4))), up(max2(max2(p1, p2), max2(p3, p4))));
}
/* caller guarantees that b does not contain 0 */
static inline iv idiv(iv a, iv b) {
    double p1 = a.lo / b.lo, p2 = a.lo / b.hi, p3 = a.hi / b.lo, p4 = a.hi / b.hi;
    return mk(dn(min2(min2(p1, p2), min2(p3, p4))), up(max2(max2(p1, p2), max2(p3, p4))));
}
static inline iv isqr(iv a) {
    double l = a.lo * a.lo, h = a.hi * a.hi;
    if (a.lo >= 0.0) return mk(max2(dn(l), 0.0), up(h));
    if (a.hi <= 0.0) return mk(max2(dn(h), 0.0), up(l));
    return mk(0.0, up(max2(l, h)));
}
/* caller guarantees a.lo > 0 */
static inline iv isqrt(iv a) { return mk(max2(dn(sqrt(a.lo)), 0.0), up(sqrt(a.hi))); }
static inline iv iabs(iv a) {
    if (a.lo >= 0.0) return a;
    if (a.hi <= 0.0) return ineg(a);
    return mk(0.0, max2(-a.lo, a.hi));
}
static inline int fin(iv a) { return !bad && isfinite(a.lo) && isfinite(a.hi); }

static const iv ONE = {1.0, 1.0}, TWO = {2.0, 2.0}, THREE = {3.0, 3.0};

/* bit 0: FLT_EVAL_METHOD == 0, bit 1: round-to-nearest, bit 2: 53-bit double, bit 3: radix 2 */
int lk_env(void) {
    int r = 0;
#if defined(FLT_EVAL_METHOD) && FLT_EVAL_METHOD == 0
    r |= 1;
#endif
    if (fegetround() == FE_TONEAREST) r |= 2;
    if (DBL_MANT_DIG == 53) r |= 4;
    if (FLT_RADIX == 2) r |= 8;
    return r;
}

/* basic operations, exported for the smoke checks: 0 add, 1 sub, 2 mul, 3 div, 4 sqr, 5 sqrt, 6 abs */
int lk_op(int op, const double a[2], const double b[2], double out[2]) {
    bad = 0;
    iv x = mk(a[0], a[1]), y = mk(b[0], b[1]), r;
    switch (op) {
    case 0: r = iadd(x, y); break;
    case 1: r = isub(x, y); break;
    case 2: r = imul(x, y); break;
    case 3: if (y.lo <= 0.0 && y.hi >= 0.0) return 0; r = idiv(x, y); break;
    case 4: r = isqr(x); break;
    case 5: if (!(x.lo > 0.0)) return 0; r = isqrt(x); break;
    case 6: r = iabs(x); break;
    default: return 0;
    }
    out[0] = r.lo; out[1] = r.hi;
    return fin(r);
}

typedef struct { iv x, y, mu, om, u, v, y2, s1, s2; } geom;

static void geometry(const double b[6], geom *g) {
    bad = 0;
    g->x = mk(b[0], b[1]); g->y = mk(b[2], b[3]); g->mu = mk(b[4], b[5]);
    g->om = isub(ONE, g->mu);          /* 1 - mu */
    g->u = iadd(g->x, g->mu);          /* u = x + mu */
    g->v = isub(g->u, ONE);            /* v = x - 1 + mu */
    g->y2 = isqr(g->y);
    g->s1 = iadd(isqr(g->u), g->y2);   /* r1^2 */
    g->s2 = iadd(isqr(g->v), g->y2);   /* r2^2 */
}

/* naive version: (Omega_x, Omega_y) exactly as written in (0.1). out = {Ox_lo, Ox_hi, Oy_lo, Oy_hi} */
int lk_naive_F(const double b[6], double out[4]) {
    geom g; geometry(b, &g);
    if (!(g.s1.lo > 0.0) || !(g.s2.lo > 0.0)) return 0;
    iv c1 = idiv(g.om, imul(g.s1, isqrt(g.s1)));   /* (1-mu)/r1^3 */
    iv c2 = idiv(g.mu, imul(g.s2, isqrt(g.s2)));   /* mu/r2^3 */
    iv ox = isub(isub(g.x, imul(c1, g.u)), imul(c2, g.v));
    iv oy = isub(isub(g.y, imul(c1, g.y)), imul(c2, g.y));
    out[0] = ox.lo; out[1] = ox.hi; out[2] = oy.lo; out[3] = oy.hi;
    return fin(ox) && fin(oy);
}

/* naive version: Hessian as written in (0.2). out = {Oxx, Oxy, Oyy} as lo,hi pairs */
int lk_naive_J(const double b[6], double out[6]) {
    geom g; geometry(b, &g);
    if (!(g.s1.lo > 0.0) || !(g.s2.lo > 0.0)) return 0;
    iv q1 = isqrt(g.s1), q2 = isqrt(g.s2);
    iv i31 = idiv(ONE, imul(g.s1, q1)), i32 = idiv(ONE, imul(g.s2, q2));               /* 1/r^3 */
    iv i51 = idiv(ONE, imul(isqr(g.s1), q1)), i52 = idiv(ONE, imul(isqr(g.s2), q2));   /* 1/r^5 */
    iv u2 = isqr(g.u), v2 = isqr(g.v);
    iv oxx = isub(isub(ONE, imul(g.om, isub(i31, imul(imul(THREE, u2), i51)))),
                  imul(g.mu, isub(i32, imul(imul(THREE, v2), i52))));
    iv oyy = isub(isub(ONE, imul(g.om, isub(i31, imul(imul(THREE, g.y2), i51)))),
                  imul(g.mu, isub(i32, imul(imul(THREE, g.y2), i52))));
    iv oxy = iadd(imul(imul(imul(imul(THREE, g.om), g.u), g.y), i51),
                  imul(imul(imul(imul(THREE, g.mu), g.v), g.y), i52));
    out[0] = oxx.lo; out[1] = oxx.hi; out[2] = oxy.lo; out[3] = oxy.hi; out[4] = oyy.lo; out[5] = oyy.hi;
    return fin(oxx) && fin(oxy) && fin(oyy);
}

/* GeoEnclosure version, off the axis: Q1 = u^2+y^2-1, Q2 = v^2+y^2-1. out = {Q1_lo, Q1_hi, Q2_lo, Q2_hi} */
int lk_ge_Q(const double b[6], double out[4]) {
    geom g; geometry(b, &g);
    iv q1 = isub(g.s1, ONE), q2 = isub(g.s2, ONE);
    out[0] = q1.lo; out[1] = q1.hi; out[2] = q2.lo; out[3] = q2.hi;
    return fin(q1) && fin(q2);
}

/* Jacobian of (Q1, Q2) in (x, y): {2u, 2y; 2v, 2y}. out = {2u, 2y, 2v} as lo,hi pairs */
int lk_ge_QJ(const double b[6], double out[6]) {
    geom g; geometry(b, &g);
    iv a = imul(TWO, g.u), c = imul(TWO, g.y), d = imul(TWO, g.v);
    out[0] = a.lo; out[1] = a.hi; out[2] = c.lo; out[3] = c.hi; out[4] = d.lo; out[5] = d.hi;
    return fin(a) && fin(c) && fin(d);
}

/* GeoEnclosure version, on the axis: phi of (5.3). b = {x_lo, x_hi, mu_lo, mu_hi}.
 * Defined only when u and v have definite signs on the box. */
int lk_ge_phi(const double b[4], double out[2]) {
    bad = 0;
    iv x = mk(b[0], b[1]), mu = mk(b[2], b[3]);
    iv om = isub(ONE, mu), u = iadd(x, mu), v = isub(u, ONE);
    int s1 = u.lo > 0.0 ? 1 : (u.hi < 0.0 ? -1 : 0);
    int s2 = v.lo > 0.0 ? 1 : (v.hi < 0.0 ? -1 : 0);
    if (s1 == 0 || s2 == 0) return 0;
    iv t1 = idiv(om, isqr(u)), t2 = idiv(mu, isqr(v));
    if (s1 < 0) t1 = ineg(t1);
    if (s2 < 0) t2 = ineg(t2);
    iv r = isub(isub(x, t1), t2);
    out[0] = r.lo; out[1] = r.hi;
    return fin(r);
}

/* phi' of (5.4): 1 + 2(1-mu)/|u|^3 + 2mu/|v|^3 */
int lk_ge_dphi(const double b[4], double out[2]) {
    bad = 0;
    iv x = mk(b[0], b[1]), mu = mk(b[2], b[3]);
    iv om = isub(ONE, mu), u = iadd(x, mu), v = isub(u, ONE);
    if (!(u.lo > 0.0 || u.hi < 0.0) || !(v.lo > 0.0 || v.hi < 0.0)) return 0;
    iv au = iabs(u), av = iabs(v);
    iv r = iadd(iadd(ONE, idiv(imul(TWO, om), imul(isqr(au), au))), idiv(imul(TWO, mu), imul(isqr(av), av)));
    out[0] = r.lo; out[1] = r.hi;
    return fin(r);
}
