/* Interval kernel for the black-hole-shadow example (PLAN.md sections 4-6, DERIVATION.md).
 *
 * binary64, round-to-nearest operations, then one step outward after every operation.
 * Only + - * / square sqrt are used.  No FMA contraction, no fast-math (build.sh).
 *
 * Family: Delta(r) = r^2 - 2r + a^2 + q;  q = 0 is the Kerr problem.
 *
 * sk_naive : the naive version on one (a, alpha, beta) box   (PLAN.md section 5)
 * sk_ge    : the GeoEnclosure version on one (a, alpha) column (PLAN.md section 6)
 * One "test" = one sign or one enclosure of one interval quantity.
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
int sk_env(void) {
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
int sk_op(int op, const double a[2], const double b[2], double out[2]) {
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

static inline iv iscale(double c, iv a) { return imul(pt(c), a); }
static inline double midp(iv a) { return 0.5 * (a.lo + a.hi); }

/* r_+ = 1 + sqrt(1 - a^2 - q); returns 0 when 1 - a^2 - q is not certainly positive */
static int horizon(double q, iv a, iv *kap, iv *rp) {
    iv k2 = isub(isub(pt(1.0), isqr(a)), pt(q));
    if (!(k2.lo > 0.0)) return 0;
    *kap = isqrt(k2);
    *rp = iadd(pt(1.0), *kap);
    return 1;
}

/* ------------------------------------------------------------------ GeoEnclosure forms (DERIVATION 7) */

/* Delta = (r-1)^2 + (a^2 + q - 1) */
static iv delta_ge(double q, iv r, iv a) {
    return iadd(isqr(isub(r, pt(1.0))), iadd(isqr(a), pt(q - 1.0)));
}
/* P(r) = r^3 - 3 r^2 + 2 (a^2+q) r - a w (r-1),  w = a + alpha */
static iv p_ge(double q, iv r, iv a, iv al) {
    iv w = iadd(a, al);
    iv A = iadd(isqr(a), pt(q));
    iv t = isub(icube(r), iscale(3.0, isqr(r)));
    t = iadd(t, iscale(2.0, imul(A, r)));
    return isub(t, imul(imul(a, w), isub(r, pt(1.0))));
}
/* f = g^2/Delta - w^2, g = r^2 + a w.  ok = 0 when Delta is not certainly positive. */
static iv f_nat(double q, iv r, iv a, iv al, int *ok) {
    iv w = iadd(a, al), g = iadd(isqr(r), imul(a, w)), D = delta_ge(q, r, a);
    if (!(D.lo > 0.0)) { *ok = 0; return pt(0.0); }
    return isub(idiv(isqr(g), D), isqr(w));
}
/* mean-value form of f over r x a x alpha, centre = midpoints */
static iv f_mv(double q, iv r, iv a, iv al, int *ok) {
    double rc = midp(r), ac = midp(a), alc = midp(al);
    iv fc = f_nat(q, pt(rc), pt(ac), pt(alc), ok);
    iv w = iadd(a, al), g = iadd(isqr(r), imul(a, w)), D = delta_ge(q, r, a);
    if (!*ok || !(D.lo > 0.0)) { *ok = 0; return pt(0.0); }
    iv D2 = isqr(D), g2 = isqr(g);
    iv res = fc;
    if (r.hi > r.lo) {
        iv fr = idiv(imul(g, isub(iscale(4.0, imul(r, D)), imul(g, isub(iscale(2.0, r), pt(2.0))))), D2);
        res = iadd(res, imul(fr, isub(r, pt(rc))));
    }
    iv fal = isub(idiv(iscale(2.0, imul(a, g)), D), iscale(2.0, w));
    iv fa = isub(isub(idiv(iscale(2.0, imul(g, iadd(w, a))), D), idiv(iscale(2.0, imul(a, g2)), D2)), iscale(2.0, w));
    res = iadd(res, imul(fal, isub(al, pt(alc))));
    res = iadd(res, imul(fa, isub(a, pt(ac))));
    return res;
}

/* par: [0] float bisection steps, [1] bracket doublings max
 * dpar: [0] c3 factor, [1] delta0 floor, [2] delta0 box fraction
 * io: [0] returned, [1] reason, [2] tests, [3] has L, [4] has U, [5] witness index (1,2,3)
 * d:  [0,1] r_+, [2,3] s, [4] U, [5] witness, [6] L, [7,8] bracket, [9] c1, [10] upper end of the bracket enclosure */
