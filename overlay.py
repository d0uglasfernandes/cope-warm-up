"""Fase 4 — overlay ao vivo do cope-warm-up (PRD §3.4/§3.6). Entrada principal.

    .venv\\Scripts\\python overlay.py
CS2 com -insecure, janela sem borda. F10: inicia a sessão → encerra e mostra o resultado → volta ao ao vivo.
Ctrl+C no console sai (salva a sessão se estiver gravando). Visual copiado do overlay do Cope.
"""
import ctypes
import ctypes.wintypes as wt
import math
import os
import sys
import threading
import time
from collections import deque

import numpy as np
import pyqtgraph as pg
from PySide6 import QtCore, QtGui, QtWidgets

import i18n
from classificador import CATEGORIAS, FRACAO_LIMITE, TICK_S, TIPOS_COUNTER_STRAFE
from cs2mem import CS2
from motor import VK_F10, Motor, Tecla
from spray import RIFLES, compensacao
from treino import rotulo
from troca import TIPOS as TIPOS_TROCA

# Escala do overlay inteiro em tempo real: Alt+roda do mouse sobre ele (não persiste). Layout abaixo é na escala 1.
ESCALA, ESCALA_MIN, ESCALA_MAX, ESCALA_PASSO = 0.7, 0.4, 1.5, 0.05
VK_MENU = 0x12  # Alt

# --- layout (px), igual ao Cope ---
W, H = 880, 330
PANEL_Y = 104                # acima disto: teclado flutuando sem fundo
GRAPH_Y = PANEL_Y + 96       # abaixo do bloco de status
STATUS_W = 300               # bloco de status à direita
KEY, WIDE, GAP = 30, 50, 6   # tecla, tecla larga (WALK/DUCK/JUMP), espaço
BOTTOM_MARGIN = 110          # px acima da borda inferior do CS2
DRAG_THRESHOLD = 4
Y_MAX = 260
FONT = "Bahnschrift"

HIST_S = 3                       # gráfico: só o passado, "agora" na borda direita
HIST_TICKS = round(HIST_S / TICK_S)
ROTULO_S = 1.5                   # duração do rótulo grande

# Bits de m_nButtons. W/A/S/D/WALK/DUCK/M1 confirmados ao vivo (fases 1–2); JUMP e M2 = padrão do Source 2, a conferir.
KEYS = [("W", 0x8), ("A", 0x200), ("S", 0x10), ("D", 0x400),
        ("WALK", 0x10000), ("DUCK", 0x4), ("JUMP", 0x2), ("M1", 0x1), ("M2", 0x800)]
LIME, RED, ORANGE, YELLOW = "#8fd14f", "#ff5243", "#f0a04b", "#ffd54a"
GREEN, GRAY, PURPLE = "#3ddc84", "#8a8a8a", "#b07cff"
COR_CAT = {"parado": GRAY, "bom": GREEN, "cedo": YELLOW, "andando": RED, "passou": PURPLE}
COR_TROCA = {"perfect": GREEN, "early": YELLOW, "late": ORANGE}
TROCA_S = 3  # última troca A↔D fica visível por isto
CORES_RIFLE = [ORANGE, "#50a0e6", GREEN, YELLOW, PURPLE]


def _key_rects():
    """Teclas em layout de teclado: W / A S D / WALK DUCK JUMP, mouse à direita de A S D. Centralizado em W."""
    wide_row = 3 * WIDE + 2 * GAP
    letters = 3 * KEY + 2 * GAP
    x0 = (W - (wide_row + 16 + 2 * KEY + GAP)) / 2
    y0 = (PANEL_Y - 3 * KEY - 2 * GAP) / 2
    lx = x0 + (wide_row - letters) / 2
    step = KEY + GAP
    r = {"W": QtCore.QRectF(lx + step, y0, KEY, KEY)}
    for i, k in enumerate("ASD"):
        r[k] = QtCore.QRectF(lx + i * step, y0 + step, KEY, KEY)
    for i, k in enumerate(("WALK", "DUCK", "JUMP")):
        r[k] = QtCore.QRectF(x0 + i * (WIDE + GAP), y0 + 2 * step, WIDE, KEY)
    mx = x0 + wide_row + 16
    r["M1"] = QtCore.QRectF(mx, y0 + step, KEY, KEY)
    r["M2"] = QtCore.QRectF(mx + step, y0 + step, KEY, KEY)
    return r


