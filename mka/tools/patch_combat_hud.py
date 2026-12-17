#!/usr/bin/env python3
"""Opt-in combat HUD prototype for the pinned Android host. Requires Pillow.
Use a local copy of the approved 1846x852 HUD concept.
Infer mode from successful asset opens. The initial layout is classic.
This is a heuristic, not an authoritative round-state signal. The editor can preview the custom layout. Only five button
sprites are extracted; no background, character models or health bars.
Do not apply to a later native tree without reviewing the integration.
"""
import argparse
from pathlib import Path
from PIL import Image, ImageDraw

def replace(s, old, new):
    if s.count(old) != 1:
        raise ValueError("Unexpected host source: " + old[:90])
    return s.replace(old, new, 1)

# coordinates in the approved reference, normalized by its displayed size
CROPS = [(1470,680,106), (1627,520,106), (1322,520,105),
         (1470,365,104), (1470,49,46)]
SIZE = 128

def make_header(ref):
    im = Image.open(ref).convert("RGBA")
    if abs(im.width/im.height - 1802/832) > .025:
        raise ValueError("Use the approved wide HUD reference, without cropping")
    pixels = []
    for x,y,r in CROPS:
        box = (round((x-r)*im.width/1802), round((y-r)*im.height/832),
               round((x+r)*im.width/1802), round((y+r)*im.height/832))
        sprite = im.crop(box).resize((SIZE,SIZE),Image.Resampling.LANCZOS)
        mask = Image.new("L",(SIZE*4,SIZE*4))
        ImageDraw.Draw(mask).ellipse((1,1,SIZE*4-2,SIZE*4-2),fill=255)
        sprite.putalpha(mask.resize((SIZE,SIZE),Image.Resampling.LANCZOS))
        pixels.append(sprite.tobytes())
    data = ",\n".join("{"+",".join(map(str,b))+"}" for b in pixels)
    return """#pragma once
#include <imgui.h>
#include <cstring>
namespace mka_hud {
inline constexpr int size = 128;
inline const unsigned char pixels[5][size*size*4] = {
""" + data + """
};
inline int slots[5] = {-1,-1,-1,-1,-1};
inline void Init() {
    auto* atlas=ImGui::GetIO().Fonts;
    for (int i=0;i<5;++i) slots[i]=atlas->AddCustomRectRegular(size,size);
    unsigned char* dst=nullptr; int w=0,h=0;
    atlas->GetTexDataAsRGBA32(&dst,&w,&h);
    for (int i=0;i<5;++i) {
        const auto* rect=atlas->GetCustomRectByIndex(slots[i]);
        if (!dst || !rect || !rect->IsPacked()) continue;
        for (int y=0;y<size;++y)
            std::memcpy(dst+4*((rect->Y+y)*w+rect->X),pixels[i]+y*size*4,size*4);
    }
}
inline bool Sprite(ImDrawList* dl,int i,ImVec2 c,float r,ImU32 tint) {
    auto* atlas=ImGui::GetIO().Fonts;
    if (i<0 || i>=5 || slots[i]<0 || !atlas->TexID) return false;
    const auto* rect=atlas->GetCustomRectByIndex(slots[i]);
    if (!rect || !rect->IsPacked()) return false;
    ImVec2 a,b; atlas->CalcCustomRectUV(rect,&a,&b);
    dl->AddImage(atlas->TexID,ImVec2(c.x-r,c.y-r),ImVec2(c.x+r,c.y+r),a,b,tint);
    return true;
}
}
"""

