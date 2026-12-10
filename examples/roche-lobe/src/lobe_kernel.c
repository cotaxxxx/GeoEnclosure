/* Interval kernel for the Roche-lobe example (DERIVATION.md, sections 7, 8, 9).
 *
 * binary64, round-to-nearest operations, then one step outward after every
 * operation.  Only + - * / sqrt are used (cbrt only proposes a starting point that is
 * then checked by interval cubes).  No FMA contraction, no fast-math (build.sh).
 *
 * Family: f_q(r) = r^2 + 2/r + q (r-1)^2;  q = 0 is the restricted three-body problem.
 *
 * rb_naive : the naive version on one mu box   (PLAN.md "素朴版")
 * rb_ge    : the GeoEnclosure version on one mu box (PLAN.md "GeoEnclosure 版")
 * One "test" = one sign evaluation or one evaluation of an enclosed quantity (9.4).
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

/* Sticky flag: set as soon as an operation is undefined or yields a non-finite endpoint. */
static int bad;
static inline iv mk(double lo, double hi) {
    iv r = {lo, hi};
    if (!(isfinite(lo) && isfinite(hi))) bad = 1;
    return r;
}
static inline iv pt(double a) { iv r = {a, a}; return r; }
static inline iv iadd(iv a, iv b) { return mk(dn(a.lo + b.lo), up(a.hi + b.hi)); }
static inline iv isub(iv a, iv b) { return mk(dn(a.lo - b.hi), up(a.hi - b.lo)); }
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
static inline iv ineg(iv a) { return mk(-a.hi, -a.lo); }
static inline int fin(iv a) { return isfinite(a.lo) && isfinite(a.hi); }
static inline iv icube(iv a) { return imul(isqr(a), a); }

