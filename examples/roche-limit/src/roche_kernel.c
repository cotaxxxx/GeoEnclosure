/* Interval kernel for the Roche-limit example (DERIVATION.md, sections 1, 2, 6, 7, 9).
 *
 * binary64, round-to-nearest operations, then one step outward after every
 * operation.  No FMA contraction, no fast-math (see build.sh).
 * Every exported evaluation returns 1 when all requested outputs are finite and the
 * expressions are defined on the whole box, and 0 otherwise ("cannot be evaluated").
 *
 * Box layout: box = {b_lo, b_hi, c_lo, c_hi},  0 < b, c <= 1.
 * Output layout of rk_naive / rk_ge / rk_ge0: 16 intervals (lo, hi), see the comments there.
 */
#include <fenv.h>
#include <float.h>
#include <math.h>
#include <stdint.h>
#include <string.h>

typedef struct { double lo, hi; } iv;

/* one step outward; the bit pattern step equals nextafter for normal numbers */
static inline double up(double a) {
    if (a >= DBL_MIN && a < DBL_MAX) { uint64_t u; memcpy(&u, &a, 8); u += 1; memcpy(&a, &u, 8); return a; }
    if (a <= -2 * DBL_MIN && a >= -DBL_MAX) { uint64_t u; memcpy(&u, &a, 8); u -= 1; memcpy(&a, &u, 8); return a; }
    return nextafter(a, INFINITY);
}
static inline double dn(double a) {
    if (a >= 2 * DBL_MIN && a <= DBL_MAX) { uint64_t u; memcpy(&u, &a, 8); u -= 1; memcpy(&a, &u, 8); return a; }
    if (a <= -DBL_MIN && a > -DBL_MAX) { uint64_t u; memcpy(&u, &a, 8); u += 1; memcpy(&a, &u, 8); return a; }
    return nextafter(a, -INFINITY);
}
static inline double min2(double a, double b) { return a < b ? a : b; }
static inline double max2(double a, double b) { return a > b ? a : b; }

/* Sticky flag: set as soon as any operation yields a non-finite endpoint. */
static int bad;
static inline iv mk(double lo, double hi) {
    iv r = {lo, hi};
    if (!(isfinite(lo) && isfinite(hi))) bad = 1;
    return r;
}
static inline iv pt(double a) { iv r = {a, a}; return r; }
static inline iv iadd(iv a, iv b) { return mk(dn(a.lo + b.lo), up(a.hi + b.hi)); }
static inline iv isub(iv a, iv b) { return mk(dn(a.lo - b.hi), up(a.hi - b.lo)); }
static inline iv ineg(iv a) { return mk(-a.hi, -a.lo); }
static inline iv imul(iv a, iv b) {
    if (a.lo >= 0.0 && b.lo >= 0.0) return mk(dn(a.lo * b.lo), up(a.hi * b.hi));
    double p1 = a.lo * b.lo, p2 = a.lo * b.hi, p3 = a.hi * b.lo, p4 = a.hi * b.hi;
    return mk(dn(min2(min2(p1, p2), min2(p3, p4))), up(max2(max2(p1, p2), max2(p3, p4))));
}
/* b must not contain 0; otherwise the flag is set */
static inline iv idiv(iv a, iv b) {
    if (b.lo <= 0.0 && b.hi >= 0.0) { bad = 1; return a; }
    double p1 = a.lo / b.lo, p2 = a.lo / b.hi, p3 = a.hi / b.lo, p4 = a.hi / b.hi;
    return mk(dn(min2(min2(p1, p2), min2(p3, p4))), up(max2(max2(p1, p2), max2(p3, p4))));
}
static inline iv isqr(iv a) {
    double l = a.lo * a.lo, h = a.hi * a.hi;
    if (a.lo >= 0.0) return mk(max2(dn(l), 0.0), up(h));
    if (a.hi <= 0.0) return mk(max2(dn(h), 0.0), up(l));
    return mk(0.0, up(max2(l, h)));
}
/* a.lo must be positive; otherwise the flag is set */
static inline iv isqrt(iv a) {
    if (!(a.lo > 0.0)) { bad = 1; return a; }
    return mk(max2(dn(sqrt(a.lo)), 0.0), up(sqrt(a.hi)));
}
static inline iv iscale(double k, iv a) { return imul(pt(k), a); }
static inline int fin(iv a) { return isfinite(a.lo) && isfinite(a.hi); }