KEY_RECTS = _key_rects()


def font(px, weight=QtGui.QFont.DemiBold, spacing=0.0):
    f = QtGui.QFont(FONT)
    f.setPixelSize(px)
    f.setWeight(weight)
    if spacing:
        f.setLetterSpacing(QtGui.QFont.AbsoluteSpacing, spacing)
    return f


num = i18n.num  # vírgula ou ponto decimal conforme o idioma


# --- estado compartilhado entre a thread de leitura e a UI ---
class Estado:
    def __init__(self):
        self.lock = threading.Lock()
        self.hist = deque(maxlen=HIST_TICKS + 1)  # (tick, velocidade, limite ou nan)
        self.tiros = deque()                      # (tick, velocidade, categoria) — todos, não só o 1º
        self.atual = None                         # última Amostra (teclas, arma, velocidade)
        self.rotulo = None                        # (título, detalhe, cor, expira em time.monotonic())
        self.troca = None                         # (Troca, expira em time.monotonic())
        self.modo = "livre"                       # livre | gravando | resultado
        self.n_tiros = 0
        self.resultado = None                     # (resumo, nº de tiros, duração s, arquivo de tiros)
        self.aviso = ""


def rotulo_tiro(t):
    if t.categoria == "bom":
        detalhe = i18n.t("ms_lost", ms=f"{t.perdido_ms:.0f}")
    elif t.categoria == "parado":
        detalhe = f"{t.velocidade:.0f} u/s"
    else:
        detalhe = i18n.t("above", v=f"{t.acima:.0f}")
    return rotulo(t.categoria), detalhe, COR_CAT[t.categoria], time.monotonic() + ROTULO_S


def rotulo_spray(f):
    c = compensacao(f)
    pior = max(f, key=lambda t: t.desvio)
    cor = GRAY if c is None else GREEN if c >= 70 else YELLOW if c >= 40 else RED
    return (f"SPRAY {'—' if c is None else f'{c:.0f}%'}",
            i18n.t("spray_detail", rifle=RIFLES[f[0].arma], n=len(f), b=pior.bala, d=num(pior.desvio, 1)),
            cor, time.monotonic() + ROTULO_S)


def thread_leitura(motor, est, parar):
    """Uma amostra por tick (PRD §4), F10 e sessão. Ao parar (Ctrl+C ou CS2 fechado) salva a sessão aberta."""
    ctypes.windll.winmm.timeBeginPeriod(1)
    f10 = Tecla(VK_F10)
    try:
        while not parar.is_set():
            if f10.apertou():
                alternar(motor, est)
            r = motor.passo()
            if r is None:
                if not motor.cs.alive():
                    print(i18n.t("cs2_closed"), flush=True)
                    break
                time.sleep(0.001)
                continue
            a, tiros, fechado, trocas = r
            limite = (a.vel_max * FRACAO_LIMITE if a.tipo_arma in TIPOS_COUNTER_STRAFE and a.vel_max > 0
                      else math.nan)
            primeiro = next((t for t in tiros if t.primeiro), None)
            with est.lock:
                est.atual = a
                est.hist.append((a.tick, a.velocidade, limite))
                est.tiros.extend((t.tick, t.velocidade, t.categoria) for t in tiros)
                while est.tiros and est.tiros[0][0] < a.tick - HIST_TICKS:
                    est.tiros.popleft()
                if fechado:
                    est.rotulo = rotulo_spray(fechado)
                if primeiro:
                    est.rotulo = rotulo_tiro(primeiro)
                if trocas:
                    est.troca = (trocas[-1], time.monotonic() + TROCA_S)
                if motor.sessao:
                    est.n_tiros = len(motor.sessao.tiros)
    finally:
        if motor.sessao:
            encerrar(motor, est)
        print("\n".join(motor.diagnostico()), flush=True)
        ctypes.windll.winmm.timeEndPeriod(1)


