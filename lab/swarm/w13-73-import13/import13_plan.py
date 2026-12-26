"""w13-73-import13: constantes do plano preservado no-clobber (offline).

Eixo novo vs w1 (snapshot/sha) e w8 (bijecao/conservacao 277):
preservacao provada (antes==depois, sem delete/move/rename/overwrite),
ordem topologica contigua por dependencias e lotes atomicos
tudo-ou-nada (importacao parcial proibida). Nao importa nada.
"""
SCHEMA = "w13-73-import13/1"
KERNEL, DEVICE, SOC = "7.3", "rodin", "MT6899"
TOP_KEYS = {"schema", "kernel", "device", "soc", "flashable", "authorizes",
            "executar", "hw_evidence", "preservation", "atomicidade",
            "parcial_autorizado", "entries", "totals", "proibidos",
            "acoes_agora", "gate", "evidencia", "metodo"}
PRES_KEYS = {"mode", "delete", "move", "rename", "overwrite"}
ENTRY_KEYS = {"origem", "destino", "sha256_antes", "sha256_depois",
              "destino_sha256", "acao", "preservado", "ordem", "lote",
              "depende_de"}
TOTAL_KEYS = {"entries", "copiar", "skip_identico", "preservados", "lotes"}
ACOES = {"copiar", "skip_identico"}
DEST_PREFIXES = ("lab/swarm/", "docs/swarm/", "tests/")
PROIBIDOS_REQ = {"push", "merge", "flash", "reboot", "UFS", "delete-branch",
                 "force-push", "importar-sem-revisao", "sobrescrever",
                 "apagar-staging", "mover-staging", "importacao-parcial"}
EXEC_TOKENS = ("git push", "git merge", "gh pr merge", "fastboot",
               "rm -rf", "--force", "dd if=", "mkfs")
PASS = "INVENTARIO_PRESERVADO_NO_CLOBBER_PEDIR_REVISAO_IMPORT_PROIBIDO"
BLOCK = "BLOQUEADO_IMPORT13_SEM_REVISAO"