/* bit 0: FLT_EVAL_METHOD == 0, bit 1: round-to-nearest, bit 2: 53-bit double, bit 3: radix 2 */
int rb_env(void) {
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
int rb_op(int op, const double a[2], const double b[2], double out[2]) {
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

/* ------------------------------------------------------------------ epsilon = mu^(1/3) (9.2) */

/* Encloses the cube roots of [mu.lo, mu.hi], 0 <= mu.lo <= mu.hi.  The library cbrt only
 * proposes the start; each end is moved outward until the rounded cube proves it. */
static int eps_of(iv mu, iv *e) {
    if (!(mu.lo >= 0.0 && mu.hi >= mu.lo)) return 0;
    double lo = 0.0, hi = cbrt(mu.hi);
    int i;
    if (mu.lo > 0.0) {
        lo = cbrt(mu.lo);
        for (i = 0; i < 64 && !(up(up(lo * lo) * lo) <= mu.lo); i++) lo = dn(lo);
        if (i == 64 || !(lo > 0.0)) return 0;
    }
    for (i = 0; i < 64 && !(dn(dn(hi * hi) * hi) >= mu.hi); i++) hi = up(hi);
    if (i == 64) return 0;
    e->lo = lo; e->hi = hi;
    return 1;
}
int rb_eps(const double mu[2], double out[2]) {
    iv e;
    if (!eps_of(mk(mu[0], mu[1]), &e)) return 0;
    out[0] = e.lo; out[1] = e.hi;
    return 1;
}

/* ------------------------------------------------------------------ the functions (7), (8) */

static const iv ONE = {1.0, 1.0}, TWO = {2.0, 2.0}, THREE = {3.0, 3.0}, FOUR = {4.0, 4.0};

/* (7.1) and (7.2): sgn = -1 gives delta_1, sgn = +1 gives delta_2 */
static iv delta12(int sgn, double q, iv T, iv E) {
    iv Q = pt(q), et = imul(E, T), et2 = isqr(et);
    iv w = sgn < 0 ? isub(ONE, et) : iadd(ONE, et);                      /* 1 -+ eps t */
    iv br = sgn < 0 ? isub(THREE, imul(THREE, et)) : iadd(THREE, imul(THREE, et));
    br = iadd(iadd(br, et2), imul(Q, isqr(w)));
    iv A = imul(imul(isub(ONE, icube(E)), icube(T)), br);
    iv tail = iadd(iadd(ONE, et), imul(iadd(ONE, Q), et2));
    iv B = sgn < 0 ? imul(icube(w), tail) : imul(imul(isub(ONE, et), isqr(w)), tail);
    return isub(A, B);
}
/* (7.3) */
static iv delta3(double q, iv S, iv M) {
    iv Q = pt(q), sg = isub(ONE, imul(M, S)), sp = iadd(ONE, sg);
    iv a = imul(imul(imul(isub(ONE, M), S), isqr(sp)), iadd(iadd(iadd(isqr(sg), sg), ONE), imul(Q, isqr(sg))));
    iv b = imul(icube(sg), iadd(iadd(iadd(isqr(sp), sp), ONE), imul(Q, isqr(sp))));
    return isub(b, a);
}
static iv kfun(double q, iv r) { return iadd(iadd(iadd(ONE, idiv(ONE, r)), idiv(ONE, isqr(r))), pt(q)); }
/* (7.4) */
static iv deltaB(double q, iv Sg, iv Nu) {
    iv a = imul(imul(imul(TWO, isub(ONE, Nu)), isub(Sg, ONE)), kfun(q, Sg));
    iv b = imul(imul(imul(TWO, Nu), Sg), kfun(q, iadd(ONE, Sg)));
    return iadd(a, b);
}
/* (7.5) */
static iv lambda12(iv T, iv E) {
    iv den = isub(ONE, imul(isqr(E), isqr(T)));
    if (!(den.lo > 0.0)) { bad = 1; return den; }
    return idiv(imul(imul(FOUR, isub(ONE, icube(E))), icube(T)), den);
}
/* (7.6) */
static iv psi3(double q, iv S, iv M) {
    iv Q = pt(q), ms = imul(M, S), w = isub(ONE, ms);
    iv a = imul(imul(imul(isub(ONE, M), M), isqr(S)), iadd(idiv(isub(THREE, ms), w), Q));
    iv b = imul(isqr(w), iadd(idiv(isub(FOUR, ms), isub(TWO, ms)), Q));
    return iadd(a, b);
}
/* (7.7) */
static iv psi2(double q, iv T, iv E) {
    iv Q = pt(q), et = imul(E, T), e3 = icube(E), t2 = isqr(T);
    iv a = imul(imul(isub(ONE, e3), t2), iadd(idiv(iadd(THREE, et), iadd(ONE, et)), Q));
    iv b = idiv(TWO, T);
    iv c = imul(e3, t2);
    iv d = imul(E, isub(imul(Q, isqr(isub(ONE, et))), THREE));
    return iadd(iadd(iadd(a, b), c), d);
}
/* (7.8) */
static iv hfun(double q, iv Sg) {
    iv Q = pt(q);
    iv a = iadd(iadd(ONE, imul(TWO, Sg)), imul(Q, isub(imul(TWO, Sg), ONE)));
    return isub(a, idiv(TWO, imul(Sg, iadd(ONE, Sg))));
}
/* (8.2) with y = 0, as written */
static iv omega_x(double q, iv X, iv M) {
    iv Q = pt(q), om = isub(ONE, M);
    iv d1 = iadd(X, M), d2 = iadd(isub(X, ONE), M);
    iv r1 = isqrt(isqr(d1)), r2 = isqrt(isqr(d2));
    if (bad) return X;
    iv a = imul(iadd(ONE, Q), X);
    iv b = idiv(imul(om, d1), icube(r1));
    iv c = idiv(imul(M, d2), icube(r2));
    iv d = imul(Q, iadd(idiv(imul(om, d1), r1), idiv(imul(M, d2), r2)));
    return isub(isub(isub(a, b), c), d);
}
/* 2 * (8.1) with y = 0, as written */
static iv two_omega(double q, iv X, iv M) {
    iv Q = pt(q), om = isub(ONE, M);
    iv d1 = iadd(X, M), d2 = iadd(isub(X, ONE), M);
    iv r1 = isqrt(isqr(d1)), r2 = isqrt(isqr(d2));
    if (bad) return X;
    iv a = idiv(imul(iadd(ONE, Q), isqr(X)), TWO);
    iv b = iadd(idiv(om, r1), idiv(M, r2));
    iv c = imul(Q, iadd(imul(om, r1), imul(M, r2)));
    iv d = idiv(imul(Q, iadd(ONE, imul(M, om))), TWO);
    return imul(TWO, iadd(isub(iadd(a, b), c), d));
}
/* (2.2) */
static iv c4fun(iv M) { return iadd(isub(THREE, M), isqr(M)); }

/* exported for the smoke checks.  which: 1 delta1(z=t, par=eps), 2 delta2, 3 delta3(z=s, par=mu),
 * 4 deltaB(z=sigma, par=nu), 5 Lambda12(z=t, par=eps), 6 Psi3(z=s, par=mu), 7 Psi2(z=t, par=eps),
 * 8 h(z=sigma), 9 dOmega/dx(z=x, par=mu), 10 2 Omega(z=x, par=mu), 11 C4(par=mu) */
int rb_fun(int which, double q, const double z[2], const double par[2], double out[2]) {
    bad = 0;
    iv Z = mk(z[0], z[1]), P = mk(par[0], par[1]), r;
    switch (which) {
    case 1: r = delta12(-1, q, Z, P); break;
    case 2: r = delta12(+1, q, Z, P); break;
    case 3: r = delta3(q, Z, P); break;
    case 4: r = deltaB(q, Z, P); break;
    case 5: r = lambda12(Z, P); break;
    case 6: r = psi3(q, Z, P); break;
    case 7: r = psi2(q, Z, P); break;
    case 8: r = hfun(q, Z); break;
    case 9: r = omega_x(q, Z, P); break;
    case 10: r = two_omega(q, Z, P); break;
    case 11: r = c4fun(P); break;
    default: return 0;
    }
    out[0] = r.lo; out[1] = r.hi;
    return !bad && fin(r);
}

/* ------------------------------------------------------------------ bracketing (9.3) */

typedef struct { int which; double q; iv par; } sgctx;
static long tests, cap;
static int over;

/* -1, +1, or 0 (not determined, or cannot be evaluated).  One test. */
static int sg(double z, const sgctx *c) {
    if (tests >= cap) { over = 1; return 0; }
    tests++;
    bad = 0;
    iv Z = pt(z), r;
    switch (c->which) {
    case 1: r = delta12(-1, c->q, Z, c->par); break;
    case 2: r = delta12(+1, c->q, Z, c->par); break;
    case 3: r = ineg(delta3(c->q, Z, c->par)); break;
    case 4: r = deltaB(c->q, Z, c->par); break;
    default: r = omega_x(c->q, Z, c->par); break;
    }
    if (bad || !fin(r)) return 0;
    if (r.hi < 0.0) return -1;
    if (r.lo > 0.0) return 1;
    return 0;
}

/* lo has sign -, hi has sign +, both already tested.  Returns 0 only if the test cap was hit. */
static int bracket(const sgctx *c, double *plo, double *phi, int p1max, int p2max) {
    double lo = *plo, hi = *phi, z = 0.0, m, a, b;
    int p1 = 0, s, i, found, back;
    for (;;) {
        found = 0;
        while (p1 < p1max) {                               /* phase 1 */
            m = 0.5 * (lo + hi);
            if (!(m > lo && m < hi)) break;                /* no binary64 number in between */
            s = sg(m, c); p1++;
            if (over) return 0;
            if (s < 0) lo = m; else if (s > 0) hi = m; else { z = m; found = 1; break; }
        }
        if (!found) break;
        back = 0; a = lo; b = z;                           /* phase 2, lower side */
        for (i = 0; i < p2max; i++) {
            m = 0.5 * (a + b);
            if (!(m > a && m < b)) break;
            s = sg(m, c);
            if (over) return 0;
            if (s < 0) a = m; else if (s == 0) b = m; else { hi = m; lo = a; back = 1; break; }
        }
        if (back) continue;
        lo = a;
        a = z; b = hi;                                     /* phase 2, upper side */
        for (i = 0; i < p2max; i++) {
            m = 0.5 * (a + b);
            if (!(m > a && m < b)) break;
            s = sg(m, c);
            if (over) return 0;
            if (s > 0) b = m; else if (s == 0) a = m; else { lo = m; hi = b; back = 1; break; }
        }
        if (back) continue;
        hi = b;
        break;
    }
    *plo = lo; *phi = hi;
    return 1;
}

/* one counted evaluation of an enclosed quantity */
static int count_eval(void) {
    if (tests >= cap) { over = 1; return 0; }
    tests++; bad = 0;
    return 1;
}

/* ------------------------------------------------------------------ the naive version
 * cfg = {tests cap, phase-1 halvings, phase-2 halvings per side, scan j max}
 * far = {x far left, x far right}
 * iout: 0 read, 1 reason, 2 tests, 3 opposite sign read (bit 0: C1-C2, 1: C2-C3, 2: C3-C4),
 *       4 differences whose lower end is not positive (same bits)
 * dout: 0..5 X1, X2, X3 (lo, hi); 6..11 C1-C2, C2-C3, C3-C4 (lo, hi); 12..17 C1, C2, C3; 18, 19 C4
 * reasons: 1 no starting point found, 2 fixed starting point has no sign, 3 starting points out of
 *          order, 4 test cap, 5 a value cannot be evaluated, 6 a difference is not positive */
int rb_naive(double q, const double mu[2], const long cfg[4], const double far[2], long *iout, double *dout) {
    iv M = mk(mu[0], mu[1]);
    sgctx c = {9, q, M};
    double lo[3], hi[3], x;
    int j, jmax = (int)cfg[3], ok, i;
    tests = 0; cap = cfg[0]; over = 0;
    for (i = 0; i < 8; i++) iout[i] = 0;
#define FAIL(r) do { iout[1] = (r); iout[2] = tests; return 0; } while (0)
    /* L1 */
    for (ok = 0, j = 1; j <= jmax && !over; j++) { x = -M.lo + ldexp(1.0, -j); if (sg(x, &c) < 0) { lo[0] = x; ok = 1; break; } }
    if (over) FAIL(4);
    if (!ok) FAIL(1);
    for (ok = 0, j = 1; j <= jmax && !over; j++) { x = (1.0 - M.hi) - ldexp(1.0, -j); if (sg(x, &c) > 0) { hi[0] = x; ok = 1; break; } }
    if (over) FAIL(4);
    if (!ok) FAIL(1);
    /* L2 */
    for (ok = 0, j = 1; j <= jmax && !over; j++) { x = (1.0 - M.lo) + ldexp(1.0, -j); if (sg(x, &c) < 0) { lo[1] = x; ok = 1; break; } }
    if (over) FAIL(4);
    if (!ok) FAIL(1);
    hi[1] = far[1];
    if (sg(hi[1], &c) <= 0) FAIL(over ? 4 : 2);
    /* L3 */
    lo[2] = far[0];
    if (sg(lo[2], &c) >= 0) FAIL(over ? 4 : 2);
    for (ok = 0, j = 1; j <= jmax && !over; j++) { x = -M.hi - ldexp(1.0, -j); if (sg(x, &c) > 0) { hi[2] = x; ok = 1; break; } }
    if (over) FAIL(4);
    if (!ok) FAIL(1);
    for (i = 0; i < 3; i++) if (!(lo[i] < hi[i])) FAIL(3);
    for (i = 0; i < 3; i++) {
        if (!bracket(&c, &lo[i], &hi[i], (int)cfg[1], (int)cfg[2])) FAIL(4);
        dout[2 * i] = lo[i]; dout[2 * i + 1] = hi[i];
    }
    iv C[4];
    for (i = 0; i < 3; i++) {
        if (!count_eval()) FAIL(4);
        C[i] = two_omega(q, mk(lo[i], hi[i]), M);
        if (bad || !fin(C[i])) FAIL(5);
        dout[12 + 2 * i] = C[i].lo; dout[13 + 2 * i] = C[i].hi;
    }
    bad = 0;
    C[3] = c4fun(M);
    if (bad || !fin(C[3])) FAIL(5);
    dout[18] = C[3].lo; dout[19] = C[3].hi;
    for (i = 0; i < 3; i++) {
        iv D = isub(C[i], C[i + 1]);
        if (bad || !fin(D)) FAIL(5);
        dout[6 + 2 * i] = D.lo; dout[7 + 2 * i] = D.hi;
        if (!(D.lo > 0.0)) iout[4] |= 1 << i;
        if (D.hi < 0.0 && !(i == 1 && M.hi >= 0.5)) iout[3] |= 1 << i;
    }
    iout[2] = tests;
    if (iout[4]) { iout[1] = 6; return 0; }
    iout[0] = 1;
    return 1;
#undef FAIL
}

/* ------------------------------------------------------------------ the GeoEnclosure version
 * form: 0 = form A (mu.hi <= 3/8), 1 = form B (mu.lo >= 3/8); chosen by the caller
 * cfg = {tests cap, phase-1 halvings, phase-2 halvings per side}
 * start = {t1 lo, hi, t2 lo, hi, s3 lo, hi, sigma lo, hi}
 * iout: 0 read, 1 reason, 2 tests, 3 opposite sign read (bit 0: Lambda12, 1: h, 2: Psi3)
 * dout: 0,1 T1; 2,3 S3; 4,5 T2 (form A) or Sigma (form B); 6,7 Lambda12; 8,9 Psi3(S3);
 *       10 l23; 11 s tilde (form A); 12,13 eps; 14,15 Psi2(T2) (A) or h(Sigma) (B);
 *       16,17 eps * Psi3(s tilde) (A)
 * reasons: 1 start of t1 has no sign, 2 start of s3, 3 start of t2 / sigma, 4 test cap,
 *          5 Lambda12 not positive, 6 Psi3 not positive, 7 l23 not positive, 8 eps not enclosed */
int rb_ge(double q, const double mu[2], int form, const long cfg[3], const double start[8], long *iout, double *dout) {
    iv M = mk(mu[0], mu[1]), E;
    int i;
    tests = 0; cap = cfg[0]; over = 0;
    for (i = 0; i < 8; i++) iout[i] = 0;
#define FAIL(r) do { iout[1] = (r); iout[2] = tests; return 0; } while (0)
    if (!eps_of(M, &E)) FAIL(8);
    dout[12] = E.lo; dout[13] = E.hi;
    sgctx c1 = {1, q, E}, c3 = {3, q, M};
    double lo, hi;
    lo = start[0]; hi = start[1];
    if (!(sg(lo, &c1) < 0 && sg(hi, &c1) > 0)) FAIL(over ? 4 : 1);
    if (!bracket(&c1, &lo, &hi, (int)cfg[1], (int)cfg[2])) FAIL(4);
    iv T1 = mk(lo, hi);
    dout[0] = lo; dout[1] = hi;
    lo = start[4]; hi = start[5];
    if (!(sg(lo, &c3) < 0 && sg(hi, &c3) > 0)) FAIL(over ? 4 : 2);
    if (!bracket(&c3, &lo, &hi, (int)cfg[1], (int)cfg[2])) FAIL(4);
    iv S3 = mk(lo, hi);
    dout[2] = lo; dout[3] = hi;
    iv In;
    if (form == 0) {
        sgctx c2 = {2, q, E};
        lo = start[2]; hi = start[3];
        if (!(sg(lo, &c2) < 0 && sg(hi, &c2) > 0)) FAIL(over ? 4 : 3);
        if (!bracket(&c2, &lo, &hi, (int)cfg[1], (int)cfg[2])) FAIL(4);
    } else {
        sgctx cb = {4, q, mk(M.lo, up(1.0 - M.lo))};
        lo = start[6]; hi = start[7];
        if (!(sg(lo, &cb) < 0 && sg(hi, &cb) > 0)) FAIL(over ? 4 : 3);
        if (!bracket(&cb, &lo, &hi, (int)cfg[1], (int)cfg[2])) FAIL(4);
    }
    In = mk(lo, hi);
    dout[4] = lo; dout[5] = hi;
    /* readings */
    if (!count_eval()) FAIL(4);
    iv L = lambda12(T1, E);
    if (bad || !fin(L)) FAIL(5);
    dout[6] = L.lo; dout[7] = L.hi;
    if (L.hi < 0.0) iout[3] |= 1;
    if (!count_eval()) FAIL(4);
    iv P3 = psi3(q, S3, M);
    if (bad || !fin(P3)) FAIL(6);
    dout[8] = P3.lo; dout[9] = P3.hi;
    if (P3.hi < 0.0) iout[3] |= 4;
    double l23;
    if (form == 0) {
        double st = 0.5 * (S3.lo + S3.hi);
        dout[11] = st;
        if (!count_eval()) FAIL(4);
        iv P2 = psi2(q, In, E);
        if (bad || !fin(P2)) FAIL(7);
        dout[14] = P2.lo; dout[15] = P2.hi;
        if (!count_eval()) FAIL(4);
        iv U = imul(E, psi3(q, pt(st), M));
        if (bad || !fin(U)) FAIL(7);
        dout[16] = U.lo; dout[17] = U.hi;
        l23 = dn(P2.lo - U.hi);
    } else {
        if (!count_eval()) FAIL(4);
        iv H = hfun(q, In);
        if (bad || !fin(H)) FAIL(7);
        dout[14] = H.lo; dout[15] = H.hi;
        if (H.hi < 0.0) iout[3] |= 2;
        l23 = H.lo;
    }
    dout[10] = l23;
    iout[2] = tests;
    if (!(L.lo > 0.0)) { iout[1] = 5; return 0; }
    if (!(P3.lo > 0.0)) { iout[1] = 6; return 0; }
    if (!(l23 > 0.0)) { iout[1] = 7; return 0; }
    iout[0] = 1;
    return 1;
#undef FAIL
}
