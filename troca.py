"""Avaliação da troca de teclas A↔D — regra do strafe-evaluation (github.com/patrikzudel/strafe-evaluation),
reimplementada. Lógica pura: recebe o estado das teclas com o horário; não lê teclado nem jogo.

- PERFECT: apertou a tecla oposta < 1,6 ms depois de soltar a outra.
- EARLY:   ficou sem nenhuma das duas por 1,6–200 ms (soltou cedo).
- LATE:    as duas ficaram apertadas juntas por < 200 ms (soltou tarde).
Acima de 200 ms não é troca (parou de propósito / segurou as duas de propósito): ignorado.

Diferenças do original: gap de exatamente 1,6 ms cai em EARLY (no original não caía em nada); cada troca é
avaliada uma vez só (no original o "soltou" ficava velho depois de um LATE e podia gerar um EARLY falso).
"""
from dataclasses import dataclass

PERFECT_S = 0.0016
MAX_S = 0.2
TIPOS = ["perfect", "early", "late"]


@dataclass
class Troca:
    t: float      # horário (s, perf_counter) em que a troca terminou
    tipo: str     # perfect | early | late
    ms: float     # early: tempo sem tecla; late: tempo com as duas; perfect: o gap medido (< 1,6)


class AvaliadorTroca:
    def __init__(self):
        self.apertada = {"A": False, "D": False}
        self.soltou = {"A": None, "D": None}  # horário em que a tecla foi solta sem a oposta apertada
        self.juntas = None                    # horário em que as duas ficaram apertadas

    def alimentar(self, t, a, d):
        """Estado atual das teclas no horário t (s). Devolve a Troca concluída agora, ou None."""
        troca = None
        # Solturas antes dos apertos: trocar A↔D dentro da mesma leitura é PERFECT, não sobreposição.
        mudancas = [(k, agora) for k, agora in (("A", a), ("D", d)) if agora != self.apertada[k]]
        for k, agora in sorted(mudancas, key=lambda m: m[1]):
            o = "D" if k == "A" else "A"
            self.apertada[k] = agora
            if agora:  # apertou k
                inicio, self.soltou[o] = self.soltou[o], None
                self.soltou[k] = None  # reapertar a mesma tecla não é troca
                if self.apertada[o]:
                    self.juntas = t
                elif inicio is not None and t - inicio < MAX_S:
                    gap = t - inicio
                    troca = Troca(t, "perfect" if gap < PERFECT_S else "early", gap * 1000)
            else:  # soltou k
                if self.apertada[o]:  # fim da sobreposição: a troca já está avaliada aqui
                    if self.juntas is not None and t - self.juntas < MAX_S:
                        troca = Troca(t, "late", (t - self.juntas) * 1000)
                    self.juntas = None
                else:
                    self.soltou[k] = t
        return troca


def resumo(trocas):
    """{tipo: {n, pct, media_ms}} + total."""
    n = len(trocas)
    out = {"n": n}
    for tipo in TIPOS:
        ms = [x.ms for x in trocas if x.tipo == tipo]
        out[tipo] = {"n": len(ms), "pct": 100 * len(ms) / n if n else 0.0,
                     "media_ms": sum(ms) / len(ms) if ms else None}
    return out
