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

# Streaming/window extension. Every replacement is anchored and idempotent.
def replace_once(path, before, after):
    s=path.read_text()
    if after in s: return
    if s.count(before)!=1: raise RuntimeError(f"unexpected upstream anchor: {path}: {before}")
    path.write_text(s.replace(before,after))
cpp=guest/"hle_win32.cpp"
header=guest/"hle.hpp"
replace_once(header,"        bool event=false,manual=false,signaled=false;", "        bool event=false,manual=false,signaled=false;\n        bool semaphore=false;u32 sem_count=0,sem_limit=0;")
replace_once(cpp,"if(obj&&obj->event!=event)", "if(obj&&(obj->semaphore||obj->event!=event))")
replace_once(cpp,"if(it==rt().sync_handles.end()||it->second->event)return file_fail(c,b,6,1);", "if(it==rt().sync_handles.end()||it->second->event||it->second->semaphore)return file_fail(c,b,6,1);")
replace_once(cpp,"void wait_objects(X86Context& c,std::uint8_t* b,bool multiple){\n    const unsigned argc=multiple?4:2;", "void wait_objects(X86Context& c,std::uint8_t* b,bool multiple,unsigned override_argc=0){\n    const unsigned argc=override_argc?override_argc:(multiple?4:2);")
replace_once(cpp,"const auto timeout=arg(c,b,argc-1);", "const auto timeout=arg(c,b,multiple?3:1);")
replace_once(cpp,"return o->event?o->signaled:!o->depth||o->owner==tid;", "return o->semaphore?o->sem_count!=0:(o->event?o->signaled:!o->depth||o->owner==tid);")
replace_once(cpp,"if(o->event){if(!o->manual)o->signaled=false;}else{o->owner=tid;++o->depth;}", "if(o->semaphore){--o->sem_count;}else if(o->event){if(!o->manual)o->signaled=false;}else{o->owner=tid;++o->depth;}")
insert(cpp,"void ExitProcess(X86Context& c, std::uint8_t* b)",(root/"runtime/gtasa_streaming.inc").read_text())
addition=(root/"runtime/gtasa_streaming.def").read_text()
s=defs.read_text()
if addition not in s: defs.write_text(s+"\n"+addition)
insert(test,"    const auto run = [&](const char* name, unsigned argc) {",(root/"tests/streaming_contract.inc").read_text())
# The explicit positive/negative tests above exercise these handlers, not the generic zero-argument fixture.
insert(test,"        ctx.esp = 64;\n        ctx.ebx = 0x01020304;",'''        const auto gta_key=lower(name);
        if(gta_key=="kernel32.dll!createsemaphorea"||\n           gta_key=="kernel32.dll!releasesemaphore"||\n           gta_key=="kernel32.dll!waitforsingleobjectex"||\n           gta_key=="kernel32.dll!getthreadpriority"||\n           gta_key=="kernel32.dll!getlogicaldrivestringsa"||\n           gta_key=="user32.dll!getwindowrect"||\n           gta_key=="user32.dll!setwindowtexta"||\n           gta_key=="user32.dll!getkeystate"||\n           gta_key=="user32.dll!registerclassa"||\n           gta_key=="user32.dll!sendmessagea")return;
''')

# Configuration, storage, window metadata and multimedia timing.
insert(header,"    std::unordered_map<u32, void*> hwnds;",'''    std::unordered_set<u32> gta_local_blocks;
    u32 gta_error_mode=0;
    std::map<u32,u32> gta_timer_periods;
    struct GtaWindowInfo {std::string class_name;u32 style,exstyle,instance,userdata;};
    std::unordered_map<u32,GtaWindowInfo> gta_window_info;
''')
insert(cpp,"    rt().window_visible[g]=(style&0x10000000u)!=0;",'''    rt().gta_window_info[g]={key,style,arg(c,b,0),arg(c,b,10),0};
''')
insert(cpp,"        rt().window_titles.erase(g);rt().window_procs.erase(g);",'''        rt().gta_window_info.erase(g);
''')
insert(cpp,"    rt().window->destroy(it->second);rt().hwnds.erase(it);",'''    rt().gta_window_info.erase(hwnd);
''')
insert(cpp,"void ExitProcess(X86Context& c, std::uint8_t* b)",(root/"runtime/gtasa_platform.inc").read_text())
addition=(root/"runtime/gtasa_platform.def").read_text()
s=defs.read_text()
if addition not in s: defs.write_text(s+"\n"+addition)
insert(test,"    const auto run = [&](const char* name, unsigned argc) {",(root/"tests/platform_contract.inc").read_text())
insert(test,"        ctx.esp = 64;\n        ctx.ebx = 0x01020304;",'''        if(gta_key=="kernel32.dll!localalloc"||
           gta_key=="kernel32.dll!localfree"||
           gta_key=="kernel32.dll!getdiskfreespacea"||
           gta_key=="kernel32.dll!seterrormode"||
           gta_key=="advapi32.dll!regcreatekeyexa"||
           gta_key=="user32.dll!adjustwindowrect"||
           gta_key=="user32.dll!getwindowlonga"||
           gta_key=="user32.dll!setwindowlonga"||
           gta_key=="user32.dll!findwindowa"||
           gta_key=="winmm.dll!timegetdevcaps"||
           gta_key=="winmm.dll!timebeginperiod"||
           gta_key=="winmm.dll!timeendperiod")return;
''')

# Resource directory and virtual input focus.
insert(header,"    std::unordered_map<u32, void*> hwnds;",'''    std::map<u32,std::pair<u32,u32>> gta_resources;
    std::unordered_set<u32> gta_loaded_resources;
    u32 gta_capture=0,gta_focus=0,gta_foreground=0;
''')
insert(cpp,"    rt().window->destroy(it->second);rt().hwnds.erase(it);",'''    if(rt().gta_capture==hwnd)rt().gta_capture=0;
    if(rt().gta_focus==hwnd)rt().gta_focus=0;
    if(rt().gta_foreground==hwnd)rt().gta_foreground=0;
''')
insert(cpp,"void ExitProcess(X86Context& c, std::uint8_t* b)",(root/"runtime/gtasa_resources.inc").read_text())
addition=(root/"runtime/gtasa_resources.def").read_text()
s=defs.read_text()
if addition not in s: defs.write_text(s+"\n"+addition)
insert(test,"    const auto run = [&](const char* name, unsigned argc) {",(root/"tests/resources_contract.inc").read_text())
insert(test,"        ctx.esp = 64;\n        ctx.ebx = 0x01020304;",'''        if(gta_key=="kernel32.dll!findresourcea"||
           gta_key=="kernel32.dll!findresourcew"||
           gta_key=="kernel32.dll!loadresource"||
           gta_key=="kernel32.dll!lockresource"||
           gta_key=="kernel32.dll!sizeofresource"||
           gta_key=="user32.dll!setcapture"||
           gta_key=="user32.dll!releasecapture"||
           gta_key=="user32.dll!setfocus"||
           gta_key=="user32.dll!setforegroundwindow")return;
''')
