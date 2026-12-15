#include "vk_shader.h"
#include "core/log.h"
#include <cstdarg>
#include <cstdio>
#include <vector>
namespace logx {
void Write(Level, const char* fmt, ...) {
    va_list ap; va_start(ap, fmt); vfprintf(stderr, fmt, ap); va_end(ap);
    fputc('\n', stderr);
}
}
int main() {
    vkshader::Init({});
    std::vector<uint32_t> words;
    if (!vkshader::Compile("float4 main() : SV_Target { return float4(1,0,0,1); }",
          "main", vkshader::Stage::Pixel, 0x4d4b4101ULL, words)) return 1;
    if (words.size() < 5 || words[0] != 0x07230203u) return 2;
    printf("Upstream HLSL shader compiled: %zu SPIR-V words\n",words.size());
    return 0;
}