/* bit 0: FLT_EVAL_METHOD == 0, bit 1: round-to-nearest, bit 2: 53-bit double, bit 3: radix 2 */
int rk_env(void) {
    int r = 0;
#if defined(FLT_EVAL_METHOD) && FLT_EVAL_METHOD == 0
    r |= 1;
#endif
    if (fegetround() == FE_TONEAREST) r |= 2;
    if (DBL_MANT_DIG == 53) r |= 4;
    if (FLT_RADIX == 2) r |= 8;
    return r;
}

/* basic operations, exported for the smoke checks: 0 add, 1 sub, 2 mul, 3 div, 4 sqr, 5 sqrt */
int rk_op(int op, const double a[2], const double b[2], double out[2]) {
    bad = 0;
    iv x = mk(a[0], a[1]), y = mk(b[0], b[1]), r;
    switch (op) {
    case 0: r = iadd(x, y); break;
    case 1: r = isub(x, y); break;
    case 2: r = imul(x, y); break;
    case 3: r = idiv(x, y); break;
    case 4: r = isqr(x); break;
    case 5: r = isqrt(x); break;
    default: return 0;
    }
    out[0] = r.lo; out[1] = r.hi;
    return !bad && fin(r);
}

/* ---------------------------------------------------------------- quadrature (section 2) */

#define MAXSPEC 48
#define MAXPLAIN 96
static int mesh_levels = 0, mesh_panels = 0;

/* levels L >= 1, panels m = 2^s: intervals [1-2^-j, 1-2^-(j+1)], j = 0..L-1, and [1-2^-L, 1],
 * each divided into m equal panels.  All breakpoints are dyadic and exact in binary64. */
int rk_set_mesh(int levels, int panels) {
    if (levels < 1 || levels > 30 || panels < 1 || panels > 1024 || (panels & (panels - 1))) return 0;
    mesh_levels = levels; mesh_panels = panels;
    return 1;
}

/* integrand values at the (interval) node t for the parameters e2, e3 (points):
 * spec = (p, k2, k3), value t^(2p) (1 - e2 t^2)^(-k2/2) (1 - e3 t^2)^(-k3/2);  p in 1..5, k odd in 1..7 */
static void integrand(iv t, double e2, double e3, int n, const int *spec, iv *val) {
    iv t2 = isqr(t);
    iv tp[6];
    tp[1] = t2; tp[2] = imul(t2, t2); tp[3] = imul(tp[2], t2); tp[4] = imul(tp[2], tp[2]); tp[5] = imul(tp[4], t2);
    iv q2 = isub(pt(1.0), imul(pt(e2), t2)), q3 = isub(pt(1.0), imul(pt(e3), t2));
    if (!(q2.lo > 0.0) || !(q3.lo > 0.0)) { bad = 1; return; }
    iv r2 = idiv(pt(1.0), q2), r3 = idiv(pt(1.0), q3);
    iv u2[4], u3[4];
    u2[0] = isqrt(r2); u3[0] = isqrt(r3);
    for (int j = 1; j < 4; j++) { u2[j] = imul(u2[j - 1], r2); u3[j] = imul(u3[j - 1], r3); }
    for (int i = 0; i < n; i++) {
        int p = spec[3 * i], a = (spec[3 * i + 1] - 1) / 2, b = (spec[3 * i + 2] - 1) / 2;
        val[i] = imul(tp[p], imul(u2[a], u3[b]));
    }
}

/* One pass of a composite rule at the point (e2, e3), Lemma Q:
 * rule 0 = G3 (the result is a lower bound of every integral), rule 1 = L4 (upper bound).
 * out[i] is an interval that contains the value of the rule. */
