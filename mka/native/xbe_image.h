#ifndef MKA_XBE_IMAGE_H
#define MKA_XBE_IMAGE_H
#include <stddef.h>
#include <stdint.h>

typedef struct {
    uint8_t *bytes;
    uint32_t base, size, entry, section_count;
} MkaXbeImage;

/* Zero-initialized output required. On success caller owns bytes.
 * This is a data-only guest image, not executable host memory. */
int mka_xbe_load(const uint8_t *file, size_t length, MkaXbeImage *out);
void mka_xbe_free(MkaXbeImage *image);
void *mka_xbe_address(MkaXbeImage *image, uint32_t va, size_t length);
#endif
