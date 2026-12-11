"""Testes da compensação do spray (PRD §3.3) com sprays sintéticos.

    .venv\\Scripts\\python -m unittest -v
Modelo (sonda, fase 3): cada bala sobe o aim punch PASSO (pitch negativo = cima) → coice (ponto efetivo sem puxar) sobe 2 × PASSO.
A base do punch (m_predictableBaseAngle) só é regravada no tick do tiro, com o punch real daquele instante;
entre tiros fica congelada. Puxar perfeito = visão em −2 × punch no momento de cada tiro; forca = fração disso.
"""
import unittest

from classificador import MOVETYPE_WALK, Amostra, Classificador
from spray import Spray, distancia, resumo

AK = ("weapon_ak47", 3, 215.0)
DEAGLE = ("weapon_deagle", 1, 230.0)
PERIODO = 6  # ~600 balas/min a 64 tick
PASSO = 0.5  # graus de punch por bala


def am(tick, tiros=0, pitch=0.0, yaw=0.0, punch_p=0.0, arma=AK, punch_tick=None):
    nome, tipo, vmax = arma
    return Amostra(tick, 0.0, 0.0, 0, nome, tipo, vmax, MOVETYPE_WALK, tiros,
                   pitch=pitch, yaw=yaw, punch_p=punch_p, punch_tick=punch_tick)


def gerar_spray(tick, balas, compensa_ate=99, forca=1.0, arma=AK, yaw=0.0, base_velha=0.0, atraso_base=0):
    """Amostras de um spray a partir de `tick`, parado. Puxa a mira certinho nas `compensa_ate` primeiras
    balas (forca 1 = exato, 2 = puxa o dobro) e depois congela. base_velha = base que sobrou do spray anterior (vale até a 1ª bala).
    atraso_base = ticks que a base gravada está atrasada no tick do tiro (só para o aviso de base velha).
    Devolve (amostras, próximo tick, base que fica congelada no fim)."""
    seq = [am(tick, 0, 0.0, yaw, base_velha, arma)]  # mira já no alvo antes do 1º tiro
    tick += 1
    punch = view = 0.0
    for k in range(balas):
        seq.append(am(tick, 1, view, yaw, punch, arma, punch_tick=tick - atraso_base))  # base = punch real
        base, tick = punch, tick + 1
        punch -= PASSO  # coice desta bala: só aparece na base do próximo tiro
        if k < compensa_ate:
            view = -2 * forca * punch
        for _ in range(PERIODO - 1):
            seq.append(am(tick, 0, view, yaw, base, arma))
            tick += 1
    return seq, tick, base


def rodar(seq):
    """Pipeline do treino.py: Classificador → Spray. Devolve (todos os Tiros, sprays fechados, Spray)."""
    clas, spr, tiros, fechados = Classificador(), Spray(), [], []
    for a in seq:
        ts = clas.alimentar(a)
        f = spr.alimentar(a, ts)
        tiros += ts
        if f:
            fechados.append(f)
    return tiros, fechados, spr


PARADO = [am(1000 + i) for i in range(40)]
PAUSA = 30  # ticks ≈ 0,47 s > 0,3 s


def com_pausa(*sprays):
    """Sprays separados por pausa; a base do punch do fim de um spray fica congelada até o próximo."""
    seq, tick, base = list(PARADO), 1040, 0.0
    for kw in sprays:
        s, tick, base = gerar_spray(tick, base_velha=base, **kw)
        seq += s + [am(tick + i, punch_p=base) for i in range(PAUSA)]
        tick += PAUSA
    return seq


def comp(tiros):
    return resumo(tiros)["weapon_ak47"]["compensacao"]


