"""Testes da classificação do PRD §3.1 com sequências sintéticas de ticks.

    .venv\\Scripts\\python -m unittest -v
AK: velocidade máxima 215 → limite 73,1 u/s. Movimento no eixo x (D = +x, A = −x).
"""
import unittest

from classificador import A, D, MOVETYPE_WALK, Amostra, Classificador

AK = ("weapon_ak47", 3, 215.0)


def amostra(tick, vx, botoes=0, tiros=0, arma=AK, movetype=MOVETYPE_WALK):
    nome, tipo, vmax = arma
    return Amostra(tick, vx, 0.0, botoes, nome, tipo, vmax, movetype, tiros)


def rodar(seq):
    """Alimenta a sequência de (vx, botoes, tiros) a partir do tick 1000; devolve todos os Tiros."""
    c, tiros = Classificador(), []
    for i, (vx, botoes, n) in enumerate(seq):
        tiros += c.alimentar(amostra(1000 + i, vx, botoes, n))
    return tiros


PARADO_LONGO = [(0, 0, 0)] * 40
CORRENDO_D = [(215, D, 0)] * 20


class Categorias(unittest.TestCase):
    def test_parado_sem_movimento_recente(self):
        # Quem já estava parado não fez counter-strafe: preciso, mas não "bom" (não ganha tempo perdido).
        t, = rodar(PARADO_LONGO + [(0, 0, 1)])
        self.assertEqual((t.categoria, t.perdido_ms), ("parado", None))

    def test_movimento_fora_da_janela_de_500ms_conta_como_parado(self):
        # Correu, parou e esperou > 500 ms: o tiro não tem relação com o counter-strafe.
        t, = rodar(CORRENDO_D + [(0, 0, 0)] * 40 + [(0, 0, 1)])
        self.assertEqual(t.categoria, "parado")

    def test_bom_mede_ms_desde_cair_abaixo_do_limite(self):
        # Último tick acima do limite = 1019; abaixo a partir de 1020; tiro em 1023 → 3 ticks = 46,9 ms perdidos.
        t, = rodar(CORRENDO_D + [(30, A, 0), (10, A, 0), (0, 0, 0), (0, 0, 1)])
        self.assertEqual(t.categoria, "bom")
        self.assertAlmostEqual(t.perdido_ms, 3 * 1000 / 64)

    def test_bom_no_primeiro_tick_abaixo_nao_perde_tempo(self):
        t, = rodar(CORRENDO_D + [(20, A, 1)])
        self.assertEqual((t.categoria, t.perdido_ms), ("bom", 0.0))

    def test_andando_quando_segura_a_direcao(self):
        # Atirou correndo sem tentar parar: o erro é de não parar, não de timing.
        t, = rodar(CORRENDO_D + [(215, D, 1)])
        self.assertEqual(t.categoria, "andando")
        self.assertAlmostEqual(t.acima, 215 - 215 * 0.34)

    def test_cedo_quando_apertou_a_oposta_mas_ainda_acima_do_limite(self):
        # Fez o counter-strafe (A contra D), mas atirou antes de desacelerar: erro de timing.
        t, = rodar(CORRENDO_D + [(150, A, 0), (100, A, 1)])
        self.assertEqual(t.categoria, "cedo")

    def test_cedo_quando_so_soltou_a_direcao(self):
        t, = rodar(CORRENDO_D + [(180, 0, 1)])
        self.assertEqual(t.categoria, "cedo")

    def test_segurar_as_duas_direcoes_nao_e_andando(self):
        # D ainda apertado, mas A também: está tentando parar → cedo, não andando.
        t, = rodar(CORRENDO_D + [(150, D | A, 1)])
        self.assertEqual(t.categoria, "cedo")

    def test_passou_do_ponto_quando_velocidade_inverte(self):
        # Segurou A demais: já anda para −x acima do limite. Errar por exagero ≠ errar por pressa.
        t, = rodar(CORRENDO_D + [(100, A, 0), (0, A, 0), (-90, A, 1)])
        self.assertEqual(t.categoria, "passou")

    def test_comecou_a_andar_e_atirou_e_andando(self):
        # Parado, apertou D e atirou já acima do limite: não houve tentativa de parar.
        t, = rodar(PARADO_LONGO + [(60, D, 0), (110, D, 1)])
        self.assertEqual(t.categoria, "andando")


class Rajadas(unittest.TestCase):
    def test_so_o_primeiro_da_rajada_conta(self):
        # Spray: tiros a cada 6 ticks (~94 ms) são a mesma rajada; o resultado não pode contar o spray inteiro.
        seq = PARADO_LONGO + ([(0, 0, 1)] + [(0, 0, 0)] * 5) * 5
        self.assertEqual([t.primeiro for t in rodar(seq)], [True, False, False, False, False])

    def test_pausa_de_0_3s_abre_nova_rajada(self):
        # 19 ticks = 297 ms (< 0,3 s, mesma rajada); 20 ticks = 312 ms (nova rajada).
        seq = PARADO_LONGO + [(0, 0, 1)] + [(0, 0, 0)] * 18 + [(0, 0, 1)] + [(0, 0, 0)] * 19 + [(0, 0, 1)]
        self.assertEqual([t.primeiro for t in rodar(seq)], [True, False, True])

    def test_dois_tiros_no_mesmo_tick_viram_dois_tiros(self):
        # Tick perdido pode juntar 2 balas numa amostra: contar as duas, só a 1ª como "primeiro".
        tiros = rodar(PARADO_LONGO + [(0, 0, 2)])
        self.assertEqual([t.primeiro for t in tiros], [True, False])


class Filtros(unittest.TestCase):
    def test_sniper_fica_fora(self):
        c = Classificador()
        self.assertEqual(c.alimentar(amostra(1, 0, tiros=1, arma=("weapon_awp", 5, 200.0))), [])

    def test_noclip_fica_fora(self):
        # Noclip (bind no Alt) gera 800+ u/s: classificar isso poluiria o resultado.
        c = Classificador()
        self.assertEqual(c.alimentar(amostra(1, 800, D, tiros=1, movetype=7)), [])

    def test_limite_segue_a_arma(self):
        # Deagle (230) tem limite maior que a AK: 75 u/s é preciso com Deagle e impreciso com AK.
        c = Classificador()
        t, = c.alimentar(amostra(1, 75, tiros=1, arma=("weapon_deagle", 1, 230.0)))
        self.assertEqual(t.categoria, "parado")
        t, = Classificador().alimentar(amostra(1, 75, tiros=1))
        self.assertNotIn(t.categoria, {"parado", "bom"})


if __name__ == "__main__":
    unittest.main()
