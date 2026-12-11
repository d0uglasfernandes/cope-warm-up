"""Fase 1 — desenha o ponto efetivo do spray mais longo de um CSV da sonda, para cada candidato a aim punch.

    .venv/Scripts/python plota_spray.py [sonda/sonda_X.csv]   (padrão: CSV mais recente)

Ponto efetivo = ângulos de visão + 2 × punch (PRD §3.3), relativo à 1ª bala, em graus.
Valores lidos na amostra ANTERIOR ao tiro (o tick do tiro já traz o coice daquele tiro).
Sem compensar, o candidato certo desenha o padrão da AK (sobe reto ~9 balas, depois zigue-zague).
"""
import csv
import sys
from pathlib import Path

import pyqtgraph as pg
from PySide6 import QtWidgets

RECOIL_SCALE = 2.0
BURST_GAP_TICKS = 20  # ~0,3 s a 64 tick
CANDIDATES = {"pp (predictableBaseAngle)": ("pp_p", "pp_y"),
              "up (unpredictableBaseAngle)": ("up_p", "up_y"),
              "cam (m_vecCsViewPunchAngle)": ("cam_p", "cam_y")}


def sprays(rows):
    """Listas de (linha do tiro, linha anterior), agrupadas por rajada da mesma arma."""
    out, cur = [], []
    for prev, r in zip(rows, rows[1:]):
        if int(r["shot"] or 0) <= 0:
            continue
        if cur and (int(r["stick"]) - int(cur[-1][0]["stick"]) > BURST_GAP_TICKS or r["weapon"] != cur[-1][0]["weapon"]):
            out.append(cur)
            cur = []
        cur.append((r, prev))
    if cur:
        out.append(cur)
    return out


def points(spray, kp, ky):
    """(x, y) em graus relativos à 1ª bala; x positivo = direita, y positivo = cima."""
    pts = [(float(p["yaw"]) + RECOIL_SCALE * float(p[ky] or 0), float(p["pitch"]) + RECOIL_SCALE * float(p[kp] or 0))
           for _, p in spray]
    y0, p0 = pts[0]
    return [-(y - y0) for y, _ in pts], [-(p - p0) for _, p in pts]  # yaw cresce p/ esquerda; pitch negativo = cima


def main():
    csvs = sorted(Path(__file__).with_name("sonda").glob("*.csv"), key=lambda p: p.stat().st_mtime)
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else csvs[-1]
    with path.open(encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    all_sprays = sprays(rows)
    if not all_sprays:
        sys.exit(f"nenhum tiro em {path}")
    spray = max(all_sprays, key=len)
    print(f"{path.name}: {len(all_sprays)} rajadas; maior = {len(spray)} balas de {spray[0][0]['weapon']} "
          f"(tick {spray[0][0]['stick']}..{spray[-1][0]['stick']})")

    app = QtWidgets.QApplication(sys.argv)
    win = pg.GraphicsLayoutWidget(title=f"spray — {path.name}")
    win.resize(1500, 600)
    for name, (kp, ky) in CANDIDATES.items():
        x, y = points(spray, kp, ky)
        plot = win.addPlot(title=name)
        plot.setAspectLocked(True)
        plot.showGrid(x=True, y=True, alpha=0.3)
        plot.plot(x, y, pen=pg.mkPen(150, 150, 150), symbol="o", symbolSize=6)
        for i, (xi, yi) in enumerate(zip(x, y), 1):
            label = pg.TextItem(str(i), anchor=(0, 1))
            label.setPos(xi, yi)
            plot.addItem(label)
        print(f"  {name}: extensão x {min(x):.2f}..{max(x):.2f}° · y {min(y):.2f}..{max(y):.2f}°")
    win.show()
    app.exec()


if __name__ == "__main__":
    main()