LAYOUT = """constexpr Layout kMkaCombat = {{
    {0.82f,0.83f,0.105f}, {0.91f,0.63f,0.105f}, {0.73f,0.63f,0.105f}, {0.82f,0.43f,0.105f},
    {0.945f,0.06f,0.035f}, {0.055f,0.06f,0.035f},
    {0.055f,0.19f,0.035f}, {0.945f,0.19f,0.035f},
    {0.88f,0.055f,0.032f}, {0.435f,0.92f,0.035f,true}, {0.50f,0.055f,0.043f},
    {0.115f,0.36f,0.05f,true}, {0.115f,0.58f,0.05f,true}, {0.065f,0.47f,0.05f,true}, {0.165f,0.47f,0.05f,true},
    {0.74f,0.32f,0.045f,true},
    {0.66f,0.30f,0.05f,true}, {0.66f,0.47f,0.05f,true}, {0.66f,0.64f,0.05f,true}, {0.73f,0.20f,0.05f,true},
    {0.13f,0.76f,0.145f}, {0.74f,0.78f,0.12f,true},
}};
"""
HELPERS = """
// Visual animation only: guest input continues to update immediately.
float MkaEase(float current, float goal) {
    float dt=std::clamp(ImGui::GetIO().DeltaTime,0.0f,0.1f);
    return goal+(current-goal)*std::exp(-20.0f*dt);
}
void MkaRing(ImDrawList* dl,ImVec2 c,float r,bool on) {
    dl->AddCircleFilled(c,r,Fade(52,6,3,225),48);
    dl->AddCircleFilled(c,r*.86f,Fade(25,5,4,225),48);
    dl->AddCircle(c,r*.96f,Fade(255,190,90,255),48,r*.055f);
    dl->AddCircle(c,r*.88f,Fade(255,48,12,on?255:170),48,r*.025f);
}
bool MkaCombatPreset() { return UseCustomCombatHud(); }
"""
STICK = """
    if (MkaCombatPreset()) {
        if (stick!=kStick) return;
        float r=Radius(stick);
        ImVec2 c(g_layout[stick].x*Width(),g_layout[stick].y*Height());
        for (const Finger& f:g_fingers)
            if (f.role==Role::Stick && !g_editing) c=ImVec2(f.x0,f.y0);
        static float sx=0,sy=0;
        sx=MkaEase(sx,g_stick_x); sy=MkaEase(sy,g_stick_y);
        ImVec2 knob(c.x+sx*r*.57f,c.y-sy*r*.57f);
        MkaRing(dl,c,r,false);
        MkaRing(dl,knob,r*.34f,false);
        mka_hud::Sprite(dl,4,knob,r*.30f,Fade(255,255,255,255));
        return;
    }
"""
CONTROL = """
    if (MkaCombatPreset()) {
        static float anim[kButtonCount]={};
        anim[i]=MkaEase(anim[i],on?1.0f:0.0f);
        float scale=1.0f-.12f*anim[i];
        hh*=scale; hw*=scale;
        ImVec2 c(cx,cy);
        if (i<4 || i==10) {
            int sprite=i==10?4:int(i);
            int bright=255-int(anim[i]*48.0f);
            if (!mka_hud::Sprite(dl,sprite,c,hh,Fade(bright,bright,bright,255)))
                MkaRing(dl,c,hh,on);
            if (anim[i]>.02f) dl->AddCircle(c,hh,Fade(255,215,100,int(anim[i]*200)),48,hh*.04f);
            // Small visual-only prompt above the four action buttons.
            // Face-button order is A, B, X, Y; never alter their hit boxes.
            if (i<4) {
                const char* face[]={"A","B","X","Y"};
                const int rgb[4][3]={{98,206,95},{237,92,82},{94,163,235},{249,205,70}};
                const float r=hh*.255f;
                const ImVec2 badge(cx,cy-hh-r*.70f);
                dl->AddCircleFilled(badge,r,Fade(22,19,17,245),32);
                dl->AddCircle(badge,r,Fade(rgb[i][0],rgb[i][1],rgb[i][2],255),32,std::max(1.0f,r*.14f));
                CentredText(dl,badge,r*1.25f,Fade(255,245,230,255),face[i]);
            }
        } else if (i==8) {
            MkaRing(dl,c,hh,on);
            for (float x : {-0.18f,0.18f}) {
                dl->AddRectFilled(ImVec2(cx+(x-.07f)*hh,cy-hh*.37f),
                                  ImVec2(cx+(x+.07f)*hh,cy+hh*.37f),
                                  Fade(255,237,196,255),hh*.035f);
            }
        } else if (i>=4 && i<=7) {
            // Host order: Black (RB), White (LB), LT, RT. Keep input indices unchanged.
            const char* labels[]={"RB","LB","LT","RT"};
            ImVec2 a(cx-hw,cy-hh),b(cx+hw,cy+hh);
            dl->AddRectFilled(a,b,Fade(40,6,4,240),hh);
            dl->AddRect(a,b,Fade(255,190,85,255),hh,0,std::max(1.0f,hh*.09f));
            dl->AddRect(ImVec2(a.x+hh*.10f,a.y+hh*.10f),
                        ImVec2(b.x-hh*.10f,b.y-hh*.10f),
                        Fade(255,70,16,on?255:160),hh*.85f,0,hh*.04f);
            CentredText(dl,c,hh*1.06f,Fade(255,237,196,255),labels[i-4]);
        }
        return;
    }
"""
CONTEXT_HEADER = r"""#pragma once
#include <atomic>
#include <string_view>
namespace touch::scene {
enum class Mode { Menu, Preparing, Combat, Motor };
inline std::atomic<Mode> requested{Mode::Menu};
inline bool Begins(std::string_view name, std::string_view prefix) {
    return name.substr(0, prefix.size()) == prefix;
}
inline Mode Next(Mode prior, std::string_view path) {
    const auto slash = path.find_last_of("/\\");
    if (slash != std::string_view::npos) path.remove_prefix(slash + 1);
    if (path.empty() || path.size() > 128) return prior;
    char lower[128];
    for (std::size_t i=0; i<path.size(); ++i) {
        const char c=path[i];
        lower[i]=(c>='A' && c<='Z') ? char(c-'A'+'a') : c;
    }
    const std::string_view name(lower,path.size());
    if (name=="pselart.ssf" || name=="attract.ssf" || name=="ladder.ssf" ||
        name=="shell_music.mbx" || name=="shell.mbx" || name=="titlew.sfd" ||
        name=="openingw.sfd" || name=="music_one_player_path.mbx") return Mode::Menu;
    if (Begins(name,"kart_track_") || name=="motor_engines.mbx") return Mode::Motor;
    if (Begins(name,"fighter_") && name.size()>12 && name.substr(name.size()-4)==".mbx")
        return prior==Mode::Combat ? prior : Mode::Preparing;
    if (prior==Mode::Preparing && Begins(name,"bg_") && name.size()>7 &&
        name.substr(name.size()-4)==".mbx") return Mode::Combat;
    return prior;
}
inline void Opened(std::string_view path) {
    auto previous=requested.load();
    for (;;) {
        const auto next=Next(previous,path);
        if (next==previous || requested.compare_exchange_weak(previous,next)) return;
    }
}
}
namespace touch {
namespace control_context {
// The application, not the HUD, owns the real screen state.
constexpr bool UseCustom(bool selected, bool match, bool menu, bool editor) noexcept {
    return selected && (editor || (match && !menu));
}
}
// Call on an actual match start/end or scene transition. False is the default.
// Never infer a match merely from a visible HUD or a running engine.
void SetMatchControlsActive(bool active);
}
"""

