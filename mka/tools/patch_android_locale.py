#!/usr/bin/env python3
"""Use Android's preferred locale for the host settings UI, not game assets."""
from pathlib import Path
import argparse
import re

PT = {
"RECOMP SETTINGS":"Configurações", "MOUSE AND KEYBOARD":"Mouse e teclado",
"GENERAL":"Geral", "DISPLAY":"Tela", "GRAPHICS":"Gráficos", "PAGE":"Página",
"RESTORE DEFAULTS":"Restaurar padrões", "PRESS A KEY":"Pressione uma tecla",
"UNBOUND":"Não atribuído", "TOUCH":"Toque", "TOUCH SENSITIVITY":"Sensibilidade do toque",
"DRAG TO MOVE, PINCH OR - + TO RESIZE":"Arraste para mover, use pinça ou - + para redimensionar",
"QUALITY":"Qualidade", "PERFORMANCE":"Desempenho", "TOUCH CONTROLS":"Controles de toque",
"MOTION CONTROLS":"Controles de movimento", "UPDATES":"Atualizações", "GAME":"Jogo",
"MONITOR":"Monitor", "DISPLAY MODE":"Modo de tela", "RESOLUTION":"Resolução",
"RENDER RESOLUTION":"Resolução de renderização", "FIELD OF VIEW":"Campo de visão",
"VERTICAL SYNC":"Sincronização vertical", "FMV SCALE":"Escala dos vídeos", "FILL":"Preencher",
"HDR OUTPUT":"Saída HDR", "MAX FRAME RATE":"Taxa máxima de quadros", "FOG":"Névoa",
"BLOOM":"Brilho", "ULTRAWIDE":"Tela ultralarga", "FRAME SKIP":"Salto de quadros",
"FPS COUNTER POSITION":"Posição do contador de FPS", "SHOW CPU / GPU USAGE":"Mostrar uso da CPU / GPU",
"SHOW TEMPERATURES":"Mostrar temperaturas", "TOP CENTER":"Topo central", "TOP LEFT":"Topo esquerdo",
"TOP RIGHT":"Topo direito", "BOTTOM LEFT":"Canto inferior esquerdo", "BOTTOM CENTER":"Centro inferior",
"BOTTOM RIGHT":"Canto inferior direito", "FPS COUNTER":"Contador de FPS",
"ANISOTROPIC FILTERING":"Filtro anisotrópico", "ASPECT RATIO":"Proporção da tela",
"ANTI-ALIASING":"Suavização de serrilhado", "SCREEN FILTER":"Filtro da tela",
"LANGUAGE":"Idioma", "GAME LANGUAGE":"Idioma do jogo", "AUDIO OUTPUT":"Saída de áudio",
"CONTROLS LAYOUT":"Layout dos controles", "CONTROLS OPACITY":"Opacidade dos controles",
"STICK MODE":"Modo do analógico", "FLOATING":"Flutuante", "FIXED":"Fixo",
"CONTROLS SIZE":"Tamanho dos controles", "EDIT CONTROLS POSITION":"Editar posição dos controles",
"GYROSCOPE":"Giroscópio", "GYRO SENSITIVITY":"Sensibilidade do giroscópio",
"CHEATS":"Truques", "CREDITS":"Créditos", "ANDROID PORT":"Porta Android",
"RECOMPILER AND RUNTIME":"Recompilador e ambiente de execução", "LIBRARIES":"Bibliotecas",
"XBOX REFERENCES":"Referências Xbox", "SUPPORT":"Suporte", "DONATE":"Doar",
"FULLSCREEN":"Tela cheia", "WINDOWED":"Janela", "BORDERLESS":"Sem bordas",
"ON":"Ligado", "OFF":"Desligado", "UNLIMITED":"Ilimitado", "REFRESH RATE":"Taxa de atualização",
"AUTOMATIC":"Automático", "GAME DEFAULT":"Padrão do jogo", "NOT SUPPORTED":"Não suportado",
"MONO":"Mono", "2.0 STEREO":"Estéreo 2.0", "5.1 SURROUND":"Som 5.1", "(DEFAULT)":"(Padrão)",
"(RESTART)":"(Reiniciar)", "ENGLISH":"Inglês", "FRENCH":"Francês", "GERMAN":"Alemão",
"ITALIAN":"Italiano", "SPANISH":"Espanhol", "INDONESIAN":"Indonésio", "ALWAYS":"Sempre",
"OPEN":"Abrir", "CHECK FOR UPDATES":"Buscar atualizações", "CHECK":"Verificar",
"CUSTOM":"Personalizado", "STANDARD":"Padrão", "DEFAULT":"Padrão", "MKA COMBAT":"Combate personalizado",
"MOUSE":"Mouse", "KEYBOARD":"Teclado", "CONTROLLER":"Controle", "PRESS A BUTTON":"Pressione um botão",
"SETTINGS":"Configurações", "BACK":"Voltar", "DEFAULTS":"Padrões", "APPLY":"Aplicar",
"RESET":"Restaurar", "CANCEL":"Cancelar", "HIDE":"Ocultar", "SHOW":"Mostrar", "DONE":"Concluir",
"DRAG A CONTROL TO MOVE IT":"Arraste um controle para movê-lo", "PS2 BUTTON ICONS":"Ícones de botões PS2",
"TOP BAR":"Barra superior", "COMPACT":"Compacto", "LOW SHOULDERS":"Gatilhos inferiores", "LARGE":"Grande",
"Press a key or mouse button to bind, Escape cancels":"Pressione uma tecla ou botão do mouse; Esc cancela",
"Right click or Delete clears the key":"Clique direito ou Delete limpa a tecla",
"Press a button on the controller to bind, wait 5 seconds to cancel":"Pressione um botão do controle; aguarde 5 segundos para cancelar",
"Right click or Delete restores the default":"Clique direito ou Delete restaura o padrão",
}