static void rule_sums(int rule, double e2, double e3, int n, const int *spec, iv *out) {
    iv g = isqrt(idiv(pt(3.0), pt(5.0)));      /* sqrt(3/5) */
    iv l = isqrt(idiv(pt(1.0), pt(5.0)));      /* 1/sqrt(5) */
    iv acc[MAXPLAIN], v0[MAXPLAIN], v1[MAXPLAIN], v2[MAXPLAIN], prev[MAXPLAIN];
    for (int i = 0; i < n; i++) acc[i] = pt(0.0);
    if (rule == 1) integrand(pt(0.0), e2, e3, n, spec, prev);
    for (int j = 0; j <= mesh_levels; j++) {
        double a = 1.0 - ldexp(1.0, -j);
        double len = (j < mesh_levels) ? ldexp(1.0, -(j + 1)) : ldexp(1.0, -j);
        double h = len / mesh_panels, eta = 0.5 * h;         /* exact (dyadic) */
        for (int k = 0; k < mesh_panels; k++) {
            double x1 = (k + 1 == mesh_panels) ? a + len : a + (k + 1) * h, m = a + k * h + eta;
            iv M = pt(m), E = pt(eta);
            if (rule == 0) {
                iv d = imul(E, g);
                integrand(isub(M, d), e2, e3, n, spec, v0);
                integrand(M, e2, e3, n, spec, v1);
                integrand(iadd(M, d), e2, e3, n, spec, v2);
                for (int i = 0; i < n; i++) {
                    iv s = iadd(iscale(5.0, iadd(v0[i], v2[i])), iscale(8.0, v1[i]));
                    acc[i] = iadd(acc[i], imul(E, s));
                }
            } else {
                iv d = imul(E, l);
                integrand(isub(M, d), e2, e3, n, spec, v0);
                integrand(iadd(M, d), e2, e3, n, spec, v1);
                integrand(pt(x1), e2, e3, n, spec, v2);
                for (int i = 0; i < n; i++) {
                    iv s = iadd(iadd(prev[i], v2[i]), iscale(5.0, iadd(v0[i], v1[i])));
                    acc[i] = iadd(acc[i], imul(E, s));
                    prev[i] = v2[i];
                }
            }
        }
    }
    for (int i = 0; i < n; i++) out[i] = idiv(acc[i], pt(rule == 0 ? 9.0 : 6.0));
}

/* Enclosures over the parameter box.  spec = (p, k2, k3, weighted), 4 ints per entry.
 * weighted = 0: I(p; k2, k3) of (1.1); by (2.1) the hull is [G3 at the lower corner, L4 at the upper corner].
 * weighted = 1: I~(p; k2, k3), the integral with the extra factor (1 - t^2)  (DERIVATION 12, (3.7)).
 *   It is positive and increasing in e2 and e3, so the hull over the box is
 *   [a lower bound at the lower corner, an upper bound at the upper corner].
 *   At a corner (a point) the value is written in up to three ways (3.8):
 *     R1  I(p; k2, k3) - I(p+1; k2, k3)
 *     R2  (I(p; k2, k3-2) - (1 - e3) I(p; k2, k3)) / e3      (k3 >= 3, e3 > 0)
 *     R3  (I(p; k2-2, k3) - (1 - e2) I(p; k2, k3)) / e2      (k2 >= 3, e2 > 0)
 *   each bounded with G3 below / L4 above; the best of the bounds is taken.
 *   Integrals are subtracted only at a point, never across the box. */
static int plain_index(int *plain, int *np, int q, int k2, int k3) {
    int j;
    for (j = 0; j < *np; j++)
        if (plain[3 * j] == q && plain[3 * j + 1] == k2 && plain[3 * j + 2] == k3) return j;
    if (*np >= MAXPLAIN) return -1;
    plain[3 * j] = q; plain[3 * j + 1] = k2; plain[3 * j + 2] = k3; (*np)++;
    return j;
}

/* bound of I~ at the point (e2, e3): side 0 = lower bound (from g = G3 sums, l = L4 sums), side 1 = upper bound */
static double weighted_bound(int side, double e2, double e3, const int *ix, const iv *g, const iv *l) {
    const iv *lowr = side ? l : g, *uppr = side ? g : l;     /* minuend rule, subtrahend rule */
    iv r = isub(lowr[ix[0]], uppr[ix[1]]);
    double best = side ? r.hi : r.lo;
    for (int alt = 0; alt < 2; alt++) {
        double e = alt ? e2 : e3;
        int j = ix[2 + alt];
        if (j < 0 || !(e > 0.0)) continue;
        iv q = idiv(isub(lowr[j], imul(isub(pt(1.0), pt(e)), uppr[ix[0]])), pt(e));
        if (side) { if (q.hi < best) best = q.hi; } else { if (q.lo > best) best = q.lo; }
    }
    return best;
}

