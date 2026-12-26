# AGENTS — Linux 7.3 rodin (MT6899)
- Frente vigente: kernel real 7.3, main única, NAO-FLASHABLE, HW=0, placar 54/190 (28,42% offline). Roadmap: docs/roadmap.md — basear lanes nas lacunas dele.
- Operação: mínimo 10 agentes ativos, pico inteligente até 50; lane que acaba é reposta com contexto; revisão/integração na main a cada ~30min espaçada; vigia 5min (cutucar >2min, matar exec amplo >10min); colheita de erros/metodologia a cada 1h.
- Código real, sem markdown inútil: lane entrega patch/driver/DTS/defconfig/teste compilável. Checker só fail-closed enxuto de segurança, validando fonte real (não manifesto JSON).
- Local/staging isolado por lane, owns sem colisão, sem branch remota nova; integrador mergeia e pusha main única.
- Build pesado só no deivihome (NVMe, -j12, nice 10, 1 por vez); mini-build CI 1–5min fail-closed; QEMU smoke ≤60s.
- Anti-bloqueio: testes negativos fail-closed; sem IP privado/caminho-home/segredo/.pyc no diff; fonte primária vendor antes de "desconhecido"; sem duplicar lane/PR, corrigir na raiz.
- Travas duras: zero flash/reboot/UFS/GPT/DL0-FS19xx/enroll sem OK explícito do Deivison; tudo disabled até provider+prova; placar só sobe com prova.
- Status: tabela + número de agentes, palavras pensadas, sem spam.
- Signed-off-by: Deivinho (Muse) <deivinho@muse.ai>
