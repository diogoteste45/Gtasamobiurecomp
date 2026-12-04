#!/usr/bin/env python3
"""Apply GTA-only overlay in the pinned local checkout."""
from pathlib import Path
root=Path(__file__).resolve().parents[1]
guest=root/"upstream/runtime/guest"
test=root/"upstream/tests/win32_import_contract.cpp"
def insert(path, anchor, payload):
    s=path.read_text()
    if payload in s: return
    if s.count(anchor)!=1: raise RuntimeError(f"unexpected upstream anchor: {path}")
    path.write_text(s.replace(anchor,payload+anchor))
insert(guest/"hle_win32.cpp","void ExitProcess(X86Context& c, std::uint8_t* b)",(root/"runtime/gtasa_win32.inc").read_text())
defs=guest/"imports.def"
addition=(root/"runtime/gtasa_imports.def").read_text()
s=defs.read_text()
if addition not in s: defs.write_text(s+"\n"+addition)
insert(test,'        } else if(key.ends_with("!getuserdefaultlcid")) {',
'''        } else if(key.ends_with("!getsystemdefaultlcid")) {
            expected=0x409;
        } else if(key.ends_with("!lstrlena")||key.ends_with("!lstrcpya")||key.ends_with("!lstrcata")) {
            expected=0;
''')
insert(test,"    const auto run = [&](const char* name, unsigned argc) {",
'''    auto gta_invoke=[&](const char* name,std::initializer_list<u32> args) {
        ctx.esp=64; cars_store32(b,64,0x12345678); unsigned i=0;
        for(auto v:args) cars_store32(b,68+4*i++,v);
        runtime.exports.at(name)(ctx,b);
        assert(ctx.esp==68+4*args.size()&&ctx.eip_atual==0x12345678);
        return ctx.eax;
    };
    std::memcpy(b+0x11000,"GTA",4);
    std::memcpy(b+0x11020," SA",4);
    assert(gta_invoke("kernel32.dll!lstrlena",{0x11000})==3);
    assert(gta_invoke("kernel32.dll!lstrcpya",{0x11040,0x11000})==0x11040);
    assert(gta_invoke("kernel32.dll!lstrcata",{0x11040,0x11020})==0x11040);
    assert(std::strcmp(reinterpret_cast<char*>(b+0x11040),"GTA SA")==0);
    assert(gta_invoke("kernel32.dll!lstrcpya",{0x11fff,0x11000})==0);
    assert(gta_invoke("kernel32.dll!getsystemdefaultlcid",{})==0x409);
''')