static int quad(double e2lo, double e2hi, double e3lo, double e3hi, int n, const int *spec, iv *out) {
    if (mesh_levels == 0 || n < 1 || n > MAXSPEC) return 0;
    if (!(e2lo >= 0.0 && e3lo >= 0.0 && e2hi < 1.0 && e3hi < 1.0 && e2lo <= e2hi && e3lo <= e3hi)) return 0;
    int plain[3 * MAXPLAIN], np = 0, ix[MAXSPEC][4], any = 0;
    for (int i = 0; i < n; i++) {
        int p = spec[4 * i], k2 = spec[4 * i + 1], k3 = spec[4 * i + 2], wt = spec[4 * i + 3];
        if (p < 1 || p > 4 || k2 < 1 || k2 > 7 || k3 < 1 || k3 > 7 || !(k2 & 1) || !(k3 & 1) || wt < 0 || wt > 1) return 0;
        ix[i][0] = plain_index(plain, &np, p, k2, k3);
        ix[i][1] = ix[i][2] = ix[i][3] = -1;
        if (ix[i][0] < 0) return 0;
        if (wt) {
            ix[i][1] = plain_index(plain, &np, p + 1, k2, k3);
            if (ix[i][1] < 0) return 0;
            if (k3 >= 3 && (ix[i][2] = plain_index(plain, &np, p, k2, k3 - 2)) < 0) return 0;
            if (k2 >= 3 && (ix[i][3] = plain_index(plain, &np, p, k2 - 2, k3)) < 0) return 0;
        }
        any |= wt;
    }
    iv glo[MAXPLAIN], lhi[MAXPLAIN], llo[MAXPLAIN], ghi[MAXPLAIN];
    rule_sums(0, e2lo, e3lo, np, plain, glo);
    rule_sums(1, e2hi, e3hi, np, plain, lhi);
    if (any) {
        rule_sums(1, e2lo, e3lo, np, plain, llo);
        rule_sums(0, e2hi, e3hi, np, plain, ghi);
    }
    for (int i = 0; i < n; i++) {
        double lo, hi;
        if (spec[4 * i + 3]) {
            lo = weighted_bound(0, e2lo, e3lo, ix[i], glo, llo);
            hi = weighted_bound(1, e2hi, e3hi, ix[i], ghi, lhi);
        } else {
            lo = glo[ix[i][0]].lo; hi = lhi[ix[i][0]].hi;
        }
        out[i] = mk(max2(lo, 0.0), hi);
        if (!(out[i].lo <= out[i].hi)) bad = 1;
    }
    return !bad;
}

/* exported for the smoke checks: spec = n entries (p, k2, k3, weighted), out = n pairs (lo, hi) */
int rk_integrals(const double e2[2], const double e3[2], int n, const int *spec, double *out) {
    iv r[MAXSPEC];
    bad = 0;
    if (!quad(e2[0], e2[1], e3[0], e3[1], n, spec, r)) return 0;
    for (int i = 0; i < n; i++) { out[2 * i] = r[i].lo; out[2 * i + 1] = r[i].hi; }
    return !bad;
}

/* ---------------------------------------------------------------- jets (section 9.1) */

typedef struct { iv v, b, c, bb, bc, cc; } jet;