def alternar(motor, est):
    """F10: livre → gravando → resultado → livre (PRD §6)."""
    if est.modo == "livre":
        s = motor.iniciar()
        with est.lock:
            est.modo, est.n_tiros, est.aviso = "gravando", 0, ""
        print(i18n.t("recording_map", map=s.mapa), flush=True)
    elif est.modo == "gravando":
        encerrar(motor, est)
    else:
        with est.lock:
            est.modo, est.resultado = "livre", None


def encerrar(motor, est):
    sessao = motor.sessao
    try:
        _, resumo_csv, brutos = motor.encerrar()
        aviso = ""
        print(i18n.t("session_saved", csv=resumo_csv, raw=brutos), flush=True)
    except (RuntimeError, OSError) as e:  # ex.: sessoes.csv com colunas antigas, arquivo aberto no Excel
        brutos, aviso = None, i18n.t("save_error", err=e)
        print(aviso, flush=True)
    dur = time.time() - sessao.inicio.timestamp()
    with est.lock:
        est.modo, est.aviso = "resultado", aviso
        est.resultado = (sessao.resumo(), len(sessao.tiros), dur, brutos.name if brutos else "—")


# --- janela do CS2 (Win32) ---
user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32


def cs2_client_rect():
    """(x, y, w, h) da área cliente do CS2 em pixels físicos, ou None se fechada/minimizada."""
    hwnd = user32.FindWindowW(None, "Counter-Strike 2")
    if not hwnd or user32.IsIconic(hwnd):
        return None
    r = wt.RECT()
    user32.GetClientRect(hwnd, ctypes.byref(r))
    p = wt.POINT(0, 0)
    user32.ClientToScreen(hwnd, ctypes.byref(p))
    return p.x, p.y, r.right, r.bottom


def novo_plot(parent, geom):
    plot = pg.PlotWidget(parent, background=None)
    plot.setGeometry(*geom)
    plot.setStyleSheet("background: transparent; border: none;")  # senão o viewport pinta fundo opaco
    plot.setAttribute(QtCore.Qt.WA_TransparentForMouseEvents)     # clique no gráfico também arrasta
    plot.setMouseEnabled(False, False)
    plot.hideButtons()
    for nome in ("bottom", "left"):
        ax = plot.getAxis(nome)
        ax.enableAutoSIPrefix(False)
        ax.setPen(pg.mkPen(255, 255, 255, 50))
        ax.setTextPen(GRAY)
        ax.setStyle(tickFont=font(9, QtGui.QFont.Normal))
    return plot