LOCALE = """
// Only the added host interface follows the phone; game boot language is separate.
int LocaleIndex(std::string_view lang) {
    if (lang == "en") return -1;
    if (lang == "fr") return 0;
    if (lang == "de") return 1;
    if (lang == "it") return 2;
    if (lang == "es") return 3;
    if (lang == "id" || lang == "in") return 4;
    if (lang == "pt") return 5;
    return -2; // unsupported, try the next preferred locale
}
std::atomic<int> g_ui_language{-1};
"""

REFRESH = """
void app::InitSystemUiLanguage() {
    int selected = -1;
    int count = 0;
    SDL_Locale** locales = SDL_GetPreferredLocales(&count);
    if (locales) {
        for (int i = 0; i < count && locales[i]; ++i) {
            if (!locales[i]->language) continue;
            const int index = LocaleIndex(locales[i]->language);
            if (index != -2) { selected = index; break; }
        }
        SDL_free(locales);
    }
    g_ui_language.store(selected, std::memory_order_relaxed);
}
"""

def replace(s, old, new):
    if s.count(old) != 1:
        raise ValueError("Unexpected host source: " + old[:80])
    return s.replace(old, new, 1)

def apply(root):
    root = Path(root)
    c = root / "src/common/translations.cpp"
    h = root / "src/common/translations.h"
    m = root / "native/main.cpp"
    menu = root / "src/common/menu.cpp"
    touch = root / "native/touch.cpp"
    s = c.read_text()
    s = replace(s, "#include <algorithm>", "#include <algorithm>\n#include <atomic>\n#include <SDL3/SDL.h>")
    # Keep upstream dictionaries intact. Portuguese is an independent host UI table.
    entries = "struct PtEntry { std::string_view english; const char16_t* portuguese; };\nconstexpr PtEntry kPtEntries[] = {\n"
    for en, pt in PT.items():
        entries += '    {"' + en + '", u"' + pt + '"},\n'
    entries += "};\n"
    start = s.index("// the language the game booted in,")
    # Retain the original game-language lookup; only the settings interface uses the phone locale.
    s = s[:start] + entries + LOCALE + s[start:]
    s = replace(s, "const char16_t* Translation(std::string_view english) {",
        """const char16_t* Translation(std::string_view english, int language) {
    if (language == 5) {
        for (const auto& e : kPtEntries)
            if (Same(e.english, english)) return e.portuguese;
        return nullptr;
    }""")
    s = replace(s, "e.text[Language()].empty() ? nullptr : e.text[Language()].data()", "e.text[language].empty() ? nullptr : e.text[language].data()")
    s = replace(s, "size_t at, size_t& end) {", "size_t at, size_t& end, int language) {")
    s = replace(s, "Translation(text.substr(at, end - at))", "Translation(text.substr(at, end - at), language)")
    s = replace(s, "std::string app::Ui(std::string_view text, bool caps) {\n    if (Language() < 0) return std::string(text);",
        REFRESH + "\nstatic std::string LocalizedUi(std::string_view text, bool caps, int language) {\n    if (language < 0) return std::string(text);")
    s = replace(s, "std::string key = std::string(text) +", "std::string key = std::to_string(language) + ':' + std::string(text) +")
    s = replace(s, "PhraseAt(text, i, end)", "PhraseAt(text, i, end, language)")
    s += """
// Game-owned and game-integrated text retains the original language.
std::string app::Ui(std::string_view text, bool caps) {
    return LocalizedUi(text, caps, Language());
}
// Only the independent settings panel/editor follows the Android locale.
std::string app::SettingsUi(std::string_view text, bool caps) {
    return LocalizedUi(text, caps, g_ui_language.load(std::memory_order_relaxed));
}
"""
    hs = replace(h.read_text(), "namespace app {", "namespace app {\n\n// Called on the SDL event thread at startup and after locale changes.\nvoid InitSystemUiLanguage();\nstd::string SettingsUi(std::string_view text, bool caps = true);")
    ms = replace(m.read_text(), '#include "common/aspect.h"', '#include "common/aspect.h"\n#include "common/translations.h"')
    ms = replace(ms, "void InitUi() {", "void InitUi() {\n    app::InitSystemUiLanguage();")
    ms = replace(ms, "case SDL_EVENT_LOW_MEMORY:", "case SDL_EVENT_LOCALE_CHANGED:\n            app::InitSystemUiLanguage();\n            break;\n        case SDL_EVENT_LOW_MEMORY:")
    menus = replace(menu.read_text(), '{Kind::Value, kLanguage, "LANGUAGE"},', '{Kind::Value, kLanguage, "GAME LANGUAGE"},')
    menus = re.sub(r"\bUi\(", "SettingsUi(", menus)
    ts = touch.read_text()
    ts = replace(ts, "app::Ui(label).c_str()", "app::SettingsUi(label).c_str()")
    ts = replace(ts, 'app::Ui("DRAG TO MOVE, PINCH OR - + TO RESIZE").c_str()',
                 'app::SettingsUi("DRAG TO MOVE, PINCH OR - + TO RESIZE").c_str()')
    for path, data in [(c,s), (h,hs), (m,ms), (menu,menus), (touch,ts)]:
        path.write_text(data)

if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    apply(p.parse_args().root)