CONTEXT_STATE = """
// Both rendering and touch hit testing must use the same effective layout.
scene::Mode g_scene = scene::Mode::Menu; // protected by g_lock
constexpr Layout MotorLayout() {
    Layout l=kStandard;
    l[6]={.65f,.84f,.065f}; // LT
    l[7]={.875f,.84f,.065f}; // RT
    l[kStick]={.16f,.78f,.13f};
    l[kRStick].hidden=true;
    for (size_t i=11;i<=15;i++) l[i].hidden=true;
    return l;
}
constexpr Layout kMotorLayout=MotorLayout();
bool MotorControls() { return g_scene==scene::Mode::Motor && !g_editing && !app::MenuOpen(); }
bool UseCustomCombatHud() {
    return control_context::UseCustom(g_preset == 0, g_scene==scene::Mode::Combat,
                                      input::g_menu || app::MenuOpen(), g_editing);
}
const Layout& VisibleLayout() {
    if (MotorControls()) return kMotorLayout;
    return g_preset == 0 && !UseCustomCombatHud() ? kStandard : g_layout;
}
bool VisibleFixedSticks() {
    if (MotorControls()) return true;
    return g_preset == 0 && !UseCustomCombatHud() ? false : g_fixed_sticks;
}
"""

CONTEXT_SWITCH = """
void SetMatchControlsActive(bool active) {
    std::lock_guard lock(g_lock);
    scene::requested.store(active ? scene::Mode::Combat : scene::Mode::Menu);
}
// Apply on the UI thread, outside file IO locks. Only clear fingers on an actual change.
void SyncHudScene() {
    std::lock_guard lock(g_lock);
    if (g_editing) return;
    auto next=scene::requested.load();
    if (next==scene::Mode::Preparing) next=scene::Mode::Menu;
    if (g_scene==next) return;
    g_scene=next;
    // Cancel old touches rather than transferring a held button to a new layout.
    g_fingers.clear();
    g_cursor_down = false;
    g_cursor_tap_until = 0;
    g_back_until = 0;
    Recount();
}
"""

