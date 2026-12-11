"""Testes da avaliação da troca A↔D (regra do strafe-evaluation).

    .venv\\Scripts\\python -m unittest -v
Sequências = lista de (ms, A apertada, D apertada), como a leitura do teclado a cada ~1 ms.
"""
import unittest

from troca import AvaliadorTroca, resumo


def rodar(seq):
    av, out = AvaliadorTroca(), []
    for ms, a, d in seq:
        t = av.alimentar(ms / 1000, a, d)
        if t:
            out.append((t.tipo, round(t.ms, 3)))
    return out


INDO_D = [(0, False, True), (300, False, True)]  # segurando D (andando para a direita)


class Trocas(unittest.TestCase):
    def test_troca_na_mesma_leitura_e_perfect(self):
        self.assertEqual(rodar(INDO_D + [(301, True, False)]), [("perfect", 0)])

    def test_gap_abaixo_de_1_6_ms_e_perfect(self):
        self.assertEqual(rodar(INDO_D + [(301, False, False), (302.5, True, False)]), [("perfect", 1.5)])

    def test_soltou_cedo_e_early_com_o_tempo_sem_tecla(self):
        # Ficou 40 ms sem tecla: o boneco só desliza no atrito em vez de frear com a oposta.
        self.assertEqual(rodar(INDO_D + [(301, False, False), (341, True, False)]), [("early", 40)])

    def test_gap_de_exatamente_1_6_ms_e_early(self):
        # No original esse valor não caía em nenhum tipo; aqui não pode sumir.
        self.assertEqual(rodar(INDO_D + [(301, False, False), (302.6, True, False)]), [("early", 1.6)])

    def test_segurou_as_duas_e_late_com_a_sobreposicao(self):
        # Estilo do usuário (fase 2): A+D juntos param o boneco, mas sem frear — a régua aponta isso.
        self.assertEqual(rodar(INDO_D + [(301, True, True), (331, True, False)]), [("late", 30)])

    def test_acima_de_200_ms_nao_e_troca(self):
        self.assertEqual(rodar(INDO_D + [(301, False, False), (501, True, False)]), [])
        self.assertEqual(rodar(INDO_D + [(301, True, True), (501, True, False)]), [])

    def test_late_nao_deixa_soltura_velha_que_vira_early_falso(self):
        # Depois do LATE (soltou D com A apertada), soltar e reapertar A não é uma troca A↔D.
        seq = INDO_D + [(301, True, True), (331, True, False), (400, False, False), (450, True, False)]
        self.assertEqual(rodar(seq), [("late", 30)])

    def test_reapertar_a_mesma_tecla_nao_e_troca(self):
        self.assertEqual(rodar(INDO_D + [(301, False, False), (330, False, True)]), [])

    def test_adad_seguidos(self):
        seq = INDO_D + [(301, True, False), (400, False, False), (420, False, True),
                        (500, True, True), (510, True, False)]
        self.assertEqual(rodar(seq), [("perfect", 0), ("early", 20), ("late", 10)])

    def test_resumo(self):
        from troca import Troca
        r = resumo([Troca(0, "late", 30), Troca(0, "late", 10), Troca(0, "early", 20), Troca(0, "perfect", 0)])
        self.assertEqual((r["n"], r["late"]["n"], r["late"]["media_ms"], r["perfect"]["pct"]), (4, 2, 20, 25))
        self.assertIsNone(resumo([])["early"]["media_ms"])


if __name__ == "__main__":
    unittest.main()