int sk_ge(double q, const double a_[2], const double al_[2], const long par[2], const double dpar[3],
          long io[8], double d[16]) {
    int i, ok;
    long tests = 0;
    for (i = 0; i < 8; i++) io[i] = 0;
    for (i = 0; i < 16; i++) d[i] = 0.0;
    bad = 0;
    iv a = mk(a_[0], a_[1]), al = mk(al_[0], al_[1]), kap, rp;
    tests++;
    if (!horizon(q, a, &kap, &rp) || bad) { io[1] = 1; io[2] = tests; return 0; }
    iv s = iadd(isub(iscale(2.0, rp), pt(q)), imul(a, al));
    tests++;
    d[0] = rp.lo; d[1] = rp.hi; d[2] = s.lo; d[3] = s.hi;
    /* candidates: floating point at the midpoint, not rigorous */
    double am = midp(a), alm = midp(al), wf = am + alm, Af = am * am + q;
    double kf = sqrt(1.0 - Af), rpf = 1.0 + kf, sf = rpf * rpf + am * wf;
    double cand[3] = {0.0, 0.0, 0.0};
    if (sf > 0.0) {
        double lo = rpf, hi = 64.0;
        if (hi * hi * hi - 3.0 * hi * hi + 2.0 * Af * hi - am * wf * (hi - 1.0) > 0.0) {
            for (i = 0; i < par[0]; i++) {
                double m = 0.5 * (lo + hi);
                if (m * m * m - 3.0 * m * m + 2.0 * Af * m - am * wf * (m - 1.0) < 0.0) lo = m; else hi = m;
            }
            cand[0] = 0.5 * (lo + hi);
        }
    } else if (sf < 0.0) {
        cand[1] = sqrt(-am * wf);
    }
    cand[2] = 1.0 + dpar[0] * kap.hi;
    double U = INFINITY, wit = 0.0;
    for (i = 0; i < 3; i++) {
        if (!(cand[i] > rp.hi) || !isfinite(cand[i])) continue;
        ok = 1; bad = 0;
        iv f = f_mv(q, pt(cand[i]), a, al, &ok);
        tests++;
        if (ok && !bad && fin(f) && f.hi < U) { U = f.hi; wit = cand[i]; io[5] = i + 1; }
    }
    if (isfinite(U)) { io[4] = 1; d[4] = U; d[5] = wit; }
    d[9] = cand[0];
    if (s.lo > 0.0 && cand[0] > 0.0) {
        double dl = max2(dpar[1], ((a.hi - a.lo) + (al.hi - al.lo)) * dpar[2]);
        int k;
        for (k = 0; k <= par[1]; k++, dl *= 2.0) {
            double rl = cand[0] - dl, rh = cand[0] + dl;
            if (!(rl > rp.hi)) break;
            bad = 0;
            iv pl = p_ge(q, pt(rl), a, al);
            tests++;
            if (bad || !(pl.hi < 0.0)) continue;
            iv ph = p_ge(q, pt(rh), a, al);
            tests++;
            if (bad || !(ph.lo > 0.0)) continue;
            ok = 1; bad = 0;
            iv f = f_mv(q, mk(rl, rh), a, al, &ok);
            tests++;
            if (ok && !bad && fin(f)) { io[3] = 1; d[6] = f.lo; d[7] = rl; d[8] = rh; d[10] = f.hi; }
            break;
        }
    }
    io[0] = 1; io[2] = tests;
    return 1;
}

/* ------------------------------------------------------------------ forms as written (DERIVATION 8) */

