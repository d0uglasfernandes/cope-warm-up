"""Testes da contagem de tiros (ContadorTiros) com os casos que já falharam ao vivo.

    .venv\\Scripts\\python -m unittest -v
"""
import unittest

from leitor import ContadorTiros

AK, DEAGLE = 0xA, 0xD


def rodar(seq):
    """seq = (arma_ent, pente, shots_fired) por tick; devolve as balas emitidas por tick."""
    c = ContadorTiros()
    return [c.atualizar(*s) for s in seq]


class ContagemDeTiros(unittest.TestCase):
    def test_spray_normal_conta_cada_bala_uma_vez(self):
        # Pente e m_iShotsFired caem/sobem juntos (fase 1: 30/30). Não pode virar 60.
        seq = [(AK, 30, 0)] + [(AK, 30 - i, i) for i in range(1, 31)]
        self.assertEqual(sum(rodar(seq)), 30)

    def test_municao_infinita_conta_pelo_shots_fired(self):
        # Bug ao vivo: pente reposto a cada tiro → só 1 em cada ~5 balas aparecia e o spray virava
        # vários "1º tiro" falsos (PARADO a cada 500 ms).
        seq = [(AK, 30, 0)] + [(AK, 30, i) for i in range(1, 11)]
        self.assertEqual(rodar(seq), [0] + [1] * 10)

    def test_mesma_bala_vista_em_ticks_vizinhos_nao_duplica(self):
        # Bug ao vivo: pente caiu no tick T e m_iShotsFired subiu no T+1 → 2 tiros com 1 tick de intervalo.
        seq = [(AK, 30, 0), (AK, 29, 0), (AK, 29, 1)]
        self.assertEqual(rodar(seq), [0, 1, 0])

    def test_municao_infinita_com_queda_de_pente_ocasional_nao_duplica(self):
        # Munição infinita: às vezes o pente é visto caindo antes da reposição. Essa bala já é contada pelo
        # m_iShotsFired; não pode virar bala extra.
        seq = [(AK, 30, 0), (AK, 30, 1), (AK, 30, 2), (AK, 29, 2), (AK, 30, 3), (AK, 30, 4)]
        self.assertEqual(sum(rodar(seq)), 4)

    def test_shots_fired_zerando_nao_e_tiro(self):
        # Fim da rajada: m_iShotsFired volta a 0; o próximo tap (0→1) é 1 tiro novo.
        seq = [(AK, 30, 0), (AK, 29, 1), (AK, 29, 0), (AK, 28, 1)]
        self.assertEqual(rodar(seq), [0, 1, 0, 1])

    def test_recarga_e_troca_de_arma_nao_sao_tiro(self):
        seq = [(AK, 5, 0), (AK, 30, 0),  # recarga: pente sobe
               (DEAGLE, 7, 0), (AK, 30, 0)]  # troca de arma: pente muda junto com a entidade
        self.assertEqual(sum(rodar(seq)), 0)


if __name__ == "__main__":
    unittest.main()
