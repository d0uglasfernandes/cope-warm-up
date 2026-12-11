"""Núcleo sem UI: lê o jogo, classifica os tiros, acompanha os sprays, as trocas A↔D e a sessão.
Usado pelo treino.py (console) e pelo overlay.py (thread de leitura)."""
import ctypes
import queue
import threading
import time

from classificador import Classificador
from i18n import t
from leitor import Leitor
from sessao import Sessao
from spray import Spray
from troca import AvaliadorTroca

VK_F10 = 0x79
VK_A, VK_D = 0x41, 0x44  # binds padrão de andar
user32 = ctypes.windll.user32


class Tecla:
    """Borda de descida de uma tecla via GetAsyncKeyState (não consome a tecla do jogo)."""

    def __init__(self, vk):
        self.vk, self.antes = vk, False

    def apertou(self):
        agora = bool(user32.GetAsyncKeyState(self.vk) & 0x8000)
        borda = agora and not self.antes
        self.antes = agora
        return borda


def cs2_em_foco():
    return user32.GetForegroundWindow() == user32.FindWindowW(None, "Counter-Strike 2")


class Teclado(threading.Thread):
    """Lê A/D a cada ~1 ms e avalia as trocas. Os botões da memória vêm 1 vez por tick (15,6 ms): grosso demais
    para a janela de 1,6 ms do PERFECT. Só conta com o CS2 em foco (A/D digitado em outro programa não é treino)."""

    def __init__(self):
        super().__init__(name="teclado", daemon=True)
        self.fila = queue.SimpleQueue()

    def run(self):
        ctypes.windll.winmm.timeBeginPeriod(1)
        av, foco, prox_foco = AvaliadorTroca(), False, 0.0
        while True:
            t = time.perf_counter()
            if t >= prox_foco:
                agora_foco, prox_foco = cs2_em_foco(), t + 0.1
                if agora_foco and not foco:
                    av = AvaliadorTroca()  # estado anterior à perda de foco não vale
                foco = agora_foco
            if foco:
                troca = av.alimentar(t, bool(user32.GetAsyncKeyState(VK_A) & 0x8000),
                                     bool(user32.GetAsyncKeyState(VK_D) & 0x8000))
                if troca:
                    self.fila.put(troca)
            time.sleep(0.001)


class Motor:
    def __init__(self, cs):
        self.cs = cs
        self.leitor, self.clas, self.spr = Leitor(cs), Classificador(), Spray()
        self.sessao = None
        self.teclado = Teclado()
        self.teclado.start()

    def iniciar(self):
        self.sessao = Sessao(self.cs.map_name())
        return self.sessao

    def encerrar(self):
        """Grava a sessão aberta; devolve (sessão, sessoes.csv, tiros brutos)."""
        s, self.sessao = self.sessao, None
        return (s, *s.salvar())

    def passo(self):
        """Processa o tick novo: (amostra, tiros, spray que fechou ou None, trocas A↔D desde o último tick),
        ou None se o tick não mudou (as trocas esperam na fila)."""
        a = self.leitor.ler()
        if a is None:
            return None
        tiros = self.clas.alimentar(a)
        fechado = self.spr.alimentar(a, tiros)  # o spray anterior fecha antes dos tiros novos
        trocas = []
        while not self.teclado.fila.empty():
            trocas.append(self.teclado.fila.get())
        if self.sessao:
            for t in tiros:
                self.sessao.adicionar(t)
            self.sessao.trocas.extend(trocas)
        return a, tiros, fechado, trocas

    def diagnostico(self):
        """Linhas para o fim da execução (contagem de tiros por método, ticks perdidos, base do punch velha)."""
        out = []
        if self.spr.base_velha:
            out.append(t("stale_punch", n=self.spr.base_velha))
        c = self.leitor.contador
        out.append(t("diagnostics", lost=self.leitor.ticks_perdidos, mag=c.total_pente, sf=c.total_sf))
        return out
