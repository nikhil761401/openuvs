/* Independent re-implementation of one random-baseline trial batch (Algorithm 1) for the N3 audit.
   Written from the written specification: segment scores are integer draws, a 0/1 knapsack picks segments at
   capacity = int(0.15 * n_frames), the summary F1 is computed against every annotator and aggregated by max or avg.
   Tie-breaking follows the standard backward pass: item i is taken if dp[i][c] != dp[i-1][c]. */
#include <stdlib.h>
#include <string.h>
void run_trials(int T, int n, const int *w, const int *vals, int cap,
                int U, const int *ov, const int *truth, int use_max, double *out)
{
    int *dp = (int *)malloc((size_t)(n + 1) * (cap + 1) * sizeof(int));
    char *sel = (char *)malloc(n);
    for (int t = 0; t < T; t++) {
        const int *v = vals + (size_t)t * n;
        memset(dp, 0, (size_t)(cap + 1) * sizeof(int));
        for (int i = 1; i <= n; i++) {
            int *cur = dp + (size_t)i * (cap + 1), *prev = dp + (size_t)(i - 1) * (cap + 1);
            memcpy(cur, prev, (size_t)(cap + 1) * sizeof(int));
            int wi = w[i - 1];
            if (wi <= cap) for (int c = wi; c <= cap; c++) { int cand = prev[c - wi] + v[i - 1]; if (cand > cur[c]) cur[c] = cand; }
        }
        memset(sel, 0, n);
        int c = cap;
        for (int i = n; i >= 1; i--) {
            if (dp[(size_t)i * (cap + 1) + c] != dp[(size_t)(i - 1) * (cap + 1) + c]) { sel[i - 1] = 1; c -= w[i - 1]; }
        }
        long pred = 0; for (int i = 0; i < n; i++) if (sel[i]) pred += w[i];
        double acc = 0.0, best = 0.0;
        for (int u = 0; u < U; u++) {
            long o = 0; for (int i = 0; i < n; i++) if (sel[i]) o += ov[(size_t)u * n + i];
            double f = (pred == 0 || truth[u] == 0) ? 0.0 : 2.0 * (double)o / (double)(pred + truth[u]);
            acc += f; if (f > best) best = f;
        }
        out[t] = use_max ? best : acc / U;
    }
    free(dp); free(sel);
}
