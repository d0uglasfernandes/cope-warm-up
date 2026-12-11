"""Fases 2–3 — treino no console: cada 1º tiro de rajada impresso com a categoria, cada spray de rifle com a
compensação do coice, cada troca A↔D (PERFECT/EARLY/LATE); F10 inicia/encerra a sessão. Gráfico de desvio por bala: plota_desvio.py.

    .venv\\Scripts\\python treino.py
Fora da sessão (aquecimento) os tiros aparecem mas nada é gravado.
Ctrl+C encerra (salva a sessão se estiver gravando).
"""
import ctypes
import sys
import time

from classificador import CATEGORIAS
from cs2mem import CS2
from i18n import lang_from_argv, t
from motor import VK_F10, Motor, Tecla
from spray import RIFLES, compensacao
from troca import TIPOS

def rotulo(categoria):
    return t(f"cat_{categoria}")


def linha_tiro(tiro, gravando):
    if tiro.categoria == "bom":
        detalhe = t("ms_lost", ms=f"{tiro.perdido_ms:.0f}")
    elif tiro.categoria == "parado":
        detalhe = f"{tiro.velocidade:.0f} u/s"
    else:
        detalhe = t("above", v=f"{tiro.acima:.0f}")
    marca = "●" if gravando else " "
    return (f"{marca} {rotulo(tiro.categoria):<15} · {detalhe:<16} · {tiro.arma.removeprefix('weapon_')} · "
            f"{tiro.velocidade:.0f}/{tiro.limite:.0f} u/s · [{tiro.teclas}] · tick {tiro.tick}")


def linha_spray(f):
    c = compensacao(f)
    pior = max(f, key=lambda t: t.desvio)
    return t("spray_line", rifle=RIFLES[f[0].arma], n=len(f), c="—" if c is None else f"{c:.0f}%",
             d=f"{pior.desvio:.2f}", b=pior.bala, k=f"{max(x.coice for x in f):.2f}")


def imprimir_resumo(s):
    r = s.resumo()
    print(t("summary_header", map=s.mapa, n=r["n"], total=len(s.tiros), pct=f"{r['pct_preciso']:.0f}"))
    for c in CATEGORIAS:
        print(f"  {rotulo(c):<15} {r['contagem'][c]:>4}  {r['pct'][c]:5.1f}%")
    if r["perdido_medio_ms"] is not None:
        print(t("avg_lost", good=rotulo("bom"), ms=f"{r['perdido_medio_ms']:.0f}"))
    for arma, x in r["spray"].items():
        c = "—" if x["compensacao"] is None else f"{x['compensacao']:5.1f}%"
        print(t("spray_summary", rifle=f"{RIFLES[arma]:<8}", c=c, sprays=x["sprays"], bullets=x["balas"]))
    rt = r["trocas"]
    if rt["n"]:
        partes = [f"{tipo.upper()} {rt[tipo]['n']} ({rt[tipo]['pct']:.0f}%"
                  + (t("swap_avg", ms=f"{rt[tipo]['media_ms']:.0f}") if tipo != "perfect" and rt[tipo]["media_ms"] else "")
                  + ")"
                  for tipo in TIPOS]
        print(t("swaps_summary", n=rt["n"], parts=" · ".join(partes)))


def encerrar(motor):
    sessao, resumo_csv, brutos = motor.encerrar()
    imprimir_resumo(sessao)
    print(t("saved_console", csv=resumo_csv, raw=brutos), flush=True)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    lang_from_argv(sys.argv)
    ctypes.windll.winmm.timeBeginPeriod(1)  # sleep(0.001) de verdade ~1 ms
    cs = CS2()
    if cs.build != cs.game_build():
        print(t("old_offsets", ours=cs.build, game=cs.game_build()))
    motor, f10 = Motor(cs), Tecla(VK_F10)
    print(t("attached_console", map=cs.map_name()), flush=True)
    try:
        while True:
            if f10.apertou():
                if motor.sessao is None:
                    print(f"\n{t('recording_map', map=motor.iniciar().mapa)}\n", flush=True)
                else:
                    encerrar(motor)

            r = motor.passo()
            if r is None:
                if not cs.alive():
                    print(t("cs2_closed"))
                    break
                time.sleep(0.001)
                continue
            a, tiros, fechado, trocas = r
            if a.tiros and a.movetype != 2:  # não some em silêncio: mostra o que foi ignorado
                print(t("shot_ignored", mt=a.movetype), flush=True)
            if fechado:
                print(linha_spray(fechado), flush=True)
            for x in trocas:
                print(t("swap_console", tipo=f"{x.tipo.upper():<7}", ms=f"{x.ms:5.1f}"), flush=True)
            for tiro in tiros:
                if tiro.primeiro:
                    print(linha_tiro(tiro, motor.sessao is not None), flush=True)
    except KeyboardInterrupt:
        pass
    finally:
        ctypes.windll.winmm.timeEndPeriod(1)
        if motor.sessao:
            encerrar(motor)
        print("\n".join(motor.diagnostico()))


if __name__ == "__main__":
    main()
