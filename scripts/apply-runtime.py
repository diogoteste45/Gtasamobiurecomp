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

# Desktop timer queue, cursor confinement, window placement and locale.
insert(header,"    std::unordered_map<u32, void*> hwnds;",'''    std::unordered_map<u32,u32> gta_window_menus;
    std::optional<std::array<std::int32_t,4>> gta_clip;
    std::unordered_set<u32> gta_cursors;
    u32 gta_cursor=0,gta_next_timer=1;
    struct GtaTimer {u32 tid,callback,interval;std::chrono::steady_clock::time_point due;};
    std::map<std::pair<u32,u32>,GtaTimer> gta_timers;
''')
insert(header,"#include <deque>","#include <optional>\n")
insert(cpp,"    rt().window_visible[g]=(style&0x10000000u)!=0;",'''    rt().gta_window_menus[g]=arg(c,b,9);
''')
insert(cpp,"        rt().window_titles.erase(g);rt().window_procs.erase(g);",'''        rt().gta_window_menus.erase(g);
        for(auto i=rt().gta_timers.begin();i!=rt().gta_timers.end();)if(i->first.first==g)i=rt().gta_timers.erase(i);else ++i;
''')
insert(cpp,"    rt().window->destroy(it->second);rt().hwnds.erase(it);",'''    rt().gta_window_menus.erase(hwnd);
    for(auto i=rt().gta_timers.begin();i!=rt().gta_timers.end();)if(i->first.first==hwnd)i=rt().gta_timers.erase(i);else ++i;
''')
replace_once(cpp,'''    ret(c,b,1,2);
}
void GetKeyboardState''','''    if(rt().gta_clip){const auto& r=*rt().gta_clip;
        rt().cursor_pos={static_cast<u32>(std::clamp(static_cast<std::int32_t>(rt().cursor_pos[0]),r[0],r[2]-1)),
            static_cast<u32>(std::clamp(static_cast<std::int32_t>(rt().cursor_pos[1]),r[1],r[3]-1))};}
    ret(c,b,1,2);
}
void GetKeyboardState''')
insert(cpp,"    if(!rt().quit_pending)return ret(c,b,0,5);",'''    if(!rt().quit_pending){
        const auto now=std::chrono::steady_clock::now();
        const auto minmsg=arg(c,b,2),maxmsg=arg(c,b,3),tid=sync_tid(c,b);
        if((!minmsg&&!maxmsg)||(minmsg<=0x113&&maxmsg>=0x113)){
            for(auto& [key,timer]:rt().gta_timers){
                const auto [h,id]=key;
                if(timer.tid!=tid||timer.due>now||(hwnd==0xffffffffu&&h)||(hwnd&&hwnd!=0xffffffffu&&hwnd!=h))continue;
                std::memset(b+out,0,28);cars_store32(b,out,h);cars_store32(b,out+4,0x113);
                cars_store32(b,out+8,id);cars_store32(b,out+12,timer.callback);
                cars_store32(b,out+16,static_cast<u32>(std::chrono::duration_cast<std::chrono::milliseconds>(now-rt().boot_time).count()));
                if(flags&1)timer.due=now+std::chrono::milliseconds(timer.interval);
                return ret(c,b,1,5);
            }
        }
    }
''')
insert(cpp,"    if(!hwnd||msg==0x12)return ret(c,b,0,1);",'''    if(msg==0x113&&cars_load32(b,p+12)){
        if(!rt().guest_callback)throw std::runtime_error("WM_TIMER requires guest callback backend");
        const std::array<u32,4> args{hwnd,msg,cars_load32(b,p+8),cars_load32(b,p+16)};
        rt().guest_callback(c,cars_load32(b,p+12),args);return ret(c,b,0,1);
    }
''')
replace_once(cpp,"case 1:case 2:case 0x82:case 3:case 5:case 0x18:", "case 1:case 2:case 0x82:case 3:case 5:case 0x18:case 0x113:")
insert(cpp,"void ExitProcess(X86Context& c, std::uint8_t* b)",(root/"runtime/gtasa_desktop.inc").read_text())
addition=(root/"runtime/gtasa_desktop.def").read_text()
s=defs.read_text()
if addition not in s: defs.write_text(s+"\n"+addition)
insert(test,"    const auto run = [&](const char* name, unsigned argc) {",(root/"tests/desktop_contract.inc").read_text())
insert(test,"        ctx.esp = 64;\n        ctx.ebx = 0x01020304;",'''        if(gta_key=="kernel32.dll!lstrcmpia"||
           gta_key=="user32.dll!getmenu"||
           gta_key=="user32.dll!getwindowplacement"||
           gta_key=="user32.dll!clipcursor"||
           gta_key=="user32.dll!loadcursora"||
           gta_key=="user32.dll!setcursor"||
           gta_key=="user32.dll!getkeyboardlayout"||
           gta_key=="user32.dll!settimer"||
           gta_key=="user32.dll!killtimer")return;
''')

