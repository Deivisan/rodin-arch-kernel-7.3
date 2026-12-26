"""Simulador sintetico offline da quarentena de IRQ storm.

Timestamps e limiares aqui sao SINTETICOS de teste, rotulados como tal;
nao sao limiar do rodin (esse segue None em touch12_core). Nenhum acesso
a HW, contadores de IRQ do SO, GPIO ou SPI. Maquina: NORMAL -> SUSPEITO ->
QUARENTENA -> (silencio sintetico) -> PROBATORIO -> NORMAL, com
reentrada direta PROBATORIO->QUARENTENA e backoff que dobra (teto
sintetico) a cada reentrada. Fail-closed: entrada invalida levanta.
"""
from dataclasses import dataclass, field

ESTADOS = ("NORMAL", "SUSPEITO", "QUARENTENA", "PROBATORIO")


@dataclass
class StormQuarentena:
    limiar_sintetico: int          # eventos/janela, SO p/ teste
    janela_sintetica: float        # segundos sinteticos
    silencio_sintetico: float      # p/ sair da quarentena
    backoff_base_sintetico: float = 1.0
    backoff_teto_sintetico: float = 8.0
    estado: str = "NORMAL"
    eventos: list = field(default_factory=list)
    quarentena_desde: float = None
    reentradas: int = 0
    diagnosticos: list = field(default_factory=list)

    def __post_init__(self):
        for nome in ("limiar_sintetico", "janela_sintetica",
                     "silencio_sintetico", "backoff_base_sintetico",
                     "backoff_teto_sintetico"):
            v = getattr(self, nome)
            if isinstance(v, bool) or not isinstance(v, (int, float)) or v <= 0:
                raise ValueError(f"{nome} sintetico invalido: {v!r}")
        if self.backoff_teto_sintetico < self.backoff_base_sintetico:
            raise ValueError("teto sintetico < base sintetica")

    @property
    def backoff_atual(self):
        return min(self.backoff_teto_sintetico,
                   self.backoff_base_sintetico * (2 ** self.reentradas))

    def _entrar_quarentena(self, t, motivo):
        if self.estado == "PROBATORIO":
            self.reentradas += 1
            self.diagnosticos.append("reentrada_storm")
        self.estado = "QUARENTENA"
        self.quarentena_desde = t
        self.diagnosticos += ["irq_storm", "quarentena_entrada", motivo]

    def irq_sintetica(self, t, frame_zero=False):
        """Registra IRQ sintetica em t (monotonico). Retorna estado."""
        if isinstance(t, bool) or not isinstance(t, (int, float)) or t < 0:
            raise ValueError(f"timestamp sintetico invalido: {t!r}")
        if self.eventos and t < self.eventos[-1]:
            raise ValueError("timestamp sintetico nao-monotonico")
        self.eventos.append(t)
        self.eventos = [e for e in self.eventos
                        if t - e <= self.janela_sintetica]
        if frame_zero and self.estado == "QUARENTENA":
            self.diagnosticos.append("frame_zero_sob_storm")
        if self.estado == "QUARENTENA":
            self.quarentena_desde = t  # storm continua: relogio zera
            self.diagnosticos.append("ack_sob_storm")
            return self.estado
        if len(self.eventos) >= self.limiar_sintetico:
            self._entrar_quarentena(t, "limiar_sintetico_atingido")
        elif self.estado == "NORMAL" and len(self.eventos) > 1:
            self.estado = "SUSPEITO"
        return self.estado

    def tick_sintetico(self, t):
        """Avanca relogio sintetico sem IRQ: saida so apos silencio+backoff."""
        if isinstance(t, bool) or not isinstance(t, (int, float)) or t < 0:
            raise ValueError(f"timestamp sintetico invalido: {t!r}")
        if self.estado == "QUARENTENA":
            espera = self.silencio_sintetico + self.backoff_atual
            if t - self.quarentena_desde >= espera:
                self.estado = "PROBATORIO"
                self.eventos.clear()
                self.diagnosticos.append("quarentena_saida")
        elif self.estado == "PROBATORIO":
            self.estado = "NORMAL"
        elif self.estado == "SUSPEITO":
            self.estado = "NORMAL"
            self.eventos.clear()
        return self.estado
