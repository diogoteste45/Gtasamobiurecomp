#include "xbe_image.h"
#include <stdlib.h>
#include <string.h>

#define MAX_IMAGE (128u * 1024u * 1024u)
#define SECTION_SIZE 56u
static uint32_t le32(const uint8_t *p) {
    return (uint32_t)p[0] | ((uint32_t)p[1] << 8) |
        ((uint32_t)p[2] << 16) | ((uint32_t)p[3] << 24);
}
static int range(size_t total, size_t start, size_t len) {
    return start <= total && len <= total - start;
}
void mka_xbe_free(MkaXbeImage *im) {
    if (im) { free(im->bytes); memset(im, 0, sizeof *im); }
}
void *mka_xbe_address(MkaXbeImage *im, uint32_t va, size_t length) {
    if (!im || !im->bytes || va < im->base ||
        !range(im->size, va - im->base, length)) return NULL;
    return im->bytes + (va - im->base);
}
int mka_xbe_load(const uint8_t *f, size_t n, MkaXbeImage *out) {
    if (!out || out->bytes || !f || n < 0x178 || memcmp(f,"XBEH",4)) return -1;
    MkaXbeImage im = {0};
    im.base = le32(f+0x104);
    uint32_t headers = le32(f+0x108);
    im.size = le32(f+0x10c);
    im.section_count = le32(f+0x11c);
    uint32_t table = le32(f+0x120);
    im.entry = le32(f+0x128) ^ 0xa8fc57abu;
    if (!im.base || headers < 0x178 || headers > n || headers > im.size ||
        im.size > MAX_IMAGE || (uint64_t)im.base+im.size > 0x100000000ULL ||
        !im.section_count || im.section_count > 4096 || table < im.base ||
        !range(headers, table-im.base, (size_t)im.section_count*SECTION_SIZE))
        return -2;
    im.bytes = calloc(1, im.size);
    if (!im.bytes) return -3;
    memcpy(im.bytes, f, headers);
    int entry_ok = 0;
    for (uint32_t i=0; i<im.section_count; ++i) {
        const uint8_t *s = f+(table-im.base)+(size_t)i*SECTION_SIZE;
        uint32_t flags=le32(s), va=le32(s+4), vs=le32(s+8);
        uint32_t raw=le32(s+12), rs=le32(s+16);
        if (va<im.base || va-im.base<headers || rs>vs ||
            !range(im.size,va-im.base,vs) || !range(n,raw,rs)) goto invalid;
        for (uint32_t j=0;j<i;++j) {
            const uint8_t *prev=f+(table-im.base)+(size_t)j*SECTION_SIZE;
            uint32_t pva=le32(prev+4), pvs=le32(prev+8);
            if (vs && pvs && (uint64_t)va+vs>pva &&
                (uint64_t)pva+pvs>va) goto invalid;
        }
        if (rs) memcpy(im.bytes+(va-im.base),f+raw,rs);
        if ((flags&4u) && im.entry>=va && im.entry-va<vs) entry_ok=1;
    }
    if (!entry_ok) goto invalid;
    *out=im;
    return 0;
invalid:
    mka_xbe_free(&im);
    return -4;
}
