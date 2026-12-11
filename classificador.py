"""Classificação de cada tiro de counter-strafe (PRD §3.1). Lógica pura: não lê memória.

Entrada: uma Amostra por tick (leitor.py). Saída: um Tiro por bala disparada com arma elegível.
"""
from collections import deque
from dataclasses import dataclass

TICK_S = 1 / 64
FRACAO_LIMITE = 0.34   # tiro preciso se velocidade horizontal < 34% da velocidade máxima da arma
JANELA_TICKS = 32      # ~500 ms antes do tiro
RAJADA_S = 0.3         # tiros com menos que isso entre si = mesma rajada; só o 1º conta no resultado
MOVETYPE_WALK = 2      # m_nActualMoveType; noclip = 7 (bind no Alt disparou no Alt+Tab na fase 1) e afins ficam fora
TIPOS_COUNTER_STRAFE = {1, 2, 3, 4, 6}  # pistola, SMG, rifle, escopeta, metralhadora (sem faca/sniper/granada)

# Bits de m_nButtons (confirmados ao vivo nas fases 1–2).
W, S, A, D = 1 << 3, 1 << 4, 1 << 9, 1 << 10
OPOSTA = {W: S, S: W, A: D, D: A}
NOMES_TECLAS = {W: "W", A: "A", S: "S", D: "D"}

CATEGORIAS = ["parado", "bom", "cedo", "andando", "passou"]
PRECISAS = {"parado", "bom"}


@dataclass
class Amostra:
    tick: int
    vx: float
    vy: float
    botoes: int
    arma: str           # ex.: weapon_ak47
    tipo_arma: int      # CSWeaponType
    vel_max: float      # m_flMaxSpeed já escolhido pela mira
    movetype: int
    tiros: int = 0      # balas disparadas neste tick (queda do pente)
    pitch: float = 0.0  # ângulos de visão (graus)
    yaw: float = 0.0
    punch_p: float = 0.0  # aim punch = m_predictableBaseAngle (fase 1)
    punch_y: float = 0.0
    punch_tick: int | None = None  # m_predictableBaseTick: tick em que a base do punch foi gravada

    @property
    def velocidade(self):
        return (self.vx * self.vx + self.vy * self.vy) ** 0.5


@dataclass
class Tiro:
    tick: int
    arma: str
    velocidade: float
    limite: float
    botoes: int
    categoria: str
    primeiro: bool          # 1º tiro da rajada — só esses entram no resultado
    perdido_ms: float | None  # só no "bom": ms entre cair abaixo do limite e o tiro
    spray: int | None = None    # preenchidos por spray.py, só em rifles
    bala: int | None = None
    desvio: float | None = None  # graus, vs ponto efetivo da 1ª bala do spray
    coice: float | None = None   # graus que a bala desviaria sem puxar (2 × punch vs o da 1ª bala)

    @property
    def acima(self):
        return self.velocidade - self.limite

    @property
    def teclas(self):
        return "".join(n for bit, n in NOMES_TECLAS.items() if self.botoes & bit)


def classificar(janela, atual, limite):
    """(categoria, perdido_ms). janela = amostras anteriores (~500 ms), atual = amostra do tiro."""
    anteriores_acima = [a for a in janela if a.velocidade >= limite]
    if atual.velocidade < limite:
        if not anteriores_acima:
            return "parado", None
        # Tempo perdido: do 1º tick já abaixo do limite até o tiro.
        return "bom", (atual.tick - (anteriores_acima[-1].tick + 1)) * TICK_S * 1000

    pico = max([*janela, atual], key=lambda a: a.velocidade)
    if atual.vx * pico.vx + atual.vy * pico.vy < 0:
        return "passou", None  # a velocidade no tiro aponta contra o movimento anterior
    teclas_pico = pico.botoes & (W | S | A | D)
    oposta_apertada = any(atual.botoes & OPOSTA[b] for b in OPOSTA if teclas_pico & b)
    if teclas_pico and (atual.botoes & teclas_pico) == teclas_pico and not oposta_apertada:
        return "andando", None  # nem tentou parar
    return "cedo", None  # soltou a direção / apertou a oposta, mas atirou antes de cair abaixo do limite


class Classificador:
    def __init__(self):
        self.janela = deque()
        self.ultimo_tiro_tick = None

    def alimentar(self, a):
        """Recebe a amostra do tick; devolve a lista de Tiros disparados nele (vazia na maioria dos ticks)."""
        tiros = []
        if a.tiros and a.tipo_arma in TIPOS_COUNTER_STRAFE and a.movetype == MOVETYPE_WALK and a.vel_max > 0:
            limite = a.vel_max * FRACAO_LIMITE
            categoria, perdido = classificar(self.janela, a, limite)
            for i in range(a.tiros):
                primeiro = i == 0 and (self.ultimo_tiro_tick is None
                                       or (a.tick - self.ultimo_tiro_tick) * TICK_S >= RAJADA_S)
                tiros.append(Tiro(a.tick, a.arma, a.velocidade, limite, a.botoes, categoria, primeiro, perdido))
            self.ultimo_tiro_tick = a.tick
        self.janela.append(a)
        while self.janela and self.janela[0].tick < a.tick - JANELA_TICKS + 1:
            self.janela.popleft()
        return tiros