def gate_context(s):
    s = replace(s, '#include "mka_hud_sprites.h"',
                '#include "mka_hud_sprites.h"\n#include "touch_control_context.h"')
    s = replace(s, 'int g_selected = -1;', 'int g_selected = -1;\n'+CONTEXT_STATE)
    s = replace(s, 'bool OnEvent(const SDL_Event& e) {', CONTEXT_SWITCH+'\nbool OnEvent(const SDL_Event& e) {')
    s = replace(s, 'if (g_preset==0 && (i==9 || i>=11)) return false;',
                'if (UseCustomCombatHud() && (i==9 || i>=11)) return false;')
    s = replace(s, 'void Pump() {\n    gyro::Pump();', 'void Pump() {\n    SyncHudScene();\n    gyro::Pump();')
    s = replace(s, 'if (b.caption) {  // its move', 'if (b.caption && g_scene==scene::Mode::Combat) {  // its move')
    # Change runtime reads only; editing, storing and restoring the user's layout
    # continue to reference g_layout. Classic fallback is never written to disk.
    replacements = [
        ('if (g_layout[i].hidden) return false;', 'if (VisibleLayout()[i].hidden) return false;'),
        ('cx = g_layout[i].x * Width();', 'cx = VisibleLayout()[i].x * Width();'),
        ('cy = g_layout[i].y * Height();', 'cy = VisibleLayout()[i].y * Height();'),
        ('return g_layout[i].r * g_scale * Height();', 'return VisibleLayout()[i].r * g_scale * Height();'),
        ('cx = g_layout[kStick].x * w', 'cx = VisibleLayout()[kStick].x * w'),
        ('if (g_layout[kStick].x <= 0.5f)', 'if (VisibleLayout()[kStick].x <= 0.5f)'),
        ('if (g_layout[s].hidden) continue;', 'if (VisibleLayout()[s].hidden) continue;'),
        ('float cx = g_layout[s].x * Width(), cy = g_layout[s].y * Height(), r = Radius(s) * kFixedReach;',
         'float cx = VisibleLayout()[s].x * Width(), cy = VisibleLayout()[s].y * Height(), r = Radius(s) * kFixedReach;'),
        ('} else if (g_fixed_sticks) {', '} else if (VisibleFixedSticks()) {'),
        ('f.x0 = g_layout[s].x * Width();', 'f.x0 = VisibleLayout()[s].x * Width();'),
        ('f.y0 = g_layout[s].y * Height();', 'f.y0 = VisibleLayout()[s].y * Height();'),
        ('f.role = g_layout[kRStick].hidden ? Role::None : Role::Look;',
         'f.role = VisibleLayout()[kRStick].hidden ? Role::None : Role::Look;'),
        ('bool hidden = g_layout[stick].hidden;', 'bool hidden = VisibleLayout()[stick].hidden;'),
        ('ImVec2 at(g_layout[stick].x * Width(), g_layout[stick].y * Height());',
         'ImVec2 at(VisibleLayout()[stick].x * Width(), VisibleLayout()[stick].y * Height());'),
        ('bool hidden = g_layout[i].hidden;', 'bool hidden = VisibleLayout()[i].hidden;'),
    ]
    for old, new in replacements:
        s = replace(s, old, new)
    return s

