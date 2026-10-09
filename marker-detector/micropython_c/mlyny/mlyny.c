/*
 * mlyny — MicroPython USER_C_MODULE
 * Natywne: lokalny próg B/W, findery 1:1:3:1:1, warp + orientacja (3 kreski).
 *
 * API:
 *   mlyny.threshold(buf, w, h, block=24, c=16, step=4) -> bytearray
 *   mlyny.detect_marker(buf, w, h, step=4) -> (ok, finders, content, binary, msg)
 *   mlyny.warp(buf, w, h, corners, out_w, out_h) -> bytearray|None  (+ orientacja)
 *   mlyny.detect_warp(buf, w, h, out_size=240, step=4) -> (ok, finders, content, warped, msg)
 */

#include <math.h>
#include <string.h>
#include <stdlib.h>
#include <stdio.h>

#include "py/runtime.h"
#include "py/obj.h"
#include "py/objarray.h"
#include "py/objstr.h"
#include "py/binary.h"
#include "py/misc.h"

#define MLYNY_MAX_RAW 96
#define MLYNY_MAX_CLUSTERS 24
#define MLYNY_RATIO_TOL 0.65f

typedef struct {
    float x, y, s;
} mlyny_pt_t;

typedef struct {
    float x, y;
} mlyny_xy_t;

/* ---------- geometry ---------- */

static int mlyny_gauss(float A[8][9]) {
    for (int col = 0; col < 8; col++) {
        int pivot = col;
        float best = fabsf(A[col][col]);
        for (int r = col + 1; r < 8; r++) {
            float v = fabsf(A[r][col]);
            if (v > best) {
                best = v;
                pivot = r;
            }
        }
        if (best < 1e-9f) {
            return 0;
        }
        if (pivot != col) {
            for (int c = col; c < 9; c++) {
                float t = A[col][c];
                A[col][c] = A[pivot][c];
                A[pivot][c] = t;
            }
        }
        float div = A[col][col];
        for (int c = col; c < 9; c++) {
            A[col][c] /= div;
        }
        for (int r = 0; r < 8; r++) {
            if (r == col) {
                continue;
            }
            float f = A[r][col];
            if (f == 0) {
                continue;
            }
            for (int c = col; c < 9; c++) {
                A[r][c] -= f * A[col][c];
            }
        }
    }
    return 1;
}

static int mlyny_solve_h(const mlyny_xy_t src[4], const mlyny_xy_t dst[4], float h[9]) {
    float A[8][9];
    memset(A, 0, sizeof(A));
    for (int i = 0; i < 4; i++) {
        float x = src[i].x, y = src[i].y, u = dst[i].x, v = dst[i].y;
        int r0 = i * 2, r1 = i * 2 + 1;
        A[r0][0] = x;
        A[r0][1] = y;
        A[r0][2] = 1;
        A[r0][6] = -x * u;
        A[r0][7] = -y * u;
        A[r0][8] = u;
        A[r1][3] = x;
        A[r1][4] = y;
        A[r1][5] = 1;
        A[r1][6] = -x * v;
        A[r1][7] = -y * v;
        A[r1][8] = v;
    }
    if (!mlyny_gauss(A)) {
        return 0;
    }
    for (int i = 0; i < 8; i++) {
        h[i] = A[i][8];
    }
    h[8] = 1.0f;
    return 1;
}

static int mlyny_invert_h(const float h[9], float out[9]) {
    float a = h[0], b = h[1], c = h[2];
    float d = h[3], e = h[4], f = h[5];
    float g = h[6], hh = h[7], i = h[8];
    float det = a * (e * i - f * hh) - b * (d * i - f * g) + c * (d * hh - e * g);
    if (fabsf(det) < 1e-9f) {
        return 0;
    }
    float id = 1.0f / det;
    out[0] = (e * i - f * hh) * id;
    out[1] = (c * hh - b * i) * id;
    out[2] = (b * f - c * e) * id;
    out[3] = (f * g - d * i) * id;
    out[4] = (a * i - c * g) * id;
    out[5] = (c * d - a * f) * id;
    out[6] = (d * hh - e * g) * id;
    out[7] = (b * g - a * hh) * id;
    out[8] = (a * e - b * d) * id;
    return 1;
}

