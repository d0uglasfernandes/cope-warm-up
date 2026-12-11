"""Fase 3 — gráfico do desvio médio por nº da bala (PRD §3.3), por rifle, a partir dos tiros brutos de uma sessão.

    .venv\\Scripts\\python plota_desvio.py [sessoes\\tiros_X.csv]   (padrão: sessão mais recente)

Linha cheia = desvio médio; tracejada = coice médio (o desvio se não puxasse). Onde a cheia encosta na
tracejada = onde o controle do spray quebra.
"""
import csv
import sys
from pathlib import Path
from types import SimpleNamespace

import pyqtgraph as pg
from PySide6 import QtWidgets

import spray
from sessao import PASTA, SEP

CORES = [(230, 90, 60), (80, 160, 230), (120, 200, 90), (230, 190, 60), (180, 110, 220)]


def ler(path):
    """Tiros com spray anotado, como objetos com .spray/.arma/.bala/.desvio/.coice (o que spray.py espera)."""
    with path.open(encoding="utf-8") as f:
        return [SimpleNamespace(spray=int(r["spray"]), arma=r["arma"], bala=int(r["bala"]),
                                desvio=float(r["desvio"].replace(",", ".")),
                                coice=float(r["coice"].replace(",", ".")))
                for r in csv.DictReader(f, delimiter=SEP) if r["spray"]]


def main():
    path = (Path(sys.argv[1]) if len(sys.argv) > 1
            else max(PASTA.glob("tiros_*.csv"), key=lambda p: p.stat().st_mtime, default=None))
    if path is None:
        sys.exit(f"nenhum tiros_*.csv em {PASTA}")
    r = spray.resumo(ler(path))
    if not r:
        sys.exit(f"{path.name}: nenhum spray de rifle com ≥ {spray.MIN_BALAS} balas")

    app = QtWidgets.QApplication(sys.argv)
    plot = pg.PlotWidget(title=f"desvio médio por bala — {path.name}")
    plot.resize(1000, 550)
    plot.addLegend()
    plot.showGrid(x=True, y=True, alpha=0.3)
    plot.setLabel("bottom", "nº da bala")
    plot.setLabel("left", "desvio médio (°)")
    for cor, (arma, x) in zip(CORES, r.items()):
        d, c = x["desvio_por_bala"], x["coice_por_bala"]
        comp = "—" if x["compensacao"] is None else f"{x['compensacao']:.0f}%"
        nome = f"{spray.RIFLES[arma]} · compensação {comp} · {x['sprays']} sprays"
        plot.plot(list(c), list(c.values()), pen=pg.mkPen(cor, width=1, style=pg.QtCore.Qt.DashLine),
                  name=f"{spray.RIFLES[arma]} · coice sem puxar")
        plot.plot(list(d), list(d.values()), pen=pg.mkPen(cor, width=2), symbol="o", symbolSize=6, symbolBrush=cor,
                  name=nome)
        print(nome)
    plot.show()
    app.exec()


if __name__ == "__main__":
    main()