static jet jconst(double k) { jet r; r.v = pt(k); r.b = r.c = r.bb = r.bc = r.cc = pt(0.0); return r; }
static jet jadd(jet f, jet g) {
    jet r; r.v = iadd(f.v, g.v); r.b = iadd(f.b, g.b); r.c = iadd(f.c, g.c);
    r.bb = iadd(f.bb, g.bb); r.bc = iadd(f.bc, g.bc); r.cc = iadd(f.cc, g.cc); return r;
}
static jet jsub(jet f, jet g) {
    jet r; r.v = isub(f.v, g.v); r.b = isub(f.b, g.b); r.c = isub(f.c, g.c);
    r.bb = isub(f.bb, g.bb); r.bc = isub(f.bc, g.bc); r.cc = isub(f.cc, g.cc); return r;
}
static jet jscale(double k, jet f) {
    jet r; r.v = iscale(k, f.v); r.b = iscale(k, f.b); r.c = iscale(k, f.c);
    r.bb = iscale(k, f.bb); r.bc = iscale(k, f.bc); r.cc = iscale(k, f.cc); return r;
}
static jet jmul(jet f, jet g) {
    jet r;
    r.v = imul(f.v, g.v);
    r.b = iadd(imul(f.b, g.v), imul(f.v, g.b));
    r.c = iadd(imul(f.c, g.v), imul(f.v, g.c));
    r.bb = iadd(iadd(imul(f.bb, g.v), iscale(2.0, imul(f.b, g.b))), imul(f.v, g.bb));
    r.bc = iadd(iadd(imul(f.bc, g.v), imul(f.b, g.c)), iadd(imul(f.c, g.b), imul(f.v, g.bc)));
    r.cc = iadd(iadd(imul(f.cc, g.v), iscale(2.0, imul(f.c, g.c))), imul(f.v, g.cc));
    return r;
}
/* 1/g, g.v must not contain 0 */
static jet jrecip(jet g) {
    jet r;
    iv q = idiv(pt(1.0), g.v), q2 = imul(q, q), q3 = imul(q2, q);
    r.v = q;
    r.b = ineg(imul(g.b, q2));
    r.c = ineg(imul(g.c, q2));
    r.bb = isub(iscale(2.0, imul(imul(g.b, g.b), q3)), imul(g.bb, q2));
    r.bc = isub(iscale(2.0, imul(imul(g.b, g.c), q3)), imul(g.bc, q2));
    r.cc = isub(iscale(2.0, imul(imul(g.c, g.c), q3)), imul(g.cc, q2));
    return r;
}
static jet jdiv(jet f, jet g) { return jmul(f, jrecip(g)); }

/* W(f, g) = f_b g_c - f_c g_b and its gradient (needs second derivatives) */
typedef struct { iv p1, p2, w, wb, wc; } wr;
static wr wronski(jet f, jet g) {
    wr r;
    r.p1 = imul(f.b, g.c); r.p2 = imul(f.c, g.b); r.w = isub(r.p1, r.p2);
    r.wb = isub(iadd(imul(f.bb, g.c), imul(f.b, g.bc)), iadd(imul(f.bc, g.b), imul(f.c, g.bb)));
    r.wc = isub(iadd(imul(f.bc, g.c), imul(f.b, g.cc)), iadd(imul(f.cc, g.b), imul(f.c, g.bc)));
    return r;
}

typedef struct {
    iv b, c;            /* the box */
    double e2lo, e2hi, e3lo, e3hi;
    int order;
    int n, spec[4 * MAXSPEC];
    iv val[MAXSPEC];
} ctx;

static int add_spec(ctx *x, int p, int k2, int k3, int wt) {
    for (int i = 0; i < x->n; i++)
        if (x->spec[4 * i] == p && x->spec[4 * i + 1] == k2 && x->spec[4 * i + 2] == k3 && x->spec[4 * i + 3] == wt) return i;
    if (x->n >= MAXSPEC) { bad = 1; return 0; }
    x->spec[4 * x->n] = p; x->spec[4 * x->n + 1] = k2; x->spec[4 * x->n + 2] = k3; x->spec[4 * x->n + 3] = wt;
    return x->n++;
}
/* register the integral (p; k2, k3) (weighted or not) and those of its derivatives (1.5) needed for the order */
static void need(ctx *x, int p, int k2, int k3, int wt) {
    add_spec(x, p, k2, k3, wt);
    if (x->order >= 1) { add_spec(x, p + 1, k2 + 2, k3, wt); add_spec(x, p + 1, k2, k3 + 2, wt); }
    if (x->order >= 2) { add_spec(x, p + 2, k2 + 4, k3, wt); add_spec(x, p + 2, k2 + 2, k3 + 2, wt); add_spec(x, p + 2, k2, k3 + 4, wt); }
}
/* the jet of (b, c) -> I(p; k2, k3)(1 - b^2, 1 - c^2) (or I~ when wt = 1), by (1.5) and (1.6) */
static jet integral(ctx *x, int p, int k2, int k3, int wt) {
    jet r = jconst(0.0);
    r.v = x->val[add_spec(x, p, k2, k3, wt)];
    if (x->order >= 1) {
        iv i2 = iscale(0.5 * k2, x->val[add_spec(x, p + 1, k2 + 2, k3, wt)]);
        iv i3 = iscale(0.5 * k3, x->val[add_spec(x, p + 1, k2, k3 + 2, wt)]);
        r.b = ineg(iscale(2.0, imul(x->b, i2)));
        r.c = ineg(iscale(2.0, imul(x->c, i3)));
        if (x->order >= 2) {
            iv i22 = iscale(0.25 * k2 * (k2 + 2), x->val[add_spec(x, p + 2, k2 + 4, k3, wt)]);
            iv i23 = iscale(0.25 * k2 * k3, x->val[add_spec(x, p + 2, k2 + 2, k3 + 2, wt)]);
            iv i33 = iscale(0.25 * k3 * (k3 + 2), x->val[add_spec(x, p + 2, k2, k3 + 4, wt)]);
            r.bb = isub(iscale(4.0, imul(isqr(x->b), i22)), iscale(2.0, i2));
            r.bc = iscale(4.0, imul(imul(x->b, x->c), i23));
            r.cc = isub(iscale(4.0, imul(isqr(x->c), i33)), iscale(2.0, i3));
        }
    }
    return r;
}