static int mlyny_apply_h(const float h[9], float x, float y, float *ox, float *oy) {
    float w = h[6] * x + h[7] * y + h[8];
    if (fabsf(w) < 1e-9f) {
        return 0;
    }
    *ox = (h[0] * x + h[1] * y + h[2]) / w;
    *oy = (h[3] * x + h[4] * y + h[5]) / w;
    return 1;
}

static void mlyny_order_corners(mlyny_xy_t pts[4]) {
    /* sort by x+y for tl/br */
    for (int i = 0; i < 3; i++) {
        for (int j = i + 1; j < 4; j++) {
            if ((pts[j].x + pts[j].y) < (pts[i].x + pts[i].y)) {
                mlyny_xy_t t = pts[i];
                pts[i] = pts[j];
                pts[j] = t;
            }
        }
    }
    mlyny_xy_t tl = pts[0], br = pts[3], a = pts[1], b = pts[2];
    if ((a.x - a.y) > (b.x - b.y)) {
        mlyny_xy_t t = a;
        a = b;
        b = t;
    }
    mlyny_xy_t bl = a, tr = b;
    float cross = (tr.x - tl.x) * (bl.y - tl.y) - (tr.y - tl.y) * (bl.x - tl.x);
    if (cross < 0) {
        mlyny_xy_t t = bl;
        bl = tr;
        tr = t;
    }
    pts[0] = tl;
    pts[1] = tr;
    pts[2] = br;
    pts[3] = bl;
}

/* ---------- threshold ---------- */

static void mlyny_threshold(const uint8_t *src, uint8_t *dst, int w, int h, int block, int c, int step) {
    if (block < 8) {
        block = 8;
    }
    if (step < 1) {
        step = 1;
    }
    for (int y0 = 0; y0 < h; y0 += block) {
        int y1 = y0 + block;
        if (y1 > h) {
            y1 = h;
        }
        for (int x0 = 0; x0 < w; x0 += block) {
            int x1 = x0 + block;
            if (x1 > w) {
                x1 = w;
            }
            int total = 0, count = 0;
            for (int y = y0; y < y1; y += step) {
                const uint8_t *row = src + y * w;
                for (int x = x0; x < x1; x += step) {
                    total += row[x];
                    count++;
                }
            }
            int thr = (count ? total / count : 128) - c;
            for (int y = y0; y < y1; y++) {
                const uint8_t *row = src + y * w;
                uint8_t *out = dst + y * w;
                for (int x = x0; x < x1; x++) {
                    out[x] = (row[x] < thr) ? 0 : 255;
                }
            }
        }
    }
}

/* ---------- finders ---------- */

static int mlyny_ratio_ok(const int widths[5]) {
    int mn = widths[0];
    for (int i = 1; i < 5; i++) {
        if (widths[i] < mn) {
            mn = widths[i];
        }
    }
    if (mn < 1) {
        return 0;
    }
    float unit = (widths[0] + widths[1] + widths[3] + widths[4]) / 4.0f;
    if (unit < 1.0f) {
        return 0;
    }
    const float tgt[5] = {1, 1, 3, 1, 1};
    for (int i = 0; i < 5; i++) {
        if (fabsf(widths[i] / unit - tgt[i]) > MLYNY_RATIO_TOL) {
            return 0;
        }
    }
    return 1;
}

static int mlyny_side(const uint8_t *row, int w, int pos, int dir, int segs[2]) {
    int expect = 255;
    for (int s = 0; s < 2; s++) {
        if (pos < 0 || pos >= w || row[pos] != expect) {
            return 0;
        }
        int n = 0;
        while (pos >= 0 && pos < w && row[pos] == expect) {
            n++;
            pos += dir;
        }
        segs[s] = n;
        expect = (expect == 255) ? 0 : 255;
    }
    return 1;
}

