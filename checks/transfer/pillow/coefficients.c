/* Local observation of a real RGB pass, not a tiled image implementation.
 * Include pinned Pillow source; trace only allocation sizes in Resample.c.
 * Tested with Python headers, GCC and section garbage collection (Linux).
 */
#define PY_SSIZE_T_CLEAN
#include <Python.h>
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static size_t sizes[2];
static int allocations;

static void *
record_malloc(size_t bytes) {
    assert(allocations < 2);
    sizes[allocations++] = bytes;
    return malloc(bytes);
}

#define malloc record_malloc
#include "Resample.c"
#undef malloc

/* No Python interpreter or concurrent access in this small C probe. */
void ImagingSectionEnter(ImagingSectionCookie *cookie) { (void)cookie; }
void ImagingSectionLeave(ImagingSectionCookie *cookie) { (void)cookie; }
void *ImagingError_MemoryError(void) { abort(); }

static void
sample(int width, int out, int expected_k, const unsigned char center[3]) {
    int *bounds;
    double *weights;
    allocations = 0;
    int stride = precompute_coeffs(width, 0.0f, (float)width, out,
                                   &LANCZOS, &bounds, &weights);
    assert(allocations == 2 && stride == expected_k);
    size_t count = (size_t)stride * out;
    assert(sizes[0] == count * sizeof(double));
    assert(sizes[1] == 2 * (size_t)out * sizeof(int));
    double *copy = malloc(sizes[0]);
    char *row = malloc((size_t)width * 4);
    char *result = calloc((size_t)out, 4);
    assert(copy && row && result);
    memcpy(copy, weights, sizes[0]);
    for (int j = 0; j < width; ++j) {
        unsigned char pixel[4] = {j % 256, (31 * j) % 256, (73 * j + 7) % 256, 0};
        memcpy(row + 4 * j, pixel, 4);
    }
    struct ImagingMemoryInstance in = {
        .mode = "RGB", .type = IMAGING_TYPE_UINT8, .bands = 3,
        .xsize = width, .ysize = 1, .pixelsize = 4, .linesize = width * 4,
        .image = &row,
    };
    struct ImagingMemoryInstance dst = in;
    dst.xsize = out;
    dst.linesize = out * 4;
    dst.image = &result;
    ImagingResampleHorizontal_8bpc(&dst, &in, 0, stride, bounds, weights);
    assert(allocations == 2);
    size_t fixed_bytes = count * sizeof(INT32);
    assert(fixed_bytes < sizes[0] && memcmp(copy, weights, fixed_bytes) != 0);
    assert(!memcmp((char *)copy + fixed_bytes, (char *)weights + fixed_bytes,
                   sizes[0] - fixed_bytes));
    for (size_t i = 0; i < count; ++i) {
        INT32 q;
        memcpy(&q, (char *)weights + i * sizeof(q), sizeof(q));
        INT32 expect = (int)(copy[i] * (1 << PRECISION_BITS) + (copy[i] < 0 ? -0.5 : 0.5));
        assert(q == expect);
    }
    unsigned char *rgb = (unsigned char *)result + 4 * (out / 2);
    assert(memcmp(rgb, center, 3) == 0);
    printf("%d -> %d k=%d allocated=%zu+%zu q22=%zu center=%d,%d,%d\n",
           width, out, stride, sizes[0], sizes[1], fixed_bytes, rgb[0], rgb[1], rgb[2]);
    free(result);
    free(row);
    free(copy);
    free(weights);
    free(bounds);
}

int main(void) {
    assert(sizeof(double) == 8 && sizeof(INT32) == 4 && PRECISION_BITS == 22);
    /* Independent center values from Image.resize on the same two rows. */
    sample(277, 81, 23, (unsigned char[]){138, 192, 125});
    sample(100003, 103, 5827, (unsigned char[]){128, 128, 127});
    return 0;
}