static int setup(ctx *x, const double box[4], int order) {
    bad = 0;
    if (order < 0 || order > 2) return 0;
    if (!(box[0] > 0.0 && box[0] <= box[1] && box[1] <= 1.0 && box[2] > 0.0 && box[2] <= box[3] && box[3] <= 1.0)) return 0;
    x->b = mk(box[0], box[1]); x->c = mk(box[2], box[3]);
    iv e2 = isub(pt(1.0), isqr(x->b)), e3 = isub(pt(1.0), isqr(x->c));
    /* b, c <= 1, so the true values are nonnegative */
    x->e2lo = max2(e2.lo, 0.0); x->e2hi = max2(e2.hi, 0.0);
    x->e3lo = max2(e3.lo, 0.0); x->e3hi = max2(e3.hi, 0.0);
    x->order = order; x->n = 0;
    return !bad;
}
static int run_quad(ctx *x) { return quad(x->e2lo, x->e2hi, x->e3lo, x->e3hi, x->n, x->spec, x->val); }

static void put(double *out, int i, iv a) { out[2 * i] = a.lo; out[2 * i + 1] = a.hi; if (!fin(a)) bad = 1; }

static jet var_b(ctx *x) { jet r = jconst(0.0); r.v = x->b; r.b = pt(1.0); return r; }
static jet var_c(ctx *x) { jet r = jconst(0.0); r.v = x->c; r.c = pt(1.0); return r; }

/* Naive version (section 6): A_i by (1.2), mu_1 and mu_2 exactly as written in (0.2) with (3, 1) -> (P, Q).
 * out: 0 A1, 1 A2, 2 A3, 3 mu1, 4 mu2, 5 N1, 6 N2, 7 dN1/db, 8 dN1/dc, 9 dN2/db, 10 dN2/dc,
 *      11, 12 the two products of N2, 13 mu1, 14 mu2, 15 A1 + A2 + A3.
 * order 0: 0-5, 13-15 are valid; order 1: also 6-8, 11, 12; order 2: all. */
int rk_naive(const double box[4], const double pq[2], int order, double out[32]) {
    ctx x;
    if (!setup(&x, box, order)) return 0;
    need(&x, 1, 1, 1, 0); need(&x, 1, 3, 1, 0); need(&x, 1, 1, 3, 0);
    if (bad || !run_quad(&x)) return 0;
    jet B = var_b(&x), C = var_c(&x), P = jconst(pq[0]), Q = jconst(pq[1]);
    jet bc2 = jscale(2.0, jmul(B, C));
    jet A1 = jmul(bc2, integral(&x, 1, 1, 1, 0));
    jet A2 = jmul(bc2, integral(&x, 1, 3, 1, 0));
    jet A3 = jmul(bc2, integral(&x, 1, 1, 3, 0));
    jet b2 = jmul(B, B), c2 = jmul(C, C);
    jet c2A3 = jmul(c2, A3);
    jet mu1 = jdiv(jscale(2.0, jsub(A1, c2A3)), jadd(P, jmul(Q, c2)));
    jet mu2 = jdiv(jscale(2.0, jsub(jmul(b2, A2), c2A3)), jmul(Q, c2));
    jet N1 = jsub(mu1, mu2);
    wr w = wronski(mu1, mu2);
    for (int i = 0; i < 32; i++) out[i] = 0.0;
    put(out, 0, A1.v); put(out, 1, A2.v); put(out, 2, A3.v); put(out, 3, mu1.v); put(out, 4, mu2.v);
    put(out, 5, N1.v); put(out, 13, mu1.v); put(out, 14, mu2.v); put(out, 15, iadd(iadd(A1.v, A2.v), A3.v));
    if (order >= 1) { put(out, 6, w.w); put(out, 7, N1.b); put(out, 8, N1.c); put(out, 11, w.p1); put(out, 12, w.p2); }
    if (order >= 2) { put(out, 9, w.wb); put(out, 10, w.wc); }
    return !bad;
}