static int mlyny_widths_at(const uint8_t *row, int w, int x, float *cx, float *size) {
    if (x < 0 || x >= w || row[x] != 0) {
        return 0;
    }
    int r = x;
    while (r + 1 < w && row[r + 1] == 0) {
        r++;
    }
    int l = x;
    while (l - 1 >= 0 && row[l - 1] == 0) {
        l--;
    }
    int mid = r - l + 1;
    int left[2], right[2];
    if (!mlyny_side(row, w, l - 1, -1, left)) {
        return 0;
    }
    if (!mlyny_side(row, w, r + 1, 1, right)) {
        return 0;
    }
    int widths[5] = {left[1], left[0], mid, right[0], right[1]};
    if (!mlyny_ratio_ok(widths)) {
        return 0;
    }
    *cx = (l + r) * 0.5f;
    *size = (float)(widths[0] + widths[1] + widths[2] + widths[3] + widths[4]);
    return 1;
}

static int mlyny_verify_col(const uint8_t *bin, int w, int h, int cx, int cy, float size) {
    int y0 = cy - (int)size;
    int y1 = cy + (int)size;
    if (y0 < 0) {
        y0 = 0;
    }
    if (y1 >= h) {
        y1 = h - 1;
    }
    int len = y1 - y0 + 1;
    if (len < 5 || cx < 0 || cx >= w) {
        return 0;
    }
    /* stack column — size bounded by image */
    uint8_t col[512];
    if (len > (int)sizeof(col)) {
        len = (int)sizeof(col);
        y1 = y0 + len - 1;
    }
    for (int i = 0; i < len; i++) {
        col[i] = bin[(y0 + i) * w + cx];
    }
    int local = cy - y0;
    if (local < 0 || local >= len) {
        return 0;
    }
    if (col[local] != 0) {
        int found = -1;
        int lim = (int)size;
        for (int d = 0; d < lim && found < 0; d++) {
            for (int s = -1; s <= 1; s += 2) {
                int j = local + s * d;
                if (j >= 0 && j < len && col[j] == 0) {
                    found = j;
                    break;
                }
            }
        }
        if (found < 0) {
            return 0;
        }
        local = found;
    }
    float cx2, sz2;
    if (!mlyny_widths_at(col, len, local, &cx2, &sz2)) {
        return 0;
    }
    return fabsf(sz2 - size) <= size * 0.75f;
}

static int mlyny_cluster(mlyny_pt_t *raw, int n, float merge, mlyny_pt_t *out, int max_out) {
    float md2 = merge * merge;
    float sx[MLYNY_MAX_CLUSTERS], sy[MLYNY_MAX_CLUSTERS], ss[MLYNY_MAX_CLUSTERS];
    int cnt[MLYNY_MAX_CLUSTERS];
    int nc = 0;
    for (int i = 0; i < n; i++) {
        int placed = 0;
        for (int c = 0; c < nc; c++) {
            float cx = sx[c] / cnt[c];
            float cy = sy[c] / cnt[c];
            float dx = raw[i].x - cx;
            float dy = raw[i].y - cy;
            if (dx * dx + dy * dy <= md2) {
                sx[c] += raw[i].x;
                sy[c] += raw[i].y;
                ss[c] += raw[i].s;
                cnt[c]++;
                placed = 1;
                break;
            }
        }
        if (!placed && nc < MLYNY_MAX_CLUSTERS) {
            sx[nc] = raw[i].x;
            sy[nc] = raw[i].y;
            ss[nc] = raw[i].s;
            cnt[nc] = 1;
            nc++;
        }
    }
    int nout = nc < max_out ? nc : max_out;
    for (int i = 0; i < nout; i++) {
        out[i].x = sx[i] / cnt[i];
        out[i].y = sy[i] / cnt[i];
        out[i].s = ss[i] / cnt[i];
    }
    return nout;
}

static int mlyny_find_finders(const uint8_t *bin, int w, int h, int step, int y_phase, mlyny_pt_t *out, int max_out) {
    if (step < 1) {
        step = 1;
    }
    int phase = y_phase % step;
    mlyny_pt_t raw[MLYNY_MAX_RAW];
    int nr = 0;
    for (int y = phase; y < h; y += step) {
        const uint8_t *row = bin + y * w;
        int x = 0;
        while (x < w) {
            while (x < w && row[x] != 0) {
                x++;
            }
            if (x >= w) {
                break;
            }
            int start = x;
            while (x < w && row[x] == 0) {
                x++;
            }
            int run = x - start;
            if (run < 2) {
                continue;
            }
            int mid = (start + x - 1) / 2;
            float cx, size;
            if (!mlyny_widths_at(row, w, mid, &cx, &size)) {
                continue;
            }
            if (size < 8 || size > 220) {
                continue;
            }
            if (!mlyny_verify_col(bin, w, h, (int)cx, y, size)) {
                continue;
            }
            if (nr < MLYNY_MAX_RAW) {
                raw[nr].x = cx;
                raw[nr].y = (float)y;
                raw[nr].s = size;
                nr++;
            }
        }
    }
    float merge = (float)(step * 5);
    if (merge < 10) {
        merge = 10;
    }
    return mlyny_cluster(raw, nr, merge, out, max_out);
}

