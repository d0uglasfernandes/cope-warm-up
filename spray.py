"""Fidelidade do spray (PRD §3.3). Lógica pura: não lê memória.

Ponto efetivo de uma bala = ângulos de visão + 2 × aim punch, lidos NO TICK DO TIRO (fase 3).
m_predictableBaseAngle é só a base do punch: o jogo a regrava no tick de cada tiro com o punch real
daquele instante (o coice da bala vai para a velocidade) e entre tiros ela fica congelada, sem decair.
Fora do tick do tiro ela é velha — antes da 1ª bala ainda traz o fim do spray anterior.
Desvio = distância angular até o ponto da 1ª bala do spray: controle perfeito ⇒ ≈ 0, sem tabela do padrão.
Coice = o desvio que a bala teria sem puxar nada = 2 × punch vs o da 1ª bala (o punch não depende da mira).
Compensação % = 1 − Σdesvio / Σcoice: quanto do coice foi anulado. Sem puxar = 0% em qualquer tamanho de
spray (um limite fixo em graus dava as primeiras balas de graça — coice da AK nelas é < 1,5°); puxar demais
também conta como desvio.
"""
import math
from collections import defaultdict

from classificador import RAJADA_S, TICK_S

RIFLES = {"weapon_ak47": "AK-47", "weapon_m4a1": "M4A4", "weapon_m4a1_silencer": "M4A1-S",
          "weapon_galilar": "Galil AR", "weapon_famas": "FAMAS"}
RECOIL_SCALE = 2.0   # weapon_recoil_scale padrão
MIN_BALAS = 3        # sprays menores ficam fora da compensação


def punch(a):
    """Deslocamento do coice, em graus de mira: 2 × aim punch."""
    return RECOIL_SCALE * a.punch_p, RECOIL_SCALE * a.punch_y


def ponto(a):
    """Ponto efetivo: visão + 2 × aim punch."""
    dp, dy = punch(a)
    return a.pitch + dp, a.yaw + dy


def distancia(p, q):
    """Graus entre dois (pitch, yaw); yaw dá a volta em ±180."""
    dy = (p[1] - q[1] + 180) % 360 - 180
    return math.hypot(p[0] - q[0], dy)


class Spray:
    """Anota spray/bala/desvio nos Tiros de rifle e avisa quando um spray termina."""

    def __init__(self):
        self.ref = self.ref_punch = None
        self.base_velha = 0  # tiros em que a base do punch não foi regravada no tick do tiro (não deveria ocorrer)
        self.atual = []  # Tiros do spray aberto
        self.n = 0

    def alimentar(self, a, tiros):
        """a = amostra do tick, tiros = Tiros do Classificador nesse tick.
        Devolve os Tiros do spray que acabou de fechar (só se ≥ MIN_BALAS), senão None."""
        fechado = None
        if self.atual and (a.tick - self.atual[-1].tick) * TICK_S >= RAJADA_S:
            fechado, self.atual = self.atual, []
        for t in tiros:
            if t.arma not in RIFLES:
                continue
            if t.primeiro:
                if self.atual:  # rajada nova sem 0,3 s de pausa (não deveria ocorrer: primeiro já exige a pausa)
                    fechado, self.atual = self.atual, []
                self.n += 1
                self.ref, self.ref_punch = ponto(a), punch(a)
            elif not self.atual:
                continue  # meio de rajada sem 1ª bala de rifle registrada
            t.spray, t.bala = self.n, len(self.atual) + 1
            t.desvio = distancia(ponto(a), self.ref)
            t.coice = distancia(punch(a), self.ref_punch)
            self.atual.append(t)
            if a.punch_tick is not None and a.punch_tick < a.tick - 1:
                self.base_velha += 1
        return fechado if fechado and len(fechado) >= MIN_BALAS else None


def sprays_validos(tiros):
    """Tiros agrupados por spray, só os com ≥ MIN_BALAS balas."""
    grupos = defaultdict(list)
    for t in tiros:
        if t.spray is not None:
            grupos[t.spray].append(t)
    return [g for g in grupos.values() if len(g) >= MIN_BALAS]


def compensacao(tiros):
    """% do coice anulado nas balas (2ª em diante), entre 0 e 100; None se não houve coice."""
    coice = sum(t.coice for t in tiros if t.bala > 1)
    return max(0.0, 100 * (1 - sum(t.desvio for t in tiros if t.bala > 1) / coice)) if coice > 0 else None


def media_por_bala(sprays, campo):
    """{nº da bala: média do campo ('desvio' ou 'coice') em graus}."""
    por = defaultdict(list)
    for s in sprays:
        for t in s:
            por[t.bala].append(getattr(t, campo))
    return {b: sum(v) / len(v) for b, v in sorted(por.items())}


def resumo(tiros):
    """{arma: {sprays, balas, compensacao, desvio_por_bala, coice_por_bala}} só dos rifles usados."""
    por_arma = defaultdict(list)
    for s in sprays_validos(tiros):
        por_arma[s[0].arma].append(s)
    out = {}
    for arma, ss in por_arma.items():
        out[arma] = {"sprays": len(ss), "balas": sum(map(len, ss)),
                     "compensacao": compensacao([t for s in ss for t in s]),
                     "desvio_por_bala": media_por_bala(ss, "desvio"), "coice_por_bala": media_por_bala(ss, "coice")}
    return out
