#include "xbe_image.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static void put32(uint8_t *p, uint32_t n) {
    for (unsigned i=0;i<4;++i) p[i]=(uint8_t)(n>>(8*i));
}
static int self_test(void) {
    uint8_t f[0x204]={0}; MkaXbeImage im={0};
    memcpy(f,"XBEH",4);
    put32(f+0x104,0x10000); put32(f+0x108,0x200);
    put32(f+0x10c,0x1000); put32(f+0x11c,1);
    put32(f+0x120,0x10180); put32(f+0x128,0x10200^0xa8fc57abu);
    put32(f+0x180,4); put32(f+0x184,0x10200); put32(f+0x188,16);
    put32(f+0x18c,0x200); put32(f+0x190,4); f[0x200]=42;
    if(mka_xbe_load(f,sizeof f,&im)) return 1;
    const uint8_t *p=mka_xbe_address(&im,0x10200,16);
    int ok=p && p[0]==42 && p[4]==0 && p[15]==0 &&
      !mka_xbe_address(&im,0x11000,1);
    mka_xbe_free(&im);
    if (!ok) return 2;
    put32(f+0x190,17);
    if(!mka_xbe_load(f,sizeof f,&im)) { mka_xbe_free(&im); return 3; }
    puts("XBE loader synthetic tests passed");
    return 0;
}
int main(int argc,char **argv) {
    if(argc==2 && !strcmp(argv[1],"--self-test")) return self_test();
    if(argc!=2) { fprintf(stderr,"Usage: %s default.xbe|--self-test\n",argv[0]); return 2; }
    FILE *fp=fopen(argv[1],"rb");
    if(!fp) return 3;
    if(fseek(fp,0,SEEK_END)) { fclose(fp); return 3; }
    long n=ftell(fp);
    if(n<=0 || n>128L*1024*1024 || fseek(fp,0,SEEK_SET)) { fclose(fp); return 3; }
    uint8_t *data=malloc((size_t)n);
    if(!data) { fclose(fp); return 3; }
    size_t got=fread(data,1,(size_t)n,fp); fclose(fp);
    MkaXbeImage im={0};
    int rc=got==(size_t)n ? mka_xbe_load(data,got,&im) : -1;
    free(data);
    if(rc) { fprintf(stderr,"XBE load error: %d\n",rc); return 4; }
    printf("Guest image loaded: base=%08x size=%08x entry=%08x sections=%u\n",
        im.base,im.size,im.entry,im.section_count);
    mka_xbe_free(&im);
    return 0;
}