static float mlyny_quad_area(const mlyny_xy_t p[4]) {
    float a = 0;
    for (int i = 0; i < 4; i++) {
        int j = (i + 1) & 3;
        a += p[i].x * p[j].y - p[j].x * p[i].y;
    }
    return fabsf(a) * 0.5f;
}

static int mlyny_pick_four(mlyny_pt_t *centers, int n, mlyny_xy_t quad[4]) {
    if (n < 4) {
        return 0;
    }
    /* rank by size desc, take up to 8 */
    for (int i = 0; i < n; i++) {
        for (int j = i + 1; j < n; j++) {
            if (centers[j].s > centers[i].s) {
                mlyny_pt_t t = centers[i];
                centers[i] = centers[j];
                centers[j] = t;
            }
        }
    }
    int m = n < 8 ? n : 8;
    float best_a = 0;
    int found = 0;
    mlyny_xy_t best[4];
    for (int i = 0; i < m; i++) {
        for (int j = i + 1; j < m; j++) {
            for (int k = j + 1; k < m; k++) {
                for (int l = k + 1; l < m; l++) {
                    mlyny_xy_t pts[4] = {
                        {centers[i].x, centers[i].y},
                        {centers[j].x, centers[j].y},
                        {centers[k].x, centers[k].y},
                        {centers[l].x, centers[l].y},
                    };
                    mlyny_order_corners(pts);
                    float a = mlyny_quad_area(pts);
                    if (a > best_a) {
                        best_a = a;
                        for (int t = 0; t < 4; t++) {
                            best[t] = pts[t];
                        }
                        found = 1;
                    }
                }
            }
        }
    }
    if (!found) {
        return 0;
    }
    for (int i = 0; i < 4; i++) {
        quad[i] = best[i];
    }
    return 1;
}

static const mlyny_xy_t MLYNY_FINDER_MOD[4] = {
    {5.5f, 5.5f}, {43.5f, 5.5f}, {43.5f, 43.5f}, {5.5f, 43.5f},
};
static const mlyny_xy_t MLYNY_CONTENT_MOD[4] = {
    {12.35f, 12.35f}, {36.65f, 12.35f}, {36.65f, 36.65f}, {12.35f, 36.65f},
};

static int mlyny_content_from_finders(const mlyny_xy_t quad[4], mlyny_xy_t content[4]) {
    float h[9];
    if (!mlyny_solve_h(MLYNY_FINDER_MOD, quad, h)) {
        /* affine fallback */
        const float frac = 6.5f / 38.0f;
        const mlyny_xy_t *tl = &quad[0], *tr = &quad[1], *br = &quad[2], *bl = &quad[3];
        #define INSET(p, th, tv) \
            ((mlyny_xy_t){ (p)->x + ((th)->x - (p)->x) * frac + ((tv)->x - (p)->x) * frac, \
                           (p)->y + ((th)->y - (p)->y) * frac + ((tv)->y - (p)->y) * frac })
        content[0] = INSET(tl, tr, bl);
        content[1] = INSET(tr, tl, br);
        content[2] = INSET(br, bl, tr);
        content[3] = INSET(bl, br, tl);
        #undef INSET
        return 1;
    }
    for (int i = 0; i < 4; i++) {
        if (!mlyny_apply_h(h, MLYNY_CONTENT_MOD[i].x, MLYNY_CONTENT_MOD[i].y, &content[i].x, &content[i].y)) {
            return 0;
        }
    }
    return 1;
}

/* ---------- orientation (3 kreski w luce nad contentem) ---------- */