static iv xi_written(double q, iv r, iv a) {
    iv num = isub(isub(imul(isqr(r), isub(pt(3.0), r)), imul(isqr(a), iadd(r, pt(1.0)))), iscale(2.0 * q, r));
    return idiv(num, imul(a, isub(r, pt(1.0))));
}
static iv eta_written(double q, iv r, iv a) {
    iv den = imul(isqr(a), isqr(isub(r, pt(1.0))));
    iv t1 = idiv(imul(icube(r), isub(iscale(4.0, isqr(a)), imul(r, isqr(isub(r, pt(3.0)))))), den);
    if (q == 0.0) return t1;
    iv t2 = idiv(iscale(4.0 * q, imul(isqr(r), iadd(iadd(isqr(a), imul(r, isub(r, pt(3.0)))), pt(q)))), den);
    return isub(t1, t2);
}
static iv delta_written(double q, iv r, iv a) {
    return iadd(iadd(isub(isqr(r), iscale(2.0, r)), isqr(a)), pt(q));
}
/* R = (r^2 + a^2 - a xi)^2 - Delta (eta + (xi - a)^2) */
static iv R_written(double q, iv r, iv a, iv xi, iv eta) {
    iv X = isub(iadd(isqr(r), isqr(a)), imul(a, xi));
    return isub(isqr(X), imul(delta_written(q, r, a), iadd(eta, isqr(isub(xi, a)))));
}
static iv dR_written(iv r, iv a, iv xi, iv eta) {
    iv X = isub(iadd(isqr(r), isqr(a)), imul(a, xi));
    return isub(iscale(4.0, imul(r, X)), imul(isub(iscale(2.0, r), pt(2.0)), iadd(eta, isqr(isub(xi, a)))));
}
/* T(s) = (1 + (a^2 - a xi) s^2)^2 - (1 - 2s + (a^2+q) s^2) s^2 (eta + (xi-a)^2) */
static iv T_written(double q, iv s, iv a, iv xi, iv eta) {
    iv s2 = isqr(s);
    iv u = iadd(pt(1.0), imul(isub(isqr(a), imul(a, xi)), s2));
    iv v = iadd(isub(pt(1.0), iscale(2.0, s)), imul(iadd(isqr(a), pt(q)), s2));
    return isub(isqr(u), imul(imul(v, s2), iadd(eta, isqr(isub(xi, a)))));
}

/* par: [0] tests cap, [1] j max, [2] halvings max
 * dpar: [0] r_far, [1] piece width min, [2] epsilon, [3] band margin factor
 * return / io[0]: 0 not read, 1 IN, 2 OUT, 3 BAND
 * io: [1] reason, [2] tests, [3] mismatch flag, [4] roots counted (-1 none), [5] side (0 none, 1 in, 2 out)
 * d:  [0,1] eta enclosure, [2] witness, [3,4] bracket */
