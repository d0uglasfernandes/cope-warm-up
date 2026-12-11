"""Interface texts in en/pt/es (default: English). Choose with --lang en|pt|es; the choice is saved in
cope_warm_up_config.json and reused on the next runs."""
import json
import string
from pathlib import Path

CONFIG = Path(__file__).with_name("cope_warm_up_config.json")
LANGS = {"en": "English", "pt": "Português (BR)", "es": "Español"}
_COL = {code: i for i, code in enumerate(LANGS)}

# key: (en, pt, es). Category/swap keys inside the code and the CSVs stay in Portuguese (data format).
TEXTS = {
    # shot categories (classificador.CATEGORIAS)
    "cat_parado": ("STOPPED", "PARADO", "QUIETO"),
    "cat_bom": ("GOOD", "BOM", "BUENO"),
    "cat_cedo": ("TOO SOON", "CEDO", "ANTICIPADO"),
    "cat_andando": ("MOVING", "ANDANDO", "MOVIÉNDOSE"),
    "cat_passou": ("OVERSHOT", "PASSOU DO PONTO", "SE PASÓ"),
    "ms_lost": ("{ms} ms lost", "{ms} ms perdidos", "{ms} ms perdidos"),
    "above": ("{v} u/s above", "{v} u/s acima", "{v} u/s por encima"),
    # cs2mem.py / sessao.py / motor.py
    "cs2_not_running": ("cs2.exe is not running", "cs2.exe não está rodando", "cs2.exe no se está ejecutando"),
    "not_insecure": ("CS2 open WITHOUT -insecure — refusing to attach (VAC risk). "
                     "Close CS2 and launch it with the -insecure launch option.",
                     "CS2 aberto SEM -insecure — recusando anexar (risco de VAC). "
                     "Feche o CS2 e abra com a launch option -insecure.",
                     "CS2 abierto SIN -insecure — se rechaza la conexión (riesgo de VAC). "
                     "Cierra CS2 y ábrelo con la opción de lanzamiento -insecure."),
    "cant_open": ("could not open cs2.exe (pid {pid}) for reading", "não consegui abrir cs2.exe (pid {pid}) para leitura",
                  "no se pudo abrir cs2.exe (pid {pid}) para lectura"),
    "cs2_loading": ("CS2 still loading (client.dll/engine2.dll missing)",
                    "CS2 ainda carregando (client.dll/engine2.dll ausentes)",
                    "CS2 todavía cargando (faltan client.dll/engine2.dll)"),
    "csv_columns": ("columns of {path} differ from the current ones — rename the old file",
                    "colunas de {path} diferentes das atuais — renomeie o arquivo antigo",
                    "las columnas de {path} difieren de las actuales — renombra el archivo antiguo"),
    "stale_punch": ("WARNING: {n} spray bullets with a stale punch base — their deviation is unreliable",
                    "AVISO: {n} balas de spray com base do punch velha — desvio delas não confiável",
                    "AVISO: {n} balas de spray con base del punch vieja — su desviación no es confiable"),
    "diagnostics": ("lost ticks: {lost} · shots detected: {mag} by magazine / {sf} by m_iShotsFired",
                    "ticks perdidos: {lost} · tiros detectados: {mag} pelo pente / {sf} por m_iShotsFired",
                    "ticks perdidos: {lost} · disparos detectados: {mag} por cargador / {sf} por m_iShotsFired"),
    "old_offsets": ("WARNING: offsets from build {ours}, game on build {game} — run update_offsets.py",
                    "AVISO: offsets do build {ours}, jogo no build {game} — rode update_offsets.py",
                    "AVISO: offsets de la build {ours}, juego en la build {game} — ejecuta update_offsets.py"),
    "cs2_closed": ("CS2 closed", "CS2 fechado", "CS2 cerrado"),
    "recording_map": ("● RECORDING · {map}", "● GRAVANDO · {map}", "● GRABANDO · {map}"),
    # overlay.py
    "spray_detail": ("{rifle} · {n} bullets · worst bullet {b} ({d}°)", "{rifle} · {n} balas · pior bala {b} ({d}°)",
                     "{rifle} · {n} balas · peor bala {b} ({d}°)"),
    "session_saved": ("session saved: {csv} · {raw}", "sessão gravada: {csv} · {raw}", "sesión guardada: {csv} · {raw}"),
    "save_error": ("ERROR saving: {err}", "ERRO ao gravar: {err}", "ERROR al guardar: {err}"),
    "recording_shots": ("● RECORDING · {n} shots", "● GRAVANDO · {n} tiros", "● GRABANDO · {n} disparos"),
    "result_hint": ("RESULT · F10 back to live", "RESULTADO · F10 volta ao vivo", "RESULTADO · F10 vuelve al vivo"),
    "f10_start": ("F10 to start", "F10 para iniciar", "F10 para empezar"),
    "swap": ("A↔D SWAP", "TROCA A↔D", "CAMBIO A↔D"),
    "swap_early": ("{ms} ms with no key", "{ms} ms sem tecla", "{ms} ms sin tecla"),
    "swap_late": ("{ms} ms with A+D", "{ms} ms com A+D", "{ms} ms con A+D"),
    "pct_accurate": ("{pct}% ACCURATE", "{pct}% PRECISOS", "{pct}% PRECISOS"),
    "result_line": ("{n} first shots ({total} total) · {dur} · avg time lost {lost}",
                    "{n} primeiros tiros ({total} no total) · {dur} · tempo perdido médio {lost}",
                    "{n} primeros disparos ({total} en total) · {dur} · tiempo perdido medio {lost}"),
    "swaps_n": ("A↔D SWAPS · {n}", "TROCAS A↔D · {n}", "CAMBIOS A↔D · {n}"),
    "weapon_limit": ("{weapon} · limit {limit}", "{weapon} · limite {limit}", "{weapon} · límite {limit}"),
    "moving": ("✕ MOVING", "✕ ANDANDO", "✕ MOVIÉNDOSE"),
    "over_limit": ("{n} over limit", "{n} acima do limite", "{n} sobre el límite"),
    "no_sprays": ("no rifle sprays", "sem sprays de rifle", "sin sprays de rifle"),
    "attached_overlay": ("attached to CS2 · map {map} · F10 starts/ends the session · Ctrl+C quits",
                         "anexado ao CS2 · mapa {map} · F10 inicia/encerra a sessão · Ctrl+C sai",
                         "conectado a CS2 · mapa {map} · F10 inicia/termina la sesión · Ctrl+C sale"),
    # treino.py (console)
    "spray_line": ("  SPRAY {rifle} · {n} bullets · compensation {c} · max deviation {d}° on bullet {b} (recoil {k}°)",
                   "  SPRAY {rifle} · {n} balas · compensação {c} · desvio máx {d}° na bala {b} (coice {k}°)",
                   "  SPRAY {rifle} · {n} balas · compensación {c} · desviación máx {d}° en la bala {b} (retroceso {k}°)"),
    "summary_header": ("\n=== session ended · {map} · {n} first shots ({total} total) · {pct}% accurate ===",
                       "\n=== sessão encerrada · {map} · {n} primeiros tiros ({total} no total) · {pct}% precisos ===",
                       "\n=== sesión terminada · {map} · {n} primeros disparos ({total} en total) · {pct}% precisos ==="),
    "avg_lost": ("  avg time lost ({good}): {ms} ms", "  tempo perdido médio ({good}): {ms} ms",
                 "  tiempo perdido medio ({good}): {ms} ms"),
    "spray_summary": ("  spray {rifle} compensation {c} · {sprays} sprays · {bullets} bullets",
                      "  spray {rifle} compensação {c} · {sprays} sprays · {bullets} balas",
                      "  spray {rifle} compensación {c} · {sprays} sprays · {bullets} balas"),
    "swap_avg": (", avg {ms} ms", ", méd {ms} ms", ", media {ms} ms"),
    "swaps_summary": ("  A↔D swaps: {n} · {parts}", "  trocas A↔D: {n} · {parts}", "  cambios A↔D: {n} · {parts}"),
    "saved_console": ("  saved: {csv} · {raw}\nF10 to start a new session\n",
                      "  gravado: {csv} · {raw}\nF10 para iniciar nova sessão\n",
                      "  guardado: {csv} · {raw}\nF10 para empezar una nueva sesión\n"),
    "attached_console": ("attached to CS2 · map {map}\nF10 to start · Ctrl+C quits\n",
                         "anexado ao CS2 · mapa {map}\nF10 para iniciar · Ctrl+C sai\n",
                         "conectado a CS2 · mapa {map}\nF10 para empezar · Ctrl+C sale\n"),
    "shot_ignored": ("  (shot ignored · movetype {mt}, not walking normally)",
                     "  (tiro ignorado · movetype {mt}, não está andando normal)",
                     "  (disparo ignorado · movetype {mt}, no está caminando normal)"),
    "swap_console": ("    swap {tipo} {ms} ms", "    troca {tipo} {ms} ms", "    cambio {tipo} {ms} ms"),
}


def load_config():
    return json.loads(CONFIG.read_text(encoding="utf-8")) if CONFIG.exists() else {}


lang = "en"


def set_lang(code):
    global lang
    lang = code if code in LANGS else "en"


def lang_from_argv(argv):
    """--lang xx na linha de comando troca o idioma e salva para as próximas execuções."""
    if "--lang" not in argv:
        return
    i = argv.index("--lang")
    code = argv[i + 1] if i + 1 < len(argv) else ""
    if code not in LANGS:
        raise SystemExit(f"--lang: use {' | '.join(LANGS)}")
    set_lang(code)
    CONFIG.write_text(json.dumps({**load_config(), "lang": code}), encoding="utf-8")


def t(key, **kw):
    return TEXTS[key][_COL[lang]].format(**kw)


def num(x, decimals=0):
    """Número com a vírgula/ponto decimal do idioma."""
    s = f"{x:.{decimals}f}"
    return s if lang == "en" else s.replace(".", ",")


def placeholders(text):
    return {name for _, name, _, _ in string.Formatter().parse(text) if name}


set_lang(load_config().get("lang", "en"))