static int mlyny_pix(const uint8_t *gray, int w, int h, float x, float y) {
    int ix = (int)(x + 0.5f);
    int iy = (int)(y + 0.5f);
    if (ix >= 0 && ix < w && iy >= 0 && iy < h) {
        return (int)gray[iy * w + ix];
    }
    return 255;
}

static int mlyny_count_clusters(const uint8_t *profile, int n) {
    int clusters = 0;
    int in_run = 0;
    for (int i = 0; i < n; i++) {
        if (profile[i] && !in_run) {
            clusters++;
            in_run = 1;
        } else if (!profile[i]) {
            in_run = 0;
        }
    }
    return clusters;
}

static int mlyny_orientation_edge_score(const uint8_t *gray, int w, int h, const mlyny_xy_t corners[4], int edge_i) {
    mlyny_xy_t a = corners[edge_i];
    mlyny_xy_t b = corners[(edge_i + 1) & 3];
    float cx = (corners[0].x + corners[1].x + corners[2].x + corners[3].x) * 0.25f;
    float cy = (corners[0].y + corners[1].y + corners[2].y + corners[3].y) * 0.25f;
    float mx = (a.x + b.x) * 0.5f;
    float my = (a.y + b.y) * 0.5f;
    float ox = mx - cx, oy = my - cy;
    float span = sqrtf((a.x - b.x) * (a.x - b.x) + (a.y - b.y) * (a.y - b.y));
    if (span < 1.0f) {
        return 0;
    }
    float nrm = sqrtf(ox * ox + oy * oy);
    if (nrm < 1e-6f) {
        return 0;
    }
    float ux = ox / nrm, uy = oy / nrm;

    const int samples = 64;
    uint8_t profile[64];
    const float dist_fracs[4] = {0.05f, 0.08f, 0.11f, 0.14f};
    int best = 0;
    for (int di = 0; di < 4; di++) {
        float d = span * dist_fracs[di];
        float dx = ux * d, dy = uy * d;
        int dark = 0;
        for (int i = 0; i < samples; i++) {
            float t = (i + 0.5f) / (float)samples;
            if (t < 0.12f || t > 0.88f) {
                profile[i] = 0;
                continue;
            }
            float x = a.x + (b.x - a.x) * t + dx;
            float y = a.y + (b.y - a.y) * t + dy;
            uint8_t dark_px = (mlyny_pix(gray, w, h, x, y) < 140) ? 1 : 0;
            profile[i] = dark_px;
            dark += dark_px;
        }
        int clusters = mlyny_count_clusters(profile, samples);
        int score;
        if (clusters == 3) {
            score = dark + 50;
        } else if (clusters == 2) {
            score = dark + 20;
        } else if (clusters >= 4) {
            score = dark / 2;
        } else {
            score = dark - 25;
            if (score < 0) {
                score = 0;
            }
        }
        if (score > best) {
            best = score;
        }
    }
    return best;
}

/* Zwraca obrót CCW 0/90/180/270 — kreski u góry. */
static int mlyny_detect_orientation(const uint8_t *gray, int w, int h, const mlyny_xy_t corners[4]) {
    int best_rot = 0;
    int best_score = -1;
    for (int edge_i = 0; edge_i < 4; edge_i++) {
        int score = mlyny_orientation_edge_score(gray, w, h, corners, edge_i);
        if (score > best_score) {
            best_score = score;
            best_rot = edge_i * 90;
        }
    }
    if (best_score < 20) {
        return 0;
    }
    return best_rot;
}

/* Obrót CCW 0/90/180/270 in-place (tylko square). */
static void mlyny_rotate_square(uint8_t *img, int n, int degrees) {
    int turns = ((degrees / 90) % 4 + 4) % 4;
    if (turns == 0 || n <= 0) {
        return;
    }
    size_t bytes = (size_t)n * (size_t)n;
    uint8_t *tmp = m_new(uint8_t, bytes);
    for (int t = 0; t < turns; t++) {
        for (int r = 0; r < n; r++) {
            for (int c = 0; c < n; c++) {
                /* 90° CCW: dst[r,c] = src[n-1-c, r] */
                tmp[r * n + c] = img[(n - 1 - c) * n + r];
            }
        }
        memcpy(img, tmp, bytes);
    }
    m_del(uint8_t, tmp, bytes);
}