# Winsock PE32 ABI, including ordinal imports. Real host IPv4 sockets with
# bounded blocking operations; guest never receives native descriptors.
insert(header,"    std::unordered_map<u32, void*> hwnds;",'''    u32 gta_wsa_refs=0,gta_next_socket=0x75000000u;
    std::map<u32,std::shared_ptr<int>> gta_sockets;
    std::map<u32,u32> gta_wsa_errors;
''')
network_includes="#include <sys/socket.h>\n#include <netinet/in.h>\n#include <arpa/inet.h>\n#include <poll.h>\n"
insert(cpp,"#include <deque>",network_includes) if False else None
insert(cpp,"void ExitProcess(X86Context& c, std::uint8_t* b)",(root/"runtime/gtasa_winsock.inc").read_text())
insert(header,"#include <deque>",network_includes)
addition=(root/"runtime/gtasa_winsock.def").read_text()
s=defs.read_text()
if addition not in s: defs.write_text(s+"\n"+addition)
insert(cpp,'    t["dsound.dll!#11"] = &DirectSoundCreate8;','''    t["ws2_32.dll!#3"]=t.at("ws2_32.dll!closesocket");
    t["ws2_32.dll!#4"]=t.at("ws2_32.dll!connect");
    t["ws2_32.dll!#9"]=t.at("ws2_32.dll!htons");
    t["ws2_32.dll!#11"]=t.at("ws2_32.dll!inet_addr");
    t["ws2_32.dll!#16"]=t.at("ws2_32.dll!recv");
    t["ws2_32.dll!#19"]=t.at("ws2_32.dll!send");
    t["ws2_32.dll!#23"]=t.at("ws2_32.dll!socket");
    t["ws2_32.dll!#111"]=t.at("ws2_32.dll!wsagetlasterror");
    t["ws2_32.dll!#115"]=t.at("ws2_32.dll!wsastartup");
    t["ws2_32.dll!#116"]=t.at("ws2_32.dll!wsacleanup");
''')
insert(test,"    const auto run = [&](const char* name, unsigned argc) {",(root/"tests/winsock_contract.inc").read_text())
insert(test,"        ctx.esp = 64;\n        ctx.ebx = 0x01020304;",'''        if(gta_key.rfind("ws2_32.dll!",0)==0)return;
''')

# Locale and guest COM apartment bookkeeping.
insert(header,"    std::unordered_map<u32, void*> hwnds;",'''    std::map<u32,u32> gta_com_sta;
''')
insert(cpp,"void ExitProcess(X86Context& c, std::uint8_t* b)",(root/"runtime/gtasa_locale_com.inc").read_text())
addition=(root/"runtime/gtasa_locale_com.def").read_text()
s=defs.read_text()
if addition not in s: defs.write_text(s+"\n"+addition)
insert(test,"    const auto run = [&](const char* name, unsigned argc) {",(root/"tests/locale_com_contract.inc").read_text())
insert(test,"        ctx.esp = 64;\n        ctx.ebx = 0x01020304;",'''        if(gta_key=="kernel32.dll!getdateformata"||
           gta_key=="kernel32.dll!gettimeformata"||
           gta_key=="kernel32.dll!fatalappexita"||
           gta_key=="ole32.dll!coinitialize"||
           gta_key=="ole32.dll!couninitialize")return;
''')