/* GeoEnclosure versions (section 7): Psi by (3.6), m = mu_1 in the factored form (3.5), from the jets of J13, J23.
 * out: 0 J13, 1 J23, 2 m, 3 T1 = Q c^2 (1 - c^2) J13, 4 T2 = (P + Q c^2)(b^2 - c^2) J23, 5 Psi = T1 - T2,
 *      6 S = Psi_b m_c - Psi_c m_b, 7 dPsi/db, 8 dPsi/dc, 9 dS/db, 10 dS/dc, 11, 12 the two products of S,
 *      13 m, 14 m, 15 unused.
 * order 0: 0-5, 13, 14 are valid; order 1: also 6-8, 11, 12; order 2: all.
 * The two exported versions differ only in how J13, J23 are enclosed. */
static int ge_finish(ctx *x, const double pq[2], int order, jet J13, jet J23, double out[32]) {
    jet B = var_b(x), C = var_c(x), P = jconst(pq[0]), Q = jconst(pq[1]);
    jet b2 = jmul(B, B), c2 = jmul(C, C);
    jet omc = jsub(jconst(1.0), c2);                 /* 1 - c^2 */
    jet den = jadd(P, jmul(Q, c2));                  /* P + Q c^2 */
    jet T1 = jmul(jmul(jmul(Q, c2), omc), J13);
    jet T2 = jmul(jmul(den, jsub(b2, c2)), J23);
    jet Psi = jsub(T1, T2);
    jet m = jdiv(jmul(jscale(4.0, jmul(B, C)), jmul(omc, J13)), den);
    wr w = wronski(Psi, m);
    for (int i = 0; i < 32; i++) out[i] = 0.0;
    put(out, 0, J13.v); put(out, 1, J23.v); put(out, 2, m.v); put(out, 3, T1.v); put(out, 4, T2.v);
    put(out, 5, Psi.v); put(out, 13, m.v); put(out, 14, m.v);
    if (order >= 1) { put(out, 6, w.w); put(out, 7, Psi.b); put(out, 8, Psi.c); put(out, 11, w.p1); put(out, 12, w.p2); }
    if (order >= 2) { put(out, 9, w.wb); put(out, 10, w.wc); }
    return !bad;
}

/* "ge": the amended enclosure of DERIVATION section 12 -- J13 = I~(1; 1, 3), J23 = I~(1; 3, 3) by (3.7), (3.8). */
int rk_ge(const double box[4], const double pq[2], int order, double out[32]) {
    ctx x;
    if (!setup(&x, box, order)) return 0;
    need(&x, 1, 1, 3, 1); need(&x, 1, 3, 3, 1);
    if (bad || !run_quad(&x)) return 0;
    jet J13 = integral(&x, 1, 1, 3, 1);
    jet J23 = integral(&x, 1, 3, 3, 1);
    return ge_finish(&x, pq, order, J13, J23, out);
}

/* "ge0": the enclosure as pre-registered (commit 9a15250, DERIVATION 3.2 and 7) -- J13 = I(1; 1, 3) - I(2; 1, 3),
 * J23 = I(1; 3, 3) - I(2; 3, 3): each integral (and each derivative integral) is enclosed over the box by (2.1),
 * exactly as for the naive version, and the enclosures are then subtracted.  These four lines are the body of the
 * first implementation of rk_ge. */
int rk_ge0(const double box[4], const double pq[2], int order, double out[32]) {
    ctx x;
    if (!setup(&x, box, order)) return 0;
    need(&x, 1, 1, 3, 0); need(&x, 2, 1, 3, 0); need(&x, 1, 3, 3, 0); need(&x, 2, 3, 3, 0);
    if (bad || !run_quad(&x)) return 0;
    jet J13 = jsub(integral(&x, 1, 1, 3, 0), integral(&x, 2, 1, 3, 0));
    jet J23 = jsub(integral(&x, 1, 3, 3, 0), integral(&x, 2, 3, 3, 0));
    return ge_finish(&x, pq, order, J13, J23, out);
}