static int mlyny_warp(const uint8_t *src, int w, int h, const mlyny_xy_t corners[4], int out_w, int out_h, uint8_t *dst) {
    mlyny_xy_t dstc[4] = {
        {0, 0}, {(float)(out_w - 1), 0}, {(float)(out_w - 1), (float)(out_h - 1)}, {0, (float)(out_h - 1)},
    };
    float hf[9], hi[9];
    if (!mlyny_solve_h(corners, dstc, hf)) {
        return 0;
    }
    if (!mlyny_invert_h(hf, hi)) {
        return 0;
    }
    memset(dst, 255, (size_t)out_w * (size_t)out_h);
    for (int y = 0; y < out_h; y++) {
        for (int x = 0; x < out_w; x++) {
            float sx, sy;
            if (!mlyny_apply_h(hi, (float)x, (float)y, &sx, &sy)) {
                continue;
            }
            int ix = (int)(sx + 0.5f);
            int iy = (int)(sy + 0.5f);
            if (ix >= 0 && ix < w && iy >= 0 && iy < h) {
                dst[y * out_w + x] = src[iy * w + ix];
            }
        }
    }
    /* Korekcja orientacji: 3 kreski w luce → górna krawędź warpa */
    if (out_w == out_h) {
        int rot = mlyny_detect_orientation(src, w, h, corners);
        if (rot) {
            mlyny_rotate_square(dst, out_w, rot);
        }
    }
    return 1;
}

static mp_obj_t mlyny_new_bytearray_take(uint8_t *data, size_t n) {
    /* kopia do managed bytearray, zwolnij tymczasowy bufor */
    mp_obj_t o = mp_obj_new_bytearray(n, data);
    m_del(uint8_t, data, n);
    return o;
}

static const uint8_t *mlyny_get_buf(mp_obj_t obj, size_t need) {
    mp_buffer_info_t bufinfo;
    mp_get_buffer_raise(obj, &bufinfo, MP_BUFFER_READ);
    if (bufinfo.len < need) {
        mp_raise_ValueError(MP_ERROR_TEXT("buffer too small"));
    }
    return (const uint8_t *)bufinfo.buf;
}

static mp_obj_t mlyny_xy_tuple(float x, float y) {
    mp_obj_t items[2] = {mp_obj_new_float(x), mp_obj_new_float(y)};
    return mp_obj_new_tuple(2, items);
}

static mp_obj_t mlyny_list_xy(const mlyny_xy_t *pts, int n) {
    mp_obj_t list = mp_obj_new_list(0, NULL);
    for (int i = 0; i < n; i++) {
        mp_obj_list_append(list, mlyny_xy_tuple(pts[i].x, pts[i].y));
    }
    return list;
}

static int mlyny_parse_corners(mp_obj_t obj, mlyny_xy_t out[4]) {
    size_t len;
    mp_obj_t *items;
    mp_obj_get_array(obj, &len, &items);
    if (len != 4) {
        mp_raise_ValueError(MP_ERROR_TEXT("need 4 corners"));
    }
    for (int i = 0; i < 4; i++) {
        size_t n2;
        mp_obj_t *xy;
        mp_obj_get_array(items[i], &n2, &xy);
        if (n2 < 2) {
            mp_raise_ValueError(MP_ERROR_TEXT("corner needs x,y"));
        }
        out[i].x = mp_obj_get_float(xy[0]);
        out[i].y = mp_obj_get_float(xy[1]);
    }
    return 1;
}

static mp_obj_t mlyny_threshold_py(size_t n_args, const mp_obj_t *args) {
    const uint8_t *src = mlyny_get_buf(args[0], 1);
    int w = mp_obj_get_int(args[1]);
    int h = mp_obj_get_int(args[2]);
    int block = 24, c = 16, step = 4;
    if (n_args > 3) {
        block = mp_obj_get_int(args[3]);
    }
    if (n_args > 4) {
        c = mp_obj_get_int(args[4]);
    }
    if (n_args > 5) {
        step = mp_obj_get_int(args[5]);
    }
    size_t need = (size_t)w * (size_t)h;
    src = mlyny_get_buf(args[0], need);
    uint8_t *dst = m_new(uint8_t, need);
    mlyny_threshold(src, dst, w, h, block, c, step);
    return mlyny_new_bytearray_take(dst, need);
}
static MP_DEFINE_CONST_FUN_OBJ_VAR_BETWEEN(mlyny_threshold_obj, 3, 6, mlyny_threshold_py);

