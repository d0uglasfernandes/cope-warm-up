"""Sessão de treino (PRD §3.4/§3.5): acumula tiros, resume e grava sessoes.csv + tiros brutos."""
import csv
import time
from datetime import datetime
from pathlib import Path

import i18n
import spray
import troca
from classificador import CATEGORIAS, PRECISAS

PASTA = Path(__file__).with_name("sessoes")
COLS_TIROS = ["tick", "arma", "velocidade", "limite", "teclas", "botoes", "categoria", "primeiro", "perdido_ms",
              "spray", "bala", "desvio", "coice"]
SEP = ";"  # formato do Excel em português: ';' entre colunas, vírgula decimal


def num(x, casas=1):
    """Número com vírgula decimal; None vira célula vazia."""
    return "" if x is None else f"{x:.{casas}f}".replace(".", ",")


class Sessao:
    def __init__(self, mapa):
        self.mapa = mapa
        self.inicio = datetime.now()
        self.t0 = time.perf_counter()  # relógio das trocas
        self.tiros = []
        self.trocas = []

    def adicionar(self, tiro):
        self.tiros.append(tiro)

    def resumo(self):
        """Só o 1º tiro de cada rajada entra (PRD §3.1)."""
        primeiros = [t for t in self.tiros if t.primeiro]
        n = len(primeiros)
        cont = {c: sum(t.categoria == c for t in primeiros) for c in CATEGORIAS}
        perdidos = [t.perdido_ms for t in primeiros if t.categoria == "bom"]
        return {
            "n": n,
            "contagem": cont,
            "pct": {c: 100 * cont[c] / n if n else 0.0 for c in CATEGORIAS},
            "pct_preciso": 100 * sum(cont[c] for c in PRECISAS) / n if n else 0.0,
            "perdido_medio_ms": sum(perdidos) / len(perdidos) if perdidos else None,
            "spray": spray.resumo(self.tiros),
            "trocas": troca.resumo(self.trocas),
        }

    def salvar(self):
        """Grava a linha em sessoes.csv e o arquivo de tiros brutos. Devolve os caminhos."""
        PASTA.mkdir(exist_ok=True)
        r = self.resumo()
        carimbo = f"{self.inicio:%Y%m%d_%H%M%S}"

        brutos = PASTA / f"tiros_{carimbo}.csv"
        with brutos.open("w", newline="", encoding="utf-8") as f:
            w = csv.writer(f, delimiter=SEP)
            w.writerow(COLS_TIROS)
            for t in self.tiros:
                w.writerow([t.tick, t.arma, num(t.velocidade), num(t.limite), t.teclas, hex(t.botoes),
                            t.categoria, int(t.primeiro), num(t.perdido_ms),
                            "" if t.spray is None else t.spray, "" if t.bala is None else t.bala, num(t.desvio, 2), num(t.coice, 2)])

        trocas_csv = PASTA / f"trocas_{carimbo}.csv"
        with trocas_csv.open("w", newline="", encoding="utf-8") as f:
            w = csv.writer(f, delimiter=SEP)
            w.writerow(["t_ms", "tipo", "ms"])
            for x in self.trocas:
                w.writerow([round((x.t - self.t0) * 1000), x.tipo, num(x.ms)])

        linha = {"data": f"{self.inicio:%Y-%m-%d %H:%M:%S}", "mapa": self.mapa,
                 "duracao_s": round((datetime.now() - self.inicio).total_seconds()),
                 "tiros": r["n"], "pct_preciso": num(r["pct_preciso"])}
        for c in CATEGORIAS:
            linha[f"n_{c}"] = r["contagem"][c]
            linha[f"pct_{c}"] = num(r["pct"][c])
        linha["perdido_medio_ms"] = num(r["perdido_medio_ms"])
        for arma in spray.RIFLES:  # colunas fixas: cabeçalho estável entre sessões
            linha[f"comp_{arma.removeprefix('weapon_')}"] = num(r["spray"].get(arma, {}).get("compensacao"))
        rt = r["trocas"]
        linha["trocas"] = rt["n"]
        for tipo in troca.TIPOS:
            linha[f"n_{tipo}"] = rt[tipo]["n"]
            linha[f"pct_{tipo}"] = num(rt[tipo]["pct"])
        linha["early_medio_ms"] = num(rt["early"]["media_ms"])
        linha["late_medio_ms"] = num(rt["late"]["media_ms"])
        linha["arquivo_tiros"] = brutos.name
        linha["arquivo_trocas"] = trocas_csv.name

        resumo_csv = PASTA / "sessoes.csv"
        novo = not resumo_csv.exists()
        if not novo:  # colunas mudaram (ex.: métrica nova) → não mistura no mesmo arquivo
            with resumo_csv.open(encoding="utf-8") as f:
                cab = next(csv.reader(f, delimiter=SEP), [])
            if cab != list(linha):
                raise RuntimeError(i18n.t("csv_columns", path=resumo_csv))  # "t" aqui é o tiro do laço acima
        with resumo_csv.open("a", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, list(linha), delimiter=SEP)
            if novo:
                w.writeheader()
            w.writerow(linha)
        return resumo_csv, brutos