# Native Vorbisfile bridge, enabled only when the matching host/NDK library is linked.
insert(header,"    std::unordered_map<u32, void*> hwnds;",'''    std::map<u32,std::shared_ptr<void>> gta_vorbis;
''')
insert(cpp,"#include <optional>",'''#if defined(CARS_GTA_VORBIS)
#include <vorbis/vorbisfile.h>
#include <exception>
#endif
''')
insert(cpp,"void ExitProcess(X86Context& c, std::uint8_t* b)",(root/"runtime/gtasa_vorbis.inc").read_text())
addition=(root/"runtime/gtasa_vorbis.def").read_text()
s=defs.read_text()
if addition not in s: defs.write_text(s+"\n"+addition)
insert(test,"    const auto run = [&](const char* name, unsigned argc) {",(root/"tests/vorbis_contract.inc").read_text())
insert(test,"        ctx.esp = 64;\n        ctx.ebx = 0x01020304;",'''        if(gta_key.rfind("vorbisfile.dll!",0)==0)return;
''')
# Optional NDK integration: point at an ABI-matched installation of Xiph libraries.
for relative,target in [("android/native/CMakeLists.txt","cars_android"),("android/native/software/CMakeLists.txt","cars_software")]:
    cmake=root/"upstream"/relative
    marker="cars_enable_softfloat("+target+")"
    addition=marker+"""
if(CARS_GTA_VORBIS_ROOT)
    set(GTA_VORBIS_INCLUDE "${CARS_GTA_VORBIS_ROOT}/include")
    if(NOT EXISTS "${GTA_VORBIS_INCLUDE}/vorbis/vorbisfile.h" OR NOT EXISTS "${GTA_VORBIS_INCLUDE}/ogg/ogg.h")
        message(FATAL_ERROR "GTA ARM64 audio SDK headers missing: ${GTA_VORBIS_INCLUDE}")
    endif()
    foreach(lib vorbisfile vorbis ogg)
        set(GTA_AUDIO_ARCHIVE "${CARS_GTA_VORBIS_ROOT}/lib/lib${lib}.a")
        if(NOT EXISTS "${GTA_AUDIO_ARCHIVE}")
            message(FATAL_ERROR "GTA ARM64 audio SDK archive missing: ${GTA_AUDIO_ARCHIVE}")
        endif()
        target_link_libraries(TARGET_NAME PRIVATE "${GTA_AUDIO_ARCHIVE}")
    endforeach()
    target_include_directories(TARGET_NAME PRIVATE "${GTA_VORBIS_INCLUDE}")
    target_compile_definitions(TARGET_NAME PRIVATE CARS_GTA_VORBIS=1)
endif()
""".replace("TARGET_NAME",target)
    replace_once(cmake,marker,addition)

# Final import inventory. Unsupported backends report errors rather than fake success.
insert(header,"    std::unordered_map<u32, void*> hwnds;",'''    bool gta_ignore_ctrl_c=false;
    std::vector<u32> gta_console_handlers;
    struct GtaDialog {bool ended=false;u32 result=0;std::map<u32,u32> controls;};
    std::map<u32,GtaDialog> gta_dialogs;
    std::function<u32(X86Context&,u32,u32,u32,u32,u32)> gta_dialog_backend;
    struct GtaGdiObject {bool stock=false,selected=false;};
    std::map<u32,GtaGdiObject> gta_gdi_objects;
    std::unordered_set<u32> gta_di_uninitialized;
''')
insert(cpp,"u32 di_make(unsigned kind);","void gta_di_initialize(X86Context&,std::uint8_t*);\n")
replace_once(cpp,"else{h[3]=di_create_device;h[4]=di_enum_devices;h[5]=di_status;}", "else{h[3]=di_create_device;h[4]=di_enum_devices;h[5]=di_status;h[7]=gta_di_initialize;}")
insert(cpp,"    if(!n){cars_store32(b,g,0);rt().input_objects.erase(g);}",'''    if(!n)rt().gta_di_uninitialized.erase(g);
''')
for anchor in ["void di_create_device(X86Context& c,std::uint8_t* b){","void di_enum_devices(X86Context& c,std::uint8_t* b){","void di_status(X86Context& c,std::uint8_t* b){"]:
    argc=4 if "create_device" in anchor else 5 if "enum_devices" in anchor else 2
    replace_once(cpp,anchor,anchor+"\n    if(rt().gta_di_uninitialized.contains(arg(c,b,0)))return ret(c,b,0x80070015u,"+str(argc)+");")
insert(cpp,"void ExitProcess(X86Context& c, std::uint8_t* b)",(root/"runtime/gtasa_final.inc").read_text())
addition=(root/"runtime/gtasa_final.def").read_text()
s=defs.read_text()
if addition not in s: defs.write_text(s+"\n"+addition)
insert(cpp,'    t["dsound.dll!#11"] = &DirectSoundCreate8;', '    t["eax.dll!#6"] = &gta_eax_ordinal6;\n')
insert(test,"    const auto run = [&](const char* name, unsigned argc) {",(root/"tests/final_contract.inc").read_text())
insert(test,"        ctx.esp = 64;\n        ctx.ebx = 0x01020304;",'''        if(gta_key=="kernel32.dll!terminatethread"||
           gta_key=="kernel32.dll!setconsolectrlhandler"||
           gta_key=="user32.dll!dialogboxparama"||
           gta_key=="user32.dll!enddialog"||
           gta_key=="user32.dll!getdlgitem"||
           gta_key=="gdi32.dll!deleteobject"||
           gta_key=="ole32.dll!cocreateinstance"||
           gta_key=="ddraw.dll!directdrawcreateex"||gta_key.rfind("eax.dll!",0)==0)return;
''')
