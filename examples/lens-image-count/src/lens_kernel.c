/* Interval kernel for the lens image-count example (DERIVATION.md, sections 6, 7, 8).
 *
 * binary64, round-to-nearest operations, then one step outward after every
 * operation.  Only + - * / sqrt are used.  No FMA contraction, no fast-math (build.sh).
 *
 * Problem family (0.2):  y1 = p x1 - u x1/r,  y2 = q x2 - v x2/r,  p = 1-gamma, q = 1+gamma.
 * Parameter box layout: box = {g_lo, g_hi, y1_lo, y1_hi, y2_lo, y2_hi}, y1, y2 >= 0.
 *
 * lk_ge    : inner search of the GeoEnclosure version on dyadic arcs (section 6.4)
 * lk_naive : inner search of the naive version on x boxes with Krawczyk boxes (section 7.4)
 * One "test" = one arc evaluation, one x-box evaluation, or one Krawczyk evaluation.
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
static inline iv ihull(iv a, iv b) { return mk(min2(a.lo, b.lo), max2(a.hi, b.hi)); }
static inline iv ineg(iv a) { return mk(-a.hi, -a.lo); }
static inline int fin(iv a) { return isfinite(a.lo) && isfinite(a.hi); }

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

/* basic operations, exported for the smoke checks: 0 add, 1 sub, 2 mul, 3 div, 4 sqr, 5 sqrt */
int lk_op(int op, const double a[2], const double b[2], double out[2]) {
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

/* ------------------------------------------------------------ trigonometric table (6.2) */

#define TL 16                      /* table level: angles 2 pi k / 2^16 */
#define TN (1 << TL)
#define TQ (TN / 4)                /* a quarter turn */
static iv tc[TQ + 1], ts[TQ + 1]; /* first quadrant, cos and sin */
static int table_ready = 0;

static inline iv clamp01(iv a) { return mk(max2(a.lo, 0.0), min2(a.hi, 1.0)); }

/* Half-angle chain (6.1) and the angle-addition fill.  Returns 1 on success. */
int lk_init(void) {
    bad = 0;
    iv cj = pt(0.0), sj = pt(1.0);                    /* theta_2 = pi/2 */
    tc[0] = pt(1.0); ts[0] = pt(0.0);
    tc[TQ] = pt(0.0); ts[TQ] = pt(1.0);
    for (int j = 3; j <= TL; j++) {                    /* theta_j = 2 pi / 2^j */
        iv c1 = clamp01(isqrt(idiv(iadd(pt(1.0), cj), pt(2.0))));
        iv s1 = clamp01(idiv(sj, imul(pt(2.0), c1)));
        cj = c1; sj = s1;
        int step = 1 << (TL - j);                      /* index of theta_j at level TL */
        for (int k = step; k < TQ; k += 2 * step) {    /* odd multiples of theta_j */
            iv c0 = tc[k - step], s0 = ts[k - step];
            tc[k] = clamp01(isub(imul(c0, cj), imul(s0, sj)));
            ts[k] = clamp01(iadd(imul(s0, cj), imul(c0, sj)));
        }
    }
    table_ready = !bad;
    return table_ready;
}

/* cos and sin at the table index k (0..TN), for the arc that lies in quadrant q (0..3). */
static void trig_at(int k, int q, iv *c, iv *s) {
    int r = k - q * TQ;                                /* 0..TQ */
    iv c0 = tc[r], s0 = ts[r];
    switch (q) {
    case 0: *c = c0; *s = s0; break;
    case 1: *c = ineg(s0); *s = c0; break;
    case 2: *c = ineg(c0); *s = ineg(s0); break;
    default: *c = s0; *s = ineg(c0); break;
    }
}

/* enclosures of cos and sin over the arc [idx, idx+1] * 2 pi / 2^lev, lev >= 2 */
static void arc_trig(int lev, int idx, iv *C, iv *S) {
    int sh = TL - lev, k0 = idx << sh, k1 = (idx + 1) << sh, q = k0 / TQ;
    iv c0, s0, c1, s1;
    trig_at(k0, q, &c0, &s0);
    trig_at(k1, q, &c1, &s1);
    *C = ihull(c0, c1); *S = ihull(s0, s1);
}

/* exported for the smoke checks: table entry k in 0..TN */
int lk_table(int k, double out[4]) {
    if (!table_ready || k < 0 || k > TN) return 0;
    int q = (k == TN) ? 3 : k / TQ;
    iv c, s;
    trig_at(k, q, &c, &s);
    out[0] = c.lo; out[1] = c.hi; out[2] = s.lo; out[3] = s.hi;
    return 1;
}

/* ------------------------------------------------------------ GeoEnclosure version (6) */

typedef struct {
    double u, v;
    iv G, Y1, Y2, kap, qY1, pY2, vmu;
} gectx;

static void ge_setup(gectx *g, double u, double v, const double box[6]) {
    g->u = u; g->v = v;
    g->G = mk(box[0], box[1]); g->Y1 = mk(box[2], box[3]); g->Y2 = mk(box[4], box[5]);
    g->kap = iadd(isub(pt(u), pt(v)), imul(iadd(pt(u), pt(v)), g->G));
    g->qY1 = imul(iadd(pt(1.0), g->G), g->Y1);
    g->pY2 = imul(isub(pt(1.0), g->G), g->Y2);
    g->vmu = isub(pt(v), pt(u));
}

/* (6.2) on one arc */
static void ge_eval(const gectx *g, int lev, int idx, iv *Phi, iv *dPhi, iv *rho) {
    iv C, S;
    arc_trig(lev, idx, &C, &S);
    *Phi = isub(iadd(imul(g->kap, imul(S, C)), imul(g->qY1, S)), imul(g->pY2, C));
    *dPhi = iadd(iadd(imul(g->kap, isub(isqr(C), isqr(S))), imul(g->qY1, C)), imul(g->pY2, S));
    *rho = iadd(iadd(iadd(pt(g->u), imul(g->vmu, isqr(S))), imul(g->Y1, C)), imul(g->Y2, S));
}

/* exported for the smoke and entrance checks: out = Phi, dPhi, rho as (lo, hi) pairs */
int lk_ge_arc(const double par[2], const double box[6], int lev, int idx, double out[6]) {
    if (!table_ready || lev < 2 || lev > TL || idx < 0 || idx >= (1 << lev)) return 0;
    bad = 0;
    gectx g; ge_setup(&g, par[0], par[1], box);
    iv P, D, R;
    ge_eval(&g, lev, idx, &P, &D, &R);
    out[0] = P.lo; out[1] = P.hi; out[2] = D.lo; out[3] = D.hi; out[4] = R.lo; out[5] = R.hi;
    return !bad;
}

enum { LAB_NEW = -1, LAB_U = 0, LAB_ZP = 1, LAB_ZM = 2, LAB_MP = 3, LAB_MM = 4 };
typedef struct { int lev, idx, lab, rsg; double dmin, rmin; } gcell;
#define GMAX 8192
static gcell gc[GMAX];

static inline double wP_of(const double box[6]) { return max2(box[3] - box[2], box[5] - box[4]); }

/* failure reasons */
enum { F_NONE = 0, F_U_FLOOR = 1, F_RHO_FLOOR = 2, F_CAP = 3, F_KBOX = 4, F_X_FLOOR = 5, F_BUFFER = 6,
       F_NO_Z = 7, F_EVAL = 8, F_INCONSISTENT = 9 };

/* iout: 0 ok, 1 reason, 2 N, 3 N_Phi, 4 N_minus, 5 tests, 6 deepest level, 7 number of root runs,
 *       8 (unused), 9 inconsistency seen, 16+3j: run j = first table index, last table index, rho sign
 * dout: 0 smallest lower bound of |Phi'| on the root runs, 1 smallest lower bound of |rho| on them */
int lk_ge(const double par[2], const double box[6], double beta, int level_max, int cap, int *iout, double *dout) {
    for (int i = 0; i < 64; i++) iout[i] = 0;
    dout[0] = dout[1] = 0.0;
    if (!table_ready) { iout[1] = F_EVAL; return 0; }
    bad = 0;
    gectx g; ge_setup(&g, par[0], par[1], box);
    if (bad) { iout[1] = F_EVAL; return 0; }
    double floor_size = beta * wP_of(box);
    if (level_max > TL) level_max = TL;
    int n = 4, tests = 0, deepest = 2;
    for (int i = 0; i < 4; i++) { gc[i].lev = 2; gc[i].idx = i; gc[i].lab = LAB_NEW; gc[i].rsg = 0; }

#define CAN_SPLIT(L) ((L) < level_max && ldexp(8.0, -(L)) > floor_size)
#define FAIL(code) do { iout[1] = (code); iout[5] = tests; iout[6] = deepest; return 0; } while (0)

    for (;;) {
        /* 2. evaluate the new arcs */
        for (int i = 0; i < n; i++) {
            if (gc[i].lab != LAB_NEW) continue;
            if (tests >= cap) FAIL(F_CAP);
            tests++;
            iv P, D, R;
            bad = 0;
            ge_eval(&g, gc[i].lev, gc[i].idx, &P, &D, &R);
            if (bad) FAIL(F_EVAL);
            gc[i].rsg = R.lo > 0.0 ? 1 : (R.hi < 0.0 ? -1 : 0);
            gc[i].rmin = R.lo > 0.0 ? R.lo : (R.hi < 0.0 ? -R.hi : 0.0);
            gc[i].dmin = 0.0;
            if (P.lo > 0.0) gc[i].lab = LAB_ZP;
            else if (P.hi < 0.0) gc[i].lab = LAB_ZM;
            else if (D.lo > 0.0) { gc[i].lab = LAB_MP; gc[i].dmin = D.lo; }
            else if (D.hi < 0.0) { gc[i].lab = LAB_MM; gc[i].dmin = -D.hi; }
            else gc[i].lab = LAB_U;
            if (gc[i].lev > deepest) deepest = gc[i].lev;
        }
        /* 3. split the U arcs */
        int nu = 0;
        for (int i = 0; i < n; i++) if (gc[i].lab == LAB_U) nu++;
        if (nu) {
            for (int i = 0; i < n; i++) if (gc[i].lab == LAB_U && !CAN_SPLIT(gc[i].lev)) FAIL(F_U_FLOOR);
            if (n + nu > GMAX) FAIL(F_BUFFER);
            for (int i = n - 1, j = n + nu - 1; i >= 0; i--) {
                if (gc[i].lab == LAB_U) {
                    gcell a = gc[i];
                    gc[j].lev = a.lev + 1; gc[j].idx = 2 * a.idx + 1; gc[j].lab = LAB_NEW; gc[j].rsg = 0; j--;
                    gc[j].lev = a.lev + 1; gc[j].idx = 2 * a.idx; gc[j].lab = LAB_NEW; gc[j].rsg = 0; j--;
                } else gc[j--] = gc[i];
            }
            n += nu;
            continue;
        }
        /* 4. all arcs are Z or M: runs */
        int z0 = -1;
        for (int i = 0; i < n; i++) if (gc[i].lab == LAB_ZP || gc[i].lab == LAB_ZM) { z0 = i; break; }
        if (z0 < 0) FAIL(F_NO_Z);
        int nruns = 0, nimg = 0, nneg = 0, refine = 0, stuck = 0, incons = 0;
        double dmin = INFINITY, rmin = INFINITY;
        static unsigned char mark[GMAX];
        memset(mark, 0, (size_t)n);
        int i = z0;
        for (int steps = 0; steps < n;) {
            int zl = gc[i].lab;                         /* a Z arc */
            int j = (i + 1) % n, len = 0, mlab = 0, mixed = 0, rs = 2;
            steps++;
            while (gc[j].lab == LAB_MP || gc[j].lab == LAB_MM) {
                if (mlab == 0) mlab = gc[j].lab; else if (mlab != gc[j].lab) incons = 1;
                if (rs == 2) rs = gc[j].rsg; else if (rs != gc[j].rsg) mixed = 1;
                j = (j + 1) % n; len++; steps++;
            }
            int zr = gc[j].lab;                         /* the next Z arc */
            if (len == 0) { if (zl != zr) incons = 1; }
            else if (zl != zr) {                        /* a root run */
                if ((mlab == LAB_MP) != (zl == LAB_ZM)) incons = 1;
                if (nruns < 16) {
                    int a = (i + 1) % n, b = (j + n - 1) % n;
                    iout[16 + 3 * nruns] = gc[a].idx << (TL - gc[a].lev);
                    iout[17 + 3 * nruns] = (gc[b].idx + 1) << (TL - gc[b].lev);
                    iout[18 + 3 * nruns] = (mixed || rs == 0) ? 0 : rs;
                }
                nruns++;
                if (mixed || rs == 0) {
                    int any = 0;
                    for (int a = (i + 1) % n; a != j; a = (a + 1) % n)
                        if (CAN_SPLIT(gc[a].lev)) { mark[a] = 1; any = 1; }
                    if (any) refine = 1; else stuck = 1;
                } else {
                    if (rs > 0) nimg++; else nneg++;
                    for (int a = (i + 1) % n; a != j; a = (a + 1) % n) {
                        if (gc[a].dmin < dmin) dmin = gc[a].dmin;
                        if (gc[a].rmin < rmin) rmin = gc[a].rmin;
                    }
                }
            }
            i = j;
        }
        if (incons) { iout[9] = 1; FAIL(F_INCONSISTENT); }
        if (stuck) FAIL(F_RHO_FLOOR);
        if (refine) {
            int nm = 0;
            for (int a = 0; a < n; a++) nm += mark[a];
            if (n + nm > GMAX) FAIL(F_BUFFER);
            for (int a = n - 1, j = n + nm - 1; a >= 0; a--) {
                if (mark[a]) {
                    gcell c = gc[a];
                    gc[j].lev = c.lev + 1; gc[j].idx = 2 * c.idx + 1; gc[j].lab = LAB_NEW; gc[j].rsg = 0; j--;
                    gc[j].lev = c.lev + 1; gc[j].idx = 2 * c.idx; gc[j].lab = LAB_NEW; gc[j].rsg = 0; j--;
                } else gc[j--] = gc[a];
            }
            n += nm;
            continue;
        }
        iout[0] = 1; iout[2] = nimg; iout[3] = nruns; iout[4] = nneg; iout[5] = tests; iout[6] = deepest;
        iout[7] = nruns < 16 ? nruns : 16;
        dout[0] = isfinite(dmin) ? dmin : 0.0; dout[1] = isfinite(rmin) ? rmin : 0.0;
        return 1;
    }
#undef CAN_SPLIT
#undef FAIL
}

/* ------------------------------------------------------------ naive version (7) */

typedef struct {
    double u, v;
    iv G, Y1, Y2, p, q;
    double rmin2, rmax2;       /* squared radii of Lemma R: lower bound of rmin^2, upper bound of rmax^2 */
} nvctx;

static void nv_setup(nvctx *c, double u, double v, const double box[6]) {
    c->u = u; c->v = v;
    c->G = mk(box[0], box[1]); c->Y1 = mk(box[2], box[3]); c->Y2 = mk(box[4], box[5]);
    c->p = isub(pt(1.0), c->G); c->q = iadd(pt(1.0), c->G);
    /* rmax = (|y|max + max(u, v)) / p_min */
    iv ymax2 = iadd(isqr(pt(box[3])), isqr(pt(box[5])));
    iv ymax = ymax2.hi > 0.0 ? mk(0.0, up(sqrt(ymax2.hi))) : pt(0.0);
    iv rmax = idiv(iadd(ymax, pt(max2(u, v))), pt(c->p.lo));
    c->rmax2 = up(rmax.hi * rmax.hi);
    /* rmin = min(u, v) |lambda_C - 1| / q_max, with lambda_C at the two extreme corners (5.2) */
    iv lmax2 = iadd(isqr(idiv(pt(box[3]), pt(u))), isqr(idiv(pt(box[5]), pt(v))));
    iv lmin2 = iadd(isqr(idiv(pt(box[2]), pt(u))), isqr(idiv(pt(box[4]), pt(v))));
    double m = 0.0;
    if (lmax2.hi < 1.0) m = dn(1.0 - up(sqrt(lmax2.hi)));
    else if (lmin2.lo > 1.0) m = dn(dn(sqrt(lmin2.lo)) - 1.0);
    if (m > 0.0) {
        double rmin = dn(dn(min2(u, v) * m) / c->q.hi);
        c->rmin2 = rmin > 0.0 ? dn(rmin * rmin) : 0.0;
    } else c->rmin2 = 0.0;
}

/* F on the box X1 x X2 over the parameter box; returns 0 when r may vanish */
static int nv_F(const nvctx *c, iv X1, iv X2, iv *F1, iv *F2) {
    iv r2 = iadd(isqr(X1), isqr(X2));
    if (!(r2.lo > 0.0)) return 0;
    iv r = isqrt(r2);
    *F1 = isub(isub(imul(c->p, X1), imul(pt(c->u), idiv(X1, r))), c->Y1);
    *F2 = isub(isub(imul(c->q, X2), imul(pt(c->v), idiv(X2, r))), c->Y2);
    return 1;
}

/* (7.1) on the box X1 x X2 over the parameter box; returns 0 when r may vanish */
static int nv_J(const nvctx *c, iv X1, iv X2, iv J[4]) {
    iv r2 = iadd(isqr(X1), isqr(X2));
    if (!(r2.lo > 0.0)) return 0;
    iv r3 = imul(isqrt(r2), r2);
    iv x12 = idiv(imul(X1, X2), r3);
    J[0] = isub(c->p, imul(pt(c->u), idiv(isqr(X2), r3)));
    J[1] = imul(pt(c->u), x12);
    J[2] = imul(pt(c->v), x12);
    J[3] = isub(c->q, imul(pt(c->v), idiv(isqr(X1), r3)));
    return 1;
}

/* exported for the smoke and entrance checks: out = F1, F2, J11, J12, J21, J22 as (lo, hi) pairs */
int lk_naive_box(const double par[2], const double box[6], const double x[4], double out[12]) {
    bad = 0;
    nvctx c; nv_setup(&c, par[0], par[1], box);
    iv X1 = mk(x[0], x[1]), X2 = mk(x[2], x[3]), F1, F2, J[4];
    if (!nv_F(&c, X1, X2, &F1, &F2) || !nv_J(&c, X1, X2, J) || bad) return 0;
    out[0] = F1.lo; out[1] = F1.hi; out[2] = F2.lo; out[3] = F2.hi;
    for (int i = 0; i < 4; i++) { out[4 + 2 * i] = J[i].lo; out[5 + 2 * i] = J[i].hi; }
    return !bad;
}

/* exported for the smoke checks: rmin^2 (lower bound), rmax^2 (upper bound) of Lemma R */
int lk_naive_radii(const double par[2], const double box[6], double out[2]) {
    bad = 0;
    nvctx c; nv_setup(&c, par[0], par[1], box);
    out[0] = c.rmin2; out[1] = c.rmax2;
    return !bad;
}

/* floating-point F and F' at a point (guidance only; not counted, not rigorous) */
static void fl_FJ(double u, double v, double g, double y1, double y2, double x1, double x2, double F[2], double J[4]) {
    double r = sqrt(x1 * x1 + x2 * x2), r3 = r * r * r;
    F[0] = (1.0 - g) * x1 - u * x1 / r - y1;
    F[1] = (1.0 + g) * x2 - v * x2 / r - y2;
    J[0] = (1.0 - g) - u * x2 * x2 / r3; J[1] = u * x1 * x2 / r3;
    J[2] = v * x1 * x2 / r3; J[3] = (1.0 + g) - v * x1 * x1 / r3;
}

/* Krawczyk condition (7.3) on the square m +- rad; Y is a point matrix */
static int nv_krawczyk(const nvctx *c, const double m[2], double rad, const double Y[4]) {
    bad = 0;
    iv X1 = mk(m[0] - rad, m[0] + rad), X2 = mk(m[1] - rad, m[1] + rad);
    iv F1, F2, J[4];
    if (!nv_F(c, pt(m[0]), pt(m[1]), &F1, &F2)) return 0;
    if (!nv_J(c, X1, X2, J)) return 0;
    iv Z1 = isub(X1, pt(m[0])), Z2 = isub(X2, pt(m[1]));
    iv M11 = isub(pt(1.0), iadd(imul(pt(Y[0]), J[0]), imul(pt(Y[1]), J[2])));
    iv M12 = ineg(iadd(imul(pt(Y[0]), J[1]), imul(pt(Y[1]), J[3])));
    iv M21 = ineg(iadd(imul(pt(Y[2]), J[0]), imul(pt(Y[3]), J[2])));
    iv M22 = isub(pt(1.0), iadd(imul(pt(Y[2]), J[1]), imul(pt(Y[3]), J[3])));
    iv K1 = iadd(isub(pt(m[0]), iadd(imul(pt(Y[0]), F1), imul(pt(Y[1]), F2))), iadd(imul(M11, Z1), imul(M12, Z2)));
    iv K2 = iadd(isub(pt(m[1]), iadd(imul(pt(Y[2]), F1), imul(pt(Y[3]), F2))), iadd(imul(M21, Z1), imul(M22, Z2)));
    if (bad) return 0;
    return K1.lo > X1.lo && K1.hi < X1.hi && K2.lo > X2.lo && K2.hi < X2.hi;
}

/* exported for the smoke checks */
int lk_naive_krawczyk(const double par[2], const double box[6], const double m[2], double rad, const double Y[4]) {
    nvctx c; bad = 0; nv_setup(&c, par[0], par[1], box);
    if (bad) return 0;
    return nv_krawczyk(&c, m, rad, Y);
}

typedef struct { int k1, i1, k2, i2; } xcell;
#define XQ (1 << 17)
static xcell xq[XQ];
#define KMAX 16
#define TRIED 64

/* iout: 0 ok, 1 reason, 2 N, 5 tests, 6 deepest level (k1 + k2), 7 number of K boxes, 8 Newton evaluations,
 *       10 x boxes excluded by Lemma R, 11 x boxes excluded by F, 12 Krawczyk evaluations
 * dout: 4+3j: K box j = centre x1, centre x2, radius */
int lk_naive(const double par[3], const double box[6], double beta, double side_min, int newton_max,
             int halvings_max, int cap, int *iout, double *dout) {
    for (int i = 0; i < 64; i++) iout[i] = 0;
    for (int i = 0; i < 64; i++) dout[i] = 0.0;
    bad = 0;
    double u = par[0], v = par[1], R = par[2];
    nvctx c; nv_setup(&c, u, v, box);
    if (bad) { iout[1] = F_EVAL; return 0; }
    double floor_size = beta * wP_of(box);
    double gm = 0.5 * (box[0] + box[1]), y1m = 0.5 * (box[2] + box[3]), y2m = 0.5 * (box[4] + box[5]);
    double kb[KMAX][3], tried[TRIED][2];
    int nk = 0, ntried = 0, tests = 0, newton = 0, deepest = 0, head = 0, tail = 0;
    xq[tail].k1 = 0; xq[tail].i1 = 0; xq[tail].k2 = 0; xq[tail].i2 = 0; tail++;

#define FAILN(code) do { iout[1] = (code); iout[5] = tests; iout[6] = deepest; iout[7] = nk; iout[8] = newton; return 0; } while (0)

    while (head < tail) {
        xcell q = xq[head++];
        double w1 = ldexp(2.0 * R, -q.k1), w2 = ldexp(2.0 * R, -q.k2);
        double a = -R + w1 * q.i1, b = -R + w1 * (q.i1 + 1), cc = -R + w2 * q.i2, d = -R + w2 * (q.i2 + 1);
        if (q.k1 + q.k2 > deepest) deepest = q.k1 + q.k2;
        /* 1. inside a K box */
        int inK = 0;
        for (int j = 0; j < nk; j++)
            if (a >= kb[j][0] - kb[j][2] && b <= kb[j][0] + kb[j][2] && cc >= kb[j][1] - kb[j][2] && d <= kb[j][1] + kb[j][2]) { inK = 1; break; }
        if (inK) continue;
        /* 2. one test: Lemma R, then F */
        if (tests >= cap) FAILN(F_CAP);
        tests++;
        bad = 0;
        iv X1 = mk(a, b), X2 = mk(cc, d);
        iv r2 = iadd(isqr(X1), isqr(X2));
        if (r2.hi < c.rmin2 || r2.lo > c.rmax2) { iout[10]++; continue; }
        iv F1, F2;
        if (nv_F(&c, X1, X2, &F1, &F2) && !bad) {
            if (F1.lo > 0.0 || F1.hi < 0.0 || F2.lo > 0.0 || F2.hi < 0.0) { iout[11]++; continue; }
        }
        /* 3. Newton from the centre at the midpoint parameters, then the K box ladder */
        double x1 = 0.5 * (a + b), x2 = 0.5 * (cc + d);
        int conv = 0;
        if (x1 != 0.0 || x2 != 0.0) {
            for (int it = 0; it < newton_max; it++) {
                double F[2], J[4];
                fl_FJ(u, v, gm, y1m, y2m, x1, x2, F, J); newton++;
                double det = J[0] * J[3] - J[1] * J[2];
                if (!isfinite(det) || det == 0.0) break;
                double d1 = (J[3] * F[0] - J[1] * F[1]) / det, d2 = (-J[2] * F[0] + J[0] * F[1]) / det;
                x1 -= d1; x2 -= d2;
                if (!isfinite(x1) || !isfinite(x2) || fabs(x1) > 2.0 * R || fabs(x2) > 2.0 * R || (x1 == 0.0 && x2 == 0.0)) break;
                if (fabs(d1) + fabs(d2) <= 1e-13 * (1.0 + fabs(x1) + fabs(x2))) { conv = 1; break; }
            }
        }
        if (conv) {
            int known = 0;
            for (int j = 0; j < nk; j++)
                if (fabs(x1 - kb[j][0]) <= kb[j][2] && fabs(x2 - kb[j][1]) <= kb[j][2]) { known = 1; break; }
            for (int j = 0; j < ntried && !known; j++)
                if (fabs(x1 - tried[j][0]) < 0x1p-20 && fabs(x2 - tried[j][1]) < 0x1p-20) known = 1;
            if (!known) {
                if (ntried < TRIED) { tried[ntried][0] = x1; tried[ntried][1] = x2; ntried++; }
                double F[2], J[4], Y[4], m[2] = {x1, x2};
                fl_FJ(u, v, gm, y1m, y2m, x1, x2, F, J); newton++;
                double det = J[0] * J[3] - J[1] * J[2];
                int ok = 0;
                if (isfinite(det) && det != 0.0 && nk < KMAX) {
                    Y[0] = J[3] / det; Y[1] = -J[1] / det; Y[2] = -J[2] / det; Y[3] = J[0] / det;
                    /* sweep estimate 2 |Y| rad F(x*; P) */
                    iv P1, P2;
                    bad = 0;
                    double sweep = INFINITY;
                    if (nv_F(&c, pt(x1), pt(x2), &P1, &P2) && !bad) {
                        double r1 = 0.5 * (P1.hi - P1.lo), r2f = 0.5 * (P2.hi - P2.lo);
                        sweep = 2.0 * max2(fabs(Y[0]) * r1 + fabs(Y[1]) * r2f, fabs(Y[2]) * r1 + fabs(Y[3]) * r2f);
                    }
                    double rad = min2(0.5, 0.5 * sqrt(x1 * x1 + x2 * x2));
                    for (int h = 0; h <= halvings_max && rad >= sweep && rad > 0.0; h++, rad *= 0.5) {
                        int overlap = 0;
                        for (int j = 0; j < nk; j++)
                            if (fabs(x1 - kb[j][0]) <= rad + kb[j][2] && fabs(x2 - kb[j][1]) <= rad + kb[j][2]) { overlap = 1; break; }
                        if (overlap) continue;
                        if (tests >= cap) FAILN(F_CAP);
                        tests++; iout[12]++;
                        if (nv_krawczyk(&c, m, rad, Y)) {
                            kb[nk][0] = x1; kb[nk][1] = x2; kb[nk][2] = rad; nk++; ok = 1;
                            break;
                        }
                    }
                }
                if (!ok) FAILN(F_KBOX);
                if (a >= x1 - kb[nk - 1][2] && b <= x1 + kb[nk - 1][2] && cc >= x2 - kb[nk - 1][2] && d <= x2 + kb[nk - 1][2]) continue;
            }
        }
        /* 4. split */
        double side = max2(w1, w2);
        if (!(side > floor_size && side > side_min)) FAILN(F_X_FLOOR);
        if (tail + 2 > XQ) FAILN(F_BUFFER);
        if (w1 >= w2) {
            xq[tail].k1 = q.k1 + 1; xq[tail].i1 = 2 * q.i1; xq[tail].k2 = q.k2; xq[tail].i2 = q.i2; tail++;
            xq[tail].k1 = q.k1 + 1; xq[tail].i1 = 2 * q.i1 + 1; xq[tail].k2 = q.k2; xq[tail].i2 = q.i2; tail++;
        } else {
            xq[tail].k1 = q.k1; xq[tail].i1 = q.i1; xq[tail].k2 = q.k2 + 1; xq[tail].i2 = 2 * q.i2; tail++;
            xq[tail].k1 = q.k1; xq[tail].i1 = q.i1; xq[tail].k2 = q.k2 + 1; xq[tail].i2 = 2 * q.i2 + 1; tail++;
        }
    }
    iout[0] = 1; iout[2] = nk; iout[5] = tests; iout[6] = deepest; iout[7] = nk; iout[8] = newton;
    for (int j = 0; j < nk && j < KMAX; j++) { dout[4 + 3 * j] = kb[j][0]; dout[5 + 3 * j] = kb[j][1]; dout[6 + 3 * j] = kb[j][2]; }
    return 1;
#undef FAILN
}