#define NAIVE_STACK 128
int sk_naive(double q, const double a_[2], const double al_[2], const double be_[2], const long par[3],
             const double dpar[4], long io[8], double d[16]) {
    int i;
    long tests = 0, cap = par[0];
    for (i = 0; i < 8; i++) io[i] = 0;
    for (i = 0; i < 16; i++) d[i] = 0.0;
    io[4] = -1;
    bad = 0;
    iv a = mk(a_[0], a_[1]), al = mk(al_[0], al_[1]), be = mk(be_[0], be_[1]), kap, rp;
#define FAIL(code) do { io[1] = (code); io[2] = tests; return 0; } while (0)
    if (!(a.lo > 0.0)) FAIL(1);
    tests++;
    if (!horizon(q, a, &kap, &rp) || bad) FAIL(2);
    iv xi = ineg(al), eta = isqr(be);
    double rfar = dpar[0];
    int side = 0, have_bracket = 0;
    double rL = 0.0, rU = rfar, elo = 0.0, ehi = 0.0;
    /* side of the rim */
    bad = 0;
    iv e = iadd(xi_written(q, pt(rfar), a), al);
    tests++;
    if (bad || !(e.hi < 0.0)) FAIL(3);
    int j, left = 0;
    double rj = 0.0;
    for (j = 1; j <= par[1]; j++) {
        rj = rp.hi + ldexp(1.0, -j);
        bad = 0;
        e = iadd(xi_written(q, pt(rj), a), al);
        tests++;
        if (!bad && e.lo > 0.0) { rL = rj; have_bracket = 1; break; }
        if (j == par[1] && !bad && e.hi < 0.0) left = 1;
    }
    if (have_bracket) {
        int h;
        for (h = 0; h < par[2]; h++) {
            double m = 0.5 * (rL + rU);
            if (!(m > rL && m < rU)) break;
            bad = 0;
            e = iadd(xi_written(q, pt(m), a), al);
            tests++;
            if (!bad && e.lo > 0.0) rL = m;
            else if (!bad && e.hi < 0.0) rU = m;
            else break;
        }
        bad = 0;
        iv ec = eta_written(q, mk(rL, rU), a);
        tests++;
        if (bad || !fin(ec)) FAIL(3);
        elo = ec.lo; ehi = ec.hi;
        d[0] = elo; d[1] = ehi; d[3] = rL; d[4] = rU; d[2] = 0.5 * (rL + rU);
        if (elo > eta.hi) side = 1;
        else if (ehi < eta.lo) side = 2;
        double m = dpar[3] * dpar[2];
        if (eta.hi <= dn(elo + m) && eta.lo >= up(ehi - m)) { io[0] = 3; io[2] = tests; io[5] = side; return 3; }
    } else if (left) {
        bad = 0;
        iv ec = eta_written(q, mk(rp.lo, rj), a);
        tests++;
        if (!bad && fin(ec) && ec.hi < eta.lo) side = 2;
    }
    io[5] = side;
    if (!side) FAIL(3);
    /* count of roots in (r_+, infinity) */
    bad = 0;
    iv v = R_written(q, rp, a, xi, eta);
    tests++;
    if (bad || !(v.lo > 0.0)) FAIL(4);
    bad = 0;
    v = T_written(q, mk(0.0, 1.0 / rfar), a, xi, eta);
    tests++;
    if (bad || !(v.lo > 0.0)) FAIL(5);
    double slo[NAIVE_STACK], shi[NAIVE_STACK], wit = 0.0;
    int sp = 0;
    long roots = 0;
    slo[0] = rp.lo; shi[0] = rfar; sp = 1;
    while (sp > 0) {
        sp--;
        double lo = slo[sp], hi = shi[sp];
        iv r = mk(lo, hi);
        if (tests >= cap) FAIL(6);
        bad = 0;
        v = R_written(q, r, a, xi, eta);
        tests++;
        if (!bad && v.lo > 0.0) continue;
        if (!bad && v.hi < 0.0) { wit = 0.5 * (lo + hi); continue; }
        bad = 0;
        iv dv = dR_written(r, a, xi, eta);
        tests++;
        if (!bad && (dv.lo > 0.0 || dv.hi < 0.0)) {
            bad = 0;
            iv vl = R_written(q, pt(lo), a, xi, eta), vh = R_written(q, pt(hi), a, xi, eta);
            tests += 2;
            int sl = (!bad && vl.lo > 0.0) ? 1 : ((!bad && vl.hi < 0.0) ? -1 : 0);
            int sh = (!bad && vh.lo > 0.0) ? 1 : ((!bad && vh.hi < 0.0) ? -1 : 0);
            if (sl == 0 || sh == 0) FAIL(7);
            if (sl != sh) roots++;
            continue;
        }
        double m = 0.5 * (lo + hi);
        if (hi - lo < dpar[1] || !(m > lo && m < hi) || sp + 2 > NAIVE_STACK) FAIL(6);
        slo[sp] = m; shi[sp] = hi; sp++;
        slo[sp] = lo; shi[sp] = m; sp++;
    }
    io[4] = roots; io[2] = tests; d[2] = wit != 0.0 ? wit : d[2];
    if (roots == 0 && side == 1) { io[0] = 1; return 1; }
    if (roots == 2 && side == 2) { io[0] = 2; return 2; }
    io[3] = 1; io[1] = 8;
    return 0;
#undef FAIL
}

/* single quantities for the smoke checks.
 * which: 0 f natural, 1 f mean-value, 2 P, 3 xi written + alpha, 4 eta written, 5 R written (v = eta, alpha given),
 *        6 R' written, 7 T written (r slot holds s), 8 Delta (ge), 9 r_+ */
int sk_fun(int which, double q, const double r_[2], const double a_[2], const double al_[2], const double v_[2],
           double out[2]) {
    int ok = 1;
    bad = 0;
    iv r = mk(r_[0], r_[1]), a = mk(a_[0], a_[1]), al = mk(al_[0], al_[1]), v = mk(v_[0], v_[1]), res, kap;
    switch (which) {
    case 0: res = f_nat(q, r, a, al, &ok); break;
    case 1: res = f_mv(q, r, a, al, &ok); break;
    case 2: res = p_ge(q, r, a, al); break;
    case 3: res = iadd(xi_written(q, r, a), al); break;
    case 4: res = eta_written(q, r, a); break;
    case 5: res = R_written(q, r, a, ineg(al), v); break;
    case 6: res = dR_written(r, a, ineg(al), v); break;
    case 7: res = T_written(q, r, a, ineg(al), v); break;
    case 8: res = delta_ge(q, r, a); break;
    case 9: ok = horizon(q, a, &kap, &res); break;
    default: return 0;
    }
    out[0] = res.lo; out[1] = res.hi;
    return ok && !bad && fin(res);
}