def apply(root, reference):
    touch=root/"native/touch.cpp"; main=root/"native/main.cpp"
    s=touch.read_text(); m=main.read_text()
    s=replace(s,"#include <imgui.h>",'#include <imgui.h>\n#include "mka_hud_sprites.h"')
    m=replace(m,"#include <imgui.h>",'#include <imgui.h>\n#include "mka_hud_sprites.h"')
    m=replace(m,'io.BackendPlatformName = "android_sdl3";','io.BackendPlatformName = "android_sdl3";\n    mka_hud::Init();')
    s=replace(s,'constexpr Preset kPresets[] = {{"default", "STANDARD", &kStandard},',
        LAYOUT+'constexpr Preset kPresets[] = {{"mka_combat", "MKA COMBAT", &kMkaCombat},\n'
        '                               {"default", "STANDARD", &kStandard},')
    s=replace(s,"Layout g_layout = kStandard;","Layout g_layout = kMkaCombat;")
    s=replace(s,"Layout g_before = kStandard;","Layout g_before = kMkaCombat;")
    s=replace(s,"bool g_fixed_sticks = false;","bool g_fixed_sticks = true;")
    s=replace(s,'t["preset"].value_or(std::string("default"))','t["preset"].value_or(std::string("mka_combat"))')
    s=replace(s,'t["stick_mode"].value_or(std::string("floating"))','t["stick_mode"].value_or(std::string(g_preset==0?"fixed":"floating"))')
    # Restrict both rendering and hit testing; legacy presets and guest indices remain unchanged.
    s=replace(s,"bool ButtonShown(size_t i) {\n    const Button& b = kButtons[i];",
        "bool ButtonShown(size_t i) {\n    const Button& b = kButtons[i];\n"
        "    if (g_preset==0 && (i==9 || i>=11)) return false;")
    s=replace(s,"void DrawStick(ImDrawList* dl, float th, size_t stick) {",
        HELPERS+"\nvoid DrawStick(ImDrawList* dl, float th, size_t stick) {"+STICK)
    s=replace(s,"    if (on) hw *= 0.9f, hh *= 0.9f;  // pressed in",
        CONTROL+"\n    if (on) hw *= 0.9f, hh *= 0.9f;  // pressed in")
    # Migrate legacy v3 custom layouts by displayed shoulder identity; classic
    # presets retain their own coordinates. No change to the pad's input bits.
    s=replace(s,"constexpr int64_t kLayoutVersion = 3;","constexpr int64_t kLayoutVersion = 5;")
    s=replace(s,'if (t["version"].value_or(int64_t(1)) < kLayoutVersion) return;',
        'const auto saved_version = t["version"].value_or(int64_t(1));\n        if (saved_version < 3) return;')
    s=replace(s,'            pl.hidden = (*p)["hidden"].value_or(false) && Hideable(int(i));\n        }',
        '''            pl.hidden = (*p)["hidden"].value_or(false) && Hideable(int(i));
        }
        if (saved_version == 3 && g_preset == 0) {
            if (t["controls"]["black"].as_table() && t["controls"]["white"].as_table() &&
                t["controls"]["lt"].as_table() && t["controls"]["rt"].as_table()) {
                const Layout prior = g_layout;
                g_layout[4] = prior[6]; // RB
                g_layout[5] = prior[4]; // LB
                g_layout[6] = prior[5]; // LT
            } else {
                for (size_t i=4; i<=7; ++i) g_layout[i]=kMkaCombat[i];
            }
        }
        if (saved_version < 5 && g_preset == 0) {
            // Move the settings control (not the joystick emblem) to top centre.
            g_layout[10].x = kMkaCombat[10].x;
            g_layout[10].y = kMkaCombat[10].y;
        }''')
    s=gate_context(s)
    files=root/"sdk/runtime/kernel/files.cpp"
    source=files.read_text()
    anchor='    LOG_FIRST(400, "open %s", name.c_str());'
    if source.count(anchor)!=2:
        raise ValueError("Expected both disc and folder successful-open paths")
    source='#include "../../../native/touch_control_context.h"\n'+source.replace(
        anchor,'    ::touch::scene::Opened(name);\n'+anchor)
    # Generate before writing any source files.
    h=make_header(reference)
    (root/"native/mka_hud_sprites.h").write_text(h)
    (root/"native/touch_control_context.h").write_text(CONTEXT_HEADER)
    touch.write_text(s); main.write_text(m); files.write_text(source)
    print("Context-gated HUD source patched. Asset-based detection enabled for disc and folder. Default: classic.")

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("root",type=Path)
    p.add_argument("reference",type=Path)
    a=p.parse_args()
    apply(a.root,a.reference)