class Overlay(QtWidgets.QWidget):
    def __init__(self, est, leitura):
        # Recebe o mouse (arrastável), mas WindowDoesNotAcceptFocus (WS_EX_NOACTIVATE) mantém o foco no CS2.
        super().__init__(None, QtCore.Qt.FramelessWindowHint | QtCore.Qt.WindowStaysOnTopHint
                         | QtCore.Qt.Tool | QtCore.Qt.WindowDoesNotAcceptFocus)
        self.setAttribute(QtCore.Qt.WA_TranslucentBackground)
        self.setAttribute(QtCore.Qt.WA_ShowWithoutActivating)
        self.est, self.leitura = est, leitura
        self.snap = None  # o que o paintEvent desenha
        self.resultado_desenhado = None
        self.drag_offset = QtCore.QPoint(0, 0)  # não persiste
        self.drag_start = None

        # gráfico ao vivo: velocidade dos últimos HIST_S segundos, agora = 0 na borda direita
        self.plot = novo_plot(self, (0, GRAPH_Y, W, H - GRAPH_Y))
        self.plot.hideAxis("left")
        self.plot.getPlotItem().layout.setContentsMargins(6, 0, 6, 2)
        self.plot.setYRange(0, Y_MAX, padding=0)
        self.plot.setXRange(-HIST_S, 0, padding=0)
        self.plot.showGrid(x=True, alpha=0.12)
        self.plot.getAxis("bottom").setTickSpacing(1, 0.5)
        self.limit_curve = self.plot.plot(pen=pg.mkPen(255, 255, 255, 110, width=1, style=QtCore.Qt.DashLine),
                                          connect="finite")
        self.speed_curve = self.plot.plot(pen=pg.mkPen("w", width=1.6), connect="finite")
        self.over_curve = self.plot.plot(pen=pg.mkPen(ORANGE, width=2), connect="finite")
        self.shot_scatter = pg.ScatterPlotItem(size=8, pen=pg.mkPen(0, 0, 0, 160))
        self.plot.addItem(self.shot_scatter)

        # painel de resultado: desvio (cheio) e coice (tracejado) por bala, à direita do texto
        self.res_plot = novo_plot(self, (330, GRAPH_Y + 2, W - 336, H - GRAPH_Y - 4))
        self.res_plot.getPlotItem().layout.setContentsMargins(0, 4, 6, 0)
        self.res_plot.setLabel("left", "°", color=GRAY)
        self.res_plot.showGrid(x=True, y=True, alpha=0.12)
        self.res_plot.hide()

        self.timer = QtCore.QTimer(self, interval=15, timeout=self.tick)
        self.timer.start()
        self.plot_geoms = [(self.plot, (0, GRAPH_Y, W, H - GRAPH_Y)),
                           (self.res_plot, (330, GRAPH_Y + 2, W - 336, H - GRAPH_Y - 4))]
        self.set_escala(ESCALA)

    # --- escala (Alt+roda) ---
    def set_escala(self, s):
        self.escala = min(max(round(s, 2), ESCALA_MIN), ESCALA_MAX)
        self.setFixedSize(round(W * self.escala), round(H * self.escala))
        for plot, (x, y, w, h) in self.plot_geoms:
            plot.setGeometry(*(round(v * self.escala) for v in (x, y, w, h)))
            # cena do gráfico fica no tamanho da escala 1 e a view a estica: fontes/traços escalam junto
            pg.GraphicsView.setRange(plot, QtCore.QRectF(0, 0, w, h), padding=0)
        self.update()

    def wheelEvent(self, e):
        # Alt lido por GetAsyncKeyState (o foco é do CS2); com Alt o Qt entrega a roda como horizontal
        if not user32.GetAsyncKeyState(VK_MENU) & 0x8000:
            return
        d = e.angleDelta().y() or e.angleDelta().x()
        if d:
            self.set_escala(self.escala + (ESCALA_PASSO if d > 0 else -ESCALA_PASSO))

    # --- posição / arrasto ---
    def follow_cs2(self):
        r = cs2_client_rect()
        if r is None:
            self.hide()
            return False
        dpr = self.screen().devicePixelRatio() if self.screen() else 1.0
        x, y, w, h = (v / dpr for v in r)
        W_, H_ = self.width(), self.height()
        self.move(QtCore.QPoint(int(x + (w - W_) / 2), int(y + h - H_ - BOTTOM_MARGIN * self.escala))
                  + self.drag_offset)
        if not self.isVisible():
            self.show()
        return True

    def mousePressEvent(self, e):
        if e.button() == QtCore.Qt.LeftButton:
            self.drag_start = (e.globalPosition().toPoint(), self.drag_offset)

    def mouseMoveEvent(self, e):
        if self.drag_start:
            start, offset = self.drag_start
            delta = e.globalPosition().toPoint() - start
            if delta.manhattanLength() >= DRAG_THRESHOLD:
                self.drag_offset = offset + delta

    def mouseReleaseEvent(self, e):
        self.drag_start = None

    # --- dados ---
    def tick(self):
        if not self.leitura.is_alive():
            QtWidgets.QApplication.quit()
            return
        if not self.follow_cs2():
            return
        est = self.est
        with est.lock:
            hist, tiros = list(est.hist), list(est.tiros)
            snap = {"atual": est.atual, "rotulo": est.rotulo, "troca": est.troca, "modo": est.modo, "n": est.n_tiros,
                    "resultado": est.resultado, "aviso": est.aviso,
                    "limite": hist[-1][2] if hist else math.nan}
        self.snap = snap
        resultado = snap["modo"] == "resultado"
        self.plot.setVisible(not resultado)
        self.res_plot.setVisible(resultado)
        if resultado:
            if self.resultado_desenhado is not snap["resultado"]:
                self.desenhar_resultado(snap["resultado"][0])
                self.resultado_desenhado = snap["resultado"]
        elif hist:
            agora = hist[-1][0]
            t, sp, lim = (np.array(c, float) for c in zip(*hist))
            x = (t - agora) * TICK_S
            above = sp > lim  # NaN -> False
            near = above | np.r_[above[1:], False] | np.r_[False, above[:-1]]  # inclui vizinhos p/ ligar o trecho
            self.speed_curve.setData(x, sp)
            self.over_curve.setData(x, np.where(near, sp, np.nan))
            self.limit_curve.setData(x, lim)
            self.shot_scatter.setData(x=[(tk - agora) * TICK_S for tk, _, _ in tiros], y=[v for _, v, _ in tiros],
                                      brush=[COR_CAT[c] for _, _, c in tiros])
        self.update()

    def desenhar_resultado(self, resumo):
        self.res_plot.clear()
        for cor, (arma, x) in zip(CORES_RIFLE, resumo["spray"].items()):
            d, c = x["desvio_por_bala"], x["coice_por_bala"]
            self.res_plot.plot(list(c), list(c.values()), pen=pg.mkPen(cor, width=1, style=QtCore.Qt.DashLine))
            self.res_plot.plot(list(d), list(d.values()), pen=pg.mkPen(cor, width=2),
                               symbol="o", symbolSize=4, symbolBrush=cor, symbolPen=None)

    # --- desenho ---
    def paintEvent(self, e):
        p = QtGui.QPainter(self)
        p.scale(self.escala, self.escala)  # desenho todo em coordenadas da escala 1
        p.setRenderHint(QtGui.QPainter.Antialiasing)
        p.fillRect(QtCore.QRectF(0, PANEL_Y, W, H - PANEL_Y), QtGui.QColor(12, 12, 14, 175))
        s = self.snap
        a = s["atual"] if s else None
        for label, rect in KEY_RECTS.items():
            self.draw_key(p, label, rect, bool(a and a.botoes & dict(KEYS)[label]))
        if not s:
            return
        self.draw_indicador(p, s)
        if s["modo"] == "resultado":
            self.draw_resultado(p, *s["resultado"])
        else:
            self.draw_rotulo(p, s["rotulo"])
            self.draw_troca(p, s["troca"])
        if a:
            self.draw_status(p, a.velocidade, s["limite"], a.arma.removeprefix("weapon_") or "—")

    @staticmethod
    def draw_indicador(p, s):
        p.setFont(font(11, QtGui.QFont.Bold if s["modo"] == "gravando" else QtGui.QFont.Normal))
        if s["aviso"]:
            cor, texto = RED, s["aviso"]
        elif s["modo"] == "gravando":
            cor, texto = RED, i18n.t("recording_shots", n=s["n"])
        elif s["modo"] == "resultado":
            cor, texto = GRAY, i18n.t("result_hint")
        else:
            cor, texto = GRAY, i18n.t("f10_start")
        p.setPen(QtGui.QColor(cor))
        p.drawText(QtCore.QRectF(12, PANEL_Y + 4, W - STATUS_W - 40, 16),
                   QtCore.Qt.AlignLeft | QtCore.Qt.AlignVCenter, texto)

    @staticmethod
    def draw_rotulo(p, rotulo):
        """Rótulo grande do último 1º tiro (ou do spray que acabou), por ROTULO_S."""
        if not rotulo or time.monotonic() > rotulo[3]:
            return
        titulo, detalhe, cor, _ = rotulo
        p.setFont(font(34, QtGui.QFont.Bold, 1))
        p.setPen(QtGui.QColor(cor))
        p.drawText(QtCore.QRectF(12, PANEL_Y + 22, W - STATUS_W - 40, 44),
                   QtCore.Qt.AlignLeft | QtCore.Qt.AlignVCenter, titulo)
        p.setFont(font(14, QtGui.QFont.Normal))
        p.setPen(QtGui.QColor("#e0e0e0"))
        p.drawText(QtCore.QRectF(14, PANEL_Y + 66, W - STATUS_W - 40, 20),
                   QtCore.Qt.AlignLeft | QtCore.Qt.AlignVCenter, detalhe)

    @staticmethod
    def draw_troca(p, troca):
        """Última troca A↔D (regra do strafe-evaluation), entre o rótulo e o status."""
        if not troca or time.monotonic() > troca[1]:
            return
        x, AL = troca[0], QtCore.Qt.AlignLeft | QtCore.Qt.AlignVCenter
        p.setFont(font(10, QtGui.QFont.Normal, 1))
        p.setPen(QtGui.QColor(GRAY))
        p.drawText(QtCore.QRectF(380, PANEL_Y + 26, 160, 14), AL, i18n.t("swap"))
        p.setFont(font(20, QtGui.QFont.Bold, 1))
        p.setPen(QtGui.QColor(COR_TROCA[x.tipo]))
        p.drawText(QtCore.QRectF(380, PANEL_Y + 40, 160, 26), AL, x.tipo.upper())
        if x.tipo != "perfect":
            p.setFont(font(13, QtGui.QFont.Normal))
            p.setPen(QtGui.QColor("#e0e0e0"))
            p.drawText(QtCore.QRectF(380, PANEL_Y + 66, 160, 20), AL,
                       i18n.t("swap_early" if x.tipo == "early" else "swap_late", ms=num(x.ms)))

    @staticmethod
    def draw_resultado(p, r, n_total, dur, arquivo):
        """Painel do fim da sessão (PRD §3.4): no lugar do rótulo e do gráfico."""
        AL = QtCore.Qt.AlignLeft | QtCore.Qt.AlignVCenter
        AR = QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter
        p.setFont(font(26, QtGui.QFont.Bold, 1))
        p.setPen(QtGui.QColor("white"))
        p.drawText(QtCore.QRectF(12, PANEL_Y + 22, 400, 36), AL, i18n.t("pct_accurate", pct=f"{r['pct_preciso']:.0f}"))
        p.setFont(font(12, QtGui.QFont.Normal))
        p.setPen(QtGui.QColor("#e0e0e0"))
        m, sec = divmod(round(dur), 60)
        perdido = "—" if r["perdido_medio_ms"] is None else f"{r['perdido_medio_ms']:.0f} ms"
        p.drawText(QtCore.QRectF(14, PANEL_Y + 58, 380, 16), AL,
                   i18n.t("result_line", n=r["n"], total=n_total, dur=f"{m}:{sec:02d}", lost=perdido))
        p.setPen(QtGui.QColor(GRAY))
        p.setFont(font(10, QtGui.QFont.Normal))
        p.drawText(QtCore.QRectF(14, PANEL_Y + 74, 380, 14), AL, arquivo)

        # trocas A↔D
        rt = r["trocas"]
        p.setFont(font(10, QtGui.QFont.Normal, 1))
        p.setPen(QtGui.QColor(GRAY))
        p.drawText(QtCore.QRectF(400, PANEL_Y + 24, 150, 14), AL, i18n.t("swaps_n", n=rt["n"]))
        for i, tipo in enumerate(TIPOS_TROCA):
            x = rt[tipo]
            media = f" · {x['media_ms']:.0f} ms" if tipo != "perfect" and x["media_ms"] is not None else ""
            p.setFont(font(12, QtGui.QFont.Bold))
            p.setPen(QtGui.QColor(COR_TROCA[tipo]))
            p.drawText(QtCore.QRectF(400, PANEL_Y + 40 + 16 * i, 70, 16), AL, tipo.upper())
            p.setFont(font(12, QtGui.QFont.Normal))
            p.setPen(QtGui.QColor("#e0e0e0"))
            p.drawText(QtCore.QRectF(470, PANEL_Y + 40 + 16 * i, 90, 16), AL, f"{x['pct']:.0f}%{media}")

        # categorias
        y = GRAPH_Y + 8
        for c in CATEGORIAS:
            p.setFont(font(12, QtGui.QFont.Bold))
            p.setPen(QtGui.QColor(COR_CAT[c]))
            p.drawText(QtCore.QRectF(14, y, 130, 16), AL, rotulo(c))
            p.setFont(font(12, QtGui.QFont.Normal))
            p.setPen(QtGui.QColor("#e0e0e0"))
            p.drawText(QtCore.QRectF(140, y, 70, 16), AR, f"{r['contagem'][c]} · {r['pct'][c]:.0f}%")
            y += 18
        # compensação por rifle (cor = curva do mini-gráfico)
        y = GRAPH_Y + 8
        for cor, (arma, x) in zip(CORES_RIFLE, r["spray"].items()):
            p.setFont(font(12, QtGui.QFont.Bold))
            p.setPen(QtGui.QColor(cor))
            p.drawText(QtCore.QRectF(222, y, 100, 16), AL, RIFLES[arma])
            comp = "—" if x["compensacao"] is None else f"{x['compensacao']:.0f}%"
            p.setFont(font(20, QtGui.QFont.Bold))
            p.drawText(QtCore.QRectF(222, y + 16, 100, 24), AL, comp)
            p.setFont(font(10, QtGui.QFont.Normal))
            p.setPen(QtGui.QColor(GRAY))
            p.drawText(QtCore.QRectF(222, y + 40, 100, 14), AL, f"{x['sprays']} sprays")
            y += 58
            if y > H - 50:
                break
        if not r["spray"]:
            p.setFont(font(11, QtGui.QFont.Normal))
            p.setPen(QtGui.QColor(GRAY))
            p.drawText(QtCore.QRectF(222, GRAPH_Y + 8, 100, 40), AL | QtCore.Qt.TextWordWrap, i18n.t("no_sprays"))

    @staticmethod
    def draw_key(p, label, rect, on):
        p.setPen(QtCore.Qt.NoPen if on else QtGui.QPen(QtGui.QColor(255, 255, 255, 40), 1))
        p.setBrush(QtGui.QColor(LIME) if on else QtGui.QColor(28, 28, 30, 225))
        p.drawRoundedRect(rect, 3, 3)
        fg = QtGui.QColor("#132008") if on else QtGui.QColor("#d8d8d8")
        if label in ("M1", "M2"):
            Overlay.draw_mouse(p, rect, label == "M1", fg)
            return
        p.setPen(fg)
        p.setFont(font(11 if len(label) == 1 else 9, QtGui.QFont.Bold, 0.5))
        p.drawText(rect, QtCore.Qt.AlignCenter, label)

    @staticmethod
    def draw_mouse(p, rect, left, fg):
        """Ícone de mouse com o botão correspondente (esquerdo/direito) preenchido."""
        b = QtCore.QRectF(0, 0, 12, 18)
        b.moveCenter(rect.center())
        mid_y = b.top() + b.height() * 0.45
        cx = b.center().x()
        p.save()
        path = QtGui.QPainterPath()
        path.addRoundedRect(b, 6, 6)
        p.setClipPath(path)
        p.fillRect(QtCore.QRectF(b.left() if left else cx, b.top(), b.width() / 2, mid_y - b.top()), fg)
        p.restore()
        p.setPen(QtGui.QPen(fg, 1.2))
        p.setBrush(QtCore.Qt.NoBrush)
        p.drawRoundedRect(b, 6, 6)
        p.drawLine(QtCore.QPointF(cx, b.top()), QtCore.QPointF(cx, mid_y))
        p.drawLine(QtCore.QPointF(b.left(), mid_y), QtCore.QPointF(b.right(), mid_y))

    @staticmethod
    def draw_status(p, speed, limit, weapon):
        right, left = W - 16, W - 16 - STATUS_W
        has_limit = not math.isnan(limit)
        moving = has_limit and speed >= limit
        AL, AR, AC, AV = QtCore.Qt.AlignLeft, QtCore.Qt.AlignRight, QtCore.Qt.AlignCenter, QtCore.Qt.AlignVCenter

        p.setFont(font(11, QtGui.QFont.Normal))
        p.setPen(QtGui.QColor(GRAY))
        p.drawText(QtCore.QRectF(left, PANEL_Y + 4, STATUS_W, 16), AR | AV,
                   i18n.t("weapon_limit", weapon=weapon, limit=f"{limit:.0f}") if has_limit else weapon)

        p.setFont(font(44))
        p.setPen(QtGui.QColor(RED if moving else "white"))
        p.drawText(QtCore.QRectF(left, PANEL_Y + 20, STATUS_W - 34, 48), AR | AV, f"{speed:.0f}")
        p.setFont(font(10, QtGui.QFont.Normal, 1))
        p.setPen(QtGui.QColor(GRAY))
        p.drawText(QtCore.QRectF(right - 30, PANEL_Y + 20, 30, 42), AR | QtCore.Qt.AlignBottom, "U/S")

        if moving:
            p.setFont(font(14, QtGui.QFont.Bold, 1.5))
            p.setPen(QtGui.QColor(RED))
            p.drawText(QtCore.QRectF(left, PANEL_Y + 26, 160, 18), AL | AV, i18n.t("moving"))
            p.setFont(font(11, QtGui.QFont.Normal))
            p.setPen(QtGui.QColor("#e0e0e0"))
            p.drawText(QtCore.QRectF(left + 18, PANEL_Y + 46, 160, 16), AL | AV, i18n.t("over_limit", n=f"{speed - limit:.0f}"))

        # barra 0..velocidade máxima da arma; marca no limite (34%)
        bar_y = PANEL_Y + 74
        max_speed = limit / FRACAO_LIMITE if has_limit else Y_MAX
        p.fillRect(QtCore.QRectF(left, bar_y, STATUS_W, 5), QtGui.QColor(255, 255, 255, 45))
        p.fillRect(QtCore.QRectF(left, bar_y, STATUS_W * min(speed / max_speed, 1.0), 5),
                   QtGui.QColor(RED if moving else "white"))
        if has_limit:
            lx = left + STATUS_W * FRACAO_LIMITE
            p.fillRect(QtCore.QRectF(lx - 1, bar_y - 4, 2, 13), QtGui.QColor("white"))
            p.setFont(font(9, QtGui.QFont.Normal))
            p.setPen(QtGui.QColor("#cfcfcf"))
            p.drawText(QtCore.QRectF(lx - 20, bar_y + 9, 40, 12), AC, f"{limit:.0f}")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    i18n.lang_from_argv(sys.argv)
    cs = CS2()  # recusa sem -insecure
    if cs.build != cs.game_build():
        print(i18n.t("old_offsets", ours=cs.build, game=cs.game_build()))
    est, parar = Estado(), threading.Event()
    leitura = threading.Thread(target=thread_leitura, args=(Motor(cs), est, parar), name="leitura")

    # Ctrl+C / fechar o console: handler Win32 (o SIGINT do Python não é confiável com o loop do Qt).
    # Para a leitura, espera ela salvar a sessão aberta e sai.
    def ao_ctrl_c(_evento):
        parar.set()
        leitura.join(5)
        os._exit(0)

    handler = ctypes.WINFUNCTYPE(wt.BOOL, wt.DWORD)(ao_ctrl_c)
    kernel32.SetConsoleCtrlHandler(None, False)
    kernel32.SetConsoleCtrlHandler(handler, True)

    print(i18n.t("attached_overlay", map=cs.map_name()), flush=True)
    leitura.start()
    app = QtWidgets.QApplication(sys.argv)
    ov = Overlay(est, leitura)
    ov.follow_cs2()
    app.exec()
    parar.set()
    leitura.join(5)


if __name__ == "__main__":
    main()
