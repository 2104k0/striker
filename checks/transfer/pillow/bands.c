/* Probe two index and accounting contracts from the first draft.
 * Build with the same flags and pinned source as coefficients.c.
 * Only filtering metadata is allocated, never the large raster.
 */
#define PY_SSIZE_T_CLEAN
#include <Python.h>
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include "Resample.c"

void *ImagingError_MemoryError(void) { abort(); }

static int
support(int n, int out, int first, int end, size_t *packed, size_t *raw) {
    int *bounds;
    double *weights;
    int k = precompute_coeffs(n, 0, (float)n, out, &LANCZOS, &bounds, &weights);
    assert(k && 0 <= first && first < end && end <= out);
    int low = n, high = 0;
    for (int j = first; j < end; ++j) {
        if (bounds[2*j] < low) low = bounds[2*j];
        int right = bounds[2*j] + bounds[2*j+1];
        if (right > high) high = right;
    }
    printf("%d -> %d [%d,%d) k=%d source [%d,%d)\n", n, out, first, end, k, low, high);
    if (n == out) assert(low == 38 && high == 48);
    *packed += (size_t)out * (2 * sizeof(int) + k * sizeof(INT32));
    *raw += (size_t)out * (2 * sizeof(int) + k * sizeof(double));
    free(bounds);
    free(weights);
    return high - low;
}

int main(void) {
    size_t packed = 0, raw = 0;
    assert(sizeof(int) == 4 && sizeof(INT32) == 4 && sizeof(double) == 8);
    assert(support(173, 173, 40, 45, &packed, &raw) == 10);
    packed = raw = 0;
    int width = support(100003, 103, 0, 103, &packed, &raw);
    int rows = support(10007, 5003, 2501, 2502, &packed, &raw);
    size_t four_buffers = ((size_t)width * rows + 103 * rows + 103 + 256 * 256) * 4;
    printf("buffers=%zu; packed=%zu total=%zu; double=%zu total=%zu\n",
           four_buffers, packed, four_buffers + packed, raw, four_buffers + raw);
    size_t budget = 6u << 20;
    assert(four_buffers <= budget && four_buffers + packed > budget);
}