static int mlyny_detect_core(const uint8_t *gray, int w, int h, int step,
                             mlyny_xy_t quad[4], mlyny_xy_t content[4], uint8_t *binary) {
    mlyny_threshold(gray, binary, w, h, 24, 16, 4);
    int st = step < 1 ? 1 : step;
    mlyny_pt_t centers[MLYNY_MAX_CLUSTERS];
    int nc = mlyny_find_finders(binary, w, h, st, 0, centers, MLYNY_MAX_CLUSTERS);
    if (nc < 4 && st > 1) {
        mlyny_pt_t extra[MLYNY_MAX_CLUSTERS];
        int ne = mlyny_find_finders(binary, w, h, st, st / 2, extra, MLYNY_MAX_CLUSTERS);
        if (ne > 0) {
            mlyny_pt_t merged_raw[MLYNY_MAX_CLUSTERS * 2];
            int nm = 0;
            for (int i = 0; i < nc && nm < MLYNY_MAX_CLUSTERS * 2; i++) {
                merged_raw[nm++] = centers[i];
            }
            for (int i = 0; i < ne && nm < MLYNY_MAX_CLUSTERS * 2; i++) {
                merged_raw[nm++] = extra[i];
            }
            float merge = (float)(st * 5);
            if (merge < 10) {
                merge = 10;
            }
            nc = mlyny_cluster(merged_raw, nm, merge, centers, MLYNY_MAX_CLUSTERS);
        }
    }
    if (nc < 4) {
        return -nc; /* negative = count */
    }
    if (!mlyny_pick_four(centers, nc, quad)) {
        return -100;
    }
    if (!mlyny_content_from_finders(quad, content)) {
        return -101;
    }
    return 1;
}

static mp_obj_t mlyny_detect_marker_py(size_t n_args, const mp_obj_t *args) {
    int w = mp_obj_get_int(args[1]);
    int h = mp_obj_get_int(args[2]);
    int step = 4;
    if (n_args > 3) {
        step = mp_obj_get_int(args[3]);
    }
    size_t need = (size_t)w * (size_t)h;
    const uint8_t *gray = mlyny_get_buf(args[0], need);
    uint8_t *binary = m_new(uint8_t, need);
    mlyny_xy_t quad[4], content[4];
    int rc = mlyny_detect_core(gray, w, h, step, quad, content, binary);

    mp_obj_t items[5];
    if (rc == 1) {
        items[0] = mp_const_true;
        items[1] = mlyny_list_xy(quad, 4);
        items[2] = mlyny_list_xy(content, 4);
        items[3] = mlyny_new_bytearray_take(binary, need);
        items[4] = mp_obj_new_str("lock", 4);
    } else {
        items[0] = mp_const_false;
        items[1] = mp_obj_new_list(0, NULL);
        items[2] = mp_obj_new_list(0, NULL);
        items[3] = mlyny_new_bytearray_take(binary, need);
        char msg[24];
        if (rc == -100) {
            snprintf(msg, sizeof(msg), "no quad");
        } else if (rc == -101) {
            snprintf(msg, sizeof(msg), "content fail");
        } else {
            snprintf(msg, sizeof(msg), "finders=%d", rc < 0 ? -rc : 0);
        }
        items[4] = mp_obj_new_str(msg, strlen(msg));
    }
    return mp_obj_new_tuple(5, items);
}
static MP_DEFINE_CONST_FUN_OBJ_VAR_BETWEEN(mlyny_detect_marker_obj, 3, 4, mlyny_detect_marker_py);

