"""Regras/constantes fprint7 — lane w7-73-fprint7 (kernel 7.3, rodin).

Eixo NOVO vs waves anteriores: w1-73-fprint descreveu o sensor
(vendor/barramento/GPIO/tensao/TEE) e w3-73-fprint3 o sequenciamento
(power-on/off, reset, IRQ x wake, bias, runtime-PM). Aqui o objeto e a
SESSAO: maquina de estados do servico, canal TEE, quadro SPI,
anti-replay (nonce), lockout/backoff e timeouts — com a trava de
cadastro (enroll) fechada: so com OK explicito do dono, que nesta
lane e NUNCA (autorizado=false, sem estado de cadastro na maquina).

Goodix SPI+TEE e o contexto dado da lane; nenhum valor aqui afirma
medicao do rodin: matriz canonica NAO_EXTRAIDO (null honesto),
fixtures EXTRAIDO sinteticas de forma. NAO-FLASHABLE, HW=0.
"""


class Falha(Exception):
    pass


SCHEMA = "w7-73-fprint7/sessao-tee/v1"
LANE = "w7-73-fprint7"
KERNEL = "7.3"
FAMILIA = "goodix"          # contexto dado da lane, nao extracao nova
TRANSPORTE = "spi"          # idem: SPI+TEE, sem afirmar reg/mode/freq
GATES = ("apply", "checkpatch", "dtc", "dtbs_check", "qemu", "hw")
TOPO = {"schema", "lane", "kernel", "verdict", "authorizes", "flashable",
        "hw_executado", "gates", "sessao", "proveniencia"}
SESSAO = {"estado", "familia", "transporte", "cadastro", "maquina",
          "canal_tee", "quadro_spi", "anti_replay", "lockout",
          "timeouts", "dados_biometricos"}
CADASTRO = {"autorizado", "requer_ok_explicito", "estado_na_maquina"}
MAQUINA = {"estados", "transicoes", "estado_inicial", "saida_bloqueio"}
CANAL_TEE = {"requerido", "ta_estado", "sessao_unica", "comandos",
             "payload_claro"}
QUADRO_SPI = {"max_payload_bytes", "fragmentacao", "max_fragmentos",
              "integridade", "ordem_bytes"}
ANTI_REPLAY = {"nonce_bits", "nonce_monotonico", "reuso", "janela"}
LOCKOUT = {"max_tentativas", "base_ms", "max_ms", "backoff",
           "reset_apos_sucesso", "persiste_reboot"}
TIMEOUTS = {"spi_transfer_ms", "operacao_ms", "sessao_ms"}
PROV = {"fonte", "metodo", "sha256"}

# Maquina canonica de FORMA (politica do checker): repare que NAO ha
# estado de cadastro nem transicao para ele — cadastro nao e um estado
# alcancavel nesta lane. bloqueado so sai por expiracao do lockout
# (saida_bloqueio) ou desligando; erro so sai desligando (sem retry
# silencioso de sessao quebrada).
ESTADOS = ["desligado", "probe", "pronto", "sessao_aberta",
           "autenticacao_pendente", "bloqueado", "erro"]
TRANSICOES = [
    ["desligado", "probe"], ["probe", "pronto"], ["probe", "erro"],
    ["pronto", "sessao_aberta"], ["pronto", "desligado"],
    ["sessao_aberta", "autenticacao_pendente"],
    ["sessao_aberta", "pronto"],
    ["autenticacao_pendente", "pronto"],
    ["autenticacao_pendente", "bloqueado"],
    ["autenticacao_pendente", "erro"],
    ["bloqueado", "pronto"], ["bloqueado", "desligado"],
    ["erro", "desligado"],
]
# Comandos de sessao permitidos no canal TEE (forma): nenhum comando
# de captura/cadastro/autenticacao de dado — so ciclo de vida da
# sessao e presenca. Lista exata, ordem inclusa.
COMANDOS_TEE = ["abrir_sessao", "fechar_sessao", "consultar_estado",
                "verificar_presenca"]
NONCE_BITS = (128, 192, 256)
FONTES = {  # fonte -> pode apresentar dado hoje?
    "vendor": True,     # overlay/recibo do vendor
    "hw66": True,       # medido no 6.6 (nao transfere sozinho p/ 7.3)
    "binding": False,   # binding e schema, nunca dado de placa
    "datasheet": False, # datasheet ausente nesta lane
    "hw73": False,      # medicao HW 7.3 ausente (HW=0)
}
METODOS = {"vendor": "extracao_overlay", "hw66": "medicao_hw66"}
# Faixas de sanidade (politica de forma, nao dado do sensor).
PAYLOAD_MIN, PAYLOAD_MAX = 16, 4096
FRAGMENTOS_MAX = 16
QUADRO_TOTAL_MAX = 16384        # payload x fragmentos
JANELA_MIN, JANELA_MAX = 1, 1024
TENTATIVAS_MIN, TENTATIVAS_MAX = 3, 10
LOCKOUT_BASE_MIN, LOCKOUT_BASE_MAX = 1000, 300000
LOCKOUT_MAX_TETO = 3600000      # 1 h
SPI_MS_MIN, SPI_MS_MAX = 10, 1000
OPERACAO_MS_MIN, OPERACAO_MS_MAX = 500, 30000
SESSAO_MS_MIN, SESSAO_MS_MAX = 5000, 300000
# Vazao de sanidade do quadro: bytes por ms de timeout SPI.
BYTES_POR_MS_MAX = 64
# Nenhum dado/operacao biometrica, caminho de device/home nem rede
# neste manifesto, em chave ou valor, em qualquer nivel.
PROIBIDOS = ("template", "minutiae", "raw_image", "imagem_dedo",
             "capture_image", "enroll", "ioctl", "/" + "dev" + "/",
             "/" + "home" + "/", "base64")
