# Gtasamobiurecomp

Port experimental Windows x86 PE32 → Android ARM64, reutilizando o recompilador e o runtime de Cars-Android. O GTA não é executável ainda.

A base fica vinculada a uma revisão específica de `Cars-Android` (branch `cars-motor-gpu`), sem modificar o repositório original. As configurações específicas do GTA ficam separadas. A CI pública compila e testa somente ferramentas e fixtures sintéticas; nunca recebe executáveis, dados ou C++ gerado do jogo. Use apenas uma cópia legítima e não modificada do jogo na análise local. A auditoria inicial verifica formato e layout antes de aceitar a entrada.

Meta: ARM64 AOT, runtime Win32, D3D9/RenderWare, áudio, controles e launcher Android, Vulkan/Turnip conforme compatibilidade. Nenhum desses marcos de execução foi validado para GTA ainda.