static mp_obj_t mlyny_warp_py(size_t n_args, const mp_obj_t *args) {
    int w = mp_obj_get_int(args[1]);
    int h = mp_obj_get_int(args[2]);
    mlyny_xy_t corners[4];
    mlyny_parse_corners(args[3], corners);
    int out_w = mp_obj_get_int(args[4]);
    int out_h = mp_obj_get_int(args[5]);
    size_t need = (size_t)w * (size_t)h;
    const uint8_t *src = mlyny_get_buf(args[0], need);
    size_t out_n = (size_t)out_w * (size_t)out_h;
    uint8_t *dst = m_new(uint8_t, out_n);
    if (!mlyny_warp(src, w, h, corners, out_w, out_h, dst)) {
        m_del(uint8_t, dst, out_n);
        return mp_const_none;
    }
    return mlyny_new_bytearray_take(dst, out_n);
}
static MP_DEFINE_CONST_FUN_OBJ_VAR_BETWEEN(mlyny_warp_obj, 6, 6, mlyny_warp_py);

static mp_obj_t mlyny_detect_warp_py(size_t n_args, const mp_obj_t *args) {
    int w = mp_obj_get_int(args[1]);
    int h = mp_obj_get_int(args[2]);
    int out_size = 240;
    int step = 4;
    if (n_args > 3) {
        out_size = mp_obj_get_int(args[3]);
    }
    if (n_args > 4) {
        step = mp_obj_get_int(args[4]);
    }
    size_t need = (size_t)w * (size_t)h;
    const uint8_t *gray = mlyny_get_buf(args[0], need);
    uint8_t *binary = m_new(uint8_t, need);
    mlyny_xy_t quad[4], content[4];
    int rc = mlyny_detect_core(gray, w, h, step, quad, content, binary);

    mp_obj_t items[5];
    if (rc != 1) {
        m_del(uint8_t, binary, need);
        items[0] = mp_const_false;
        items[1] = mp_obj_new_list(0, NULL);
        items[2] = mp_obj_new_list(0, NULL);
        items[3] = mp_const_none;
        char msg[24];
        snprintf(msg, sizeof(msg), "finders=%d", rc < 0 && rc > -100 ? -rc : 0);
        items[4] = mp_obj_new_str(msg, strlen(msg));
        return mp_obj_new_tuple(5, items);
    }

    size_t out_n = (size_t)out_size * (size_t)out_size;
    uint8_t *warped = m_new(uint8_t, out_n);
    /* warp z binary (klucz B/W) */
    if (!mlyny_warp(binary, w, h, content, out_size, out_size, warped)) {
        m_del(uint8_t, binary, need);
        m_del(uint8_t, warped, out_n);
        items[0] = mp_const_false;
        items[1] = mlyny_list_xy(quad, 4);
        items[2] = mlyny_list_xy(content, 4);
        items[3] = mp_const_none;
        items[4] = mp_obj_new_str("warp fail", 9);
        return mp_obj_new_tuple(5, items);
    }
    m_del(uint8_t, binary, need);
    items[0] = mp_const_true;
    items[1] = mlyny_list_xy(quad, 4);
    items[2] = mlyny_list_xy(content, 4);
    items[3] = mlyny_new_bytearray_take(warped, out_n);
    items[4] = mp_obj_new_str("lock", 4);
    return mp_obj_new_tuple(5, items);
}
static MP_DEFINE_CONST_FUN_OBJ_VAR_BETWEEN(mlyny_detect_warp_obj, 3, 5, mlyny_detect_warp_py);

static const mp_rom_map_elem_t mlyny_module_globals_table[] = {
    { MP_ROM_QSTR(MP_QSTR___name__), MP_ROM_QSTR(MP_QSTR_mlyny) },
    { MP_ROM_QSTR(MP_QSTR_threshold), MP_ROM_PTR(&mlyny_threshold_obj) },
    { MP_ROM_QSTR(MP_QSTR_detect_marker), MP_ROM_PTR(&mlyny_detect_marker_obj) },
    { MP_ROM_QSTR(MP_QSTR_warp), MP_ROM_PTR(&mlyny_warp_obj) },
    { MP_ROM_QSTR(MP_QSTR_detect_warp), MP_ROM_PTR(&mlyny_detect_warp_obj) },
};
static MP_DEFINE_CONST_DICT(mlyny_module_globals, mlyny_module_globals_table);

const mp_obj_module_t mlyny_user_cmodule = {
    .base = { &mp_type_module },
    .globals = (mp_obj_dict_t *)&mlyny_module_globals,
};

MP_REGISTER_MODULE(MP_QSTR_mlyny, mlyny_user_cmodule);