class Compensacao(unittest.TestCase):
    def test_sem_puxar_e_zero_e_o_coice_e_o_proprio_desvio(self):
        # Critério da fase 3: spray na parede sem puxar → baixa. O coice sai do punch, sem tabela da arma.
        tiros, _, _ = rodar(com_pausa(dict(balas=30, compensa_ate=0)))
        self.assertEqual([round(t.desvio, 6) for t in tiros[:4]], [0, 1, 2, 3])
        self.assertTrue(all(abs(t.coice - t.desvio) < 1e-6 for t in tiros))
        self.assertEqual(comp(tiros), 0)

    def test_spray_curto_sem_puxar_nao_ganha_nada_de_graca(self):
        # Ao vivo (fase 3): com limite fixo de 1,5° um spray de 5 balas sem puxar dava 50%, porque o coice das
        # primeiras balas da AK é pequeno. A compensação mede contra o coice real de cada bala.
        tiros, _, _ = rodar(com_pausa(dict(balas=5, compensa_ate=0)))
        self.assertEqual(comp(tiros), 0)

    def test_puxando_perfeito_e_100(self):
        # Critério da fase 3: controlando → alta.
        tiros, _, _ = rodar(com_pausa(dict(balas=30)))
        self.assertTrue(all(t.desvio < 1e-6 for t in tiros))
        self.assertEqual(comp(tiros), 100)

    def test_puxar_demais_tambem_e_desvio(self):
        # Puxar 1,5× deixa meio coice para baixo: 50%. Puxar 3× passaria de "nada" — fica em 0, não negativo.
        tiros, _, _ = rodar(com_pausa(dict(balas=10, forca=1.5)))
        self.assertAlmostEqual(comp(tiros), 50)
        tiros, _, _ = rodar(com_pausa(dict(balas=10, forca=3.0)))
        self.assertEqual(comp(tiros), 0)

    def test_grafico_mostra_onde_o_controle_quebrou(self):
        # Puxa nas 10 primeiras e larga: desvio zero até a bala 11, depois cresce colado ao coice.
        tiros, _, _ = rodar(com_pausa(dict(balas=30, compensa_ate=10)))
        r = resumo(tiros)["weapon_ak47"]
        self.assertLess(r["desvio_por_bala"][11], 1e-6)
        self.assertGreater(r["desvio_por_bala"][12], 0)
        self.assertEqual(r["coice_por_bala"][30], 29)
        self.assertAlmostEqual(r["compensacao"], 100 * (1 - sum(range(1, 20)) / sum(range(1, 30))))

    def test_base_velha_do_spray_anterior_nao_contamina_a_1a_bala(self):
        # Bug ao vivo (fase 3): lendo a amostra anterior ao tiro, a 1ª bala herdava a base congelada do fim
        # do spray anterior (~5°) e a referência inteira saía ~10° do lugar. Puxando perfeito tem que dar 100%.
        tiros, fechados, _ = rodar(com_pausa(dict(balas=30, compensa_ate=0), dict(balas=30)))
        self.assertEqual(len(fechados), 2)
        self.assertTrue(all(t.desvio < 1e-6 for t in fechados[1]))

    def test_aviso_quando_a_base_nao_foi_regravada_no_tiro(self):
        # Se um patch mudar o momento em que a base é gravada, o desvio fica errado: tem que avisar, não calar.
        _, _, spr = rodar(com_pausa(dict(balas=5, atraso_base=3)))
        self.assertEqual(spr.base_velha, 5)
        _, _, spr = rodar(com_pausa(dict(balas=5, atraso_base=1)))  # sonda: base às vezes 1 tick à frente/atrás
        self.assertEqual(spr.base_velha, 0)


class Agrupamento(unittest.TestCase):
    def test_pausa_abre_spray_novo_com_referencia_nova(self):
        # Depois da pausa a mira foi para outro alvo (yaw 30): o 2º spray não pode medir contra o 1º.
        tiros, fechados, _ = rodar(com_pausa(dict(balas=5), dict(balas=5, yaw=30.0)))
        self.assertEqual([len(f) for f in fechados], [5, 5])
        self.assertEqual({t.spray for t in fechados[1]}, {2})
        self.assertEqual([t.bala for t in fechados[1]], [1, 2, 3, 4, 5])
        self.assertTrue(all(t.desvio < 1e-6 for t in tiros))

    def test_spray_de_2_balas_fica_fora(self):
        # Tap/burst curto não é spray: não entra na compensação nem é anunciado.
        tiros, fechados, _ = rodar(com_pausa(dict(balas=2, compensa_ate=0)))
        self.assertEqual(fechados, [])
        self.assertEqual(resumo(tiros), {})

    def test_pistola_nao_entra_no_spray(self):
        tiros, fechados, _ = rodar(com_pausa(dict(balas=10, arma=DEAGLE)))
        self.assertEqual(len(tiros), 10)  # continua no counter-strafe
        self.assertTrue(all(t.spray is None and t.desvio is None and t.coice is None for t in tiros))
        self.assertEqual((fechados, resumo(tiros)), ([], {}))

    def test_yaw_da_volta_em_180(self):
        self.assertAlmostEqual(distancia((0, 179.9), (0, -179.9)), 0.2, places=6)


if __name__ == "__main__":
    unittest.main()
