"""Fase 1 — sonda ao vivo: lê o jogador local a cada tick e grava tudo em CSV.

    .venv/Scripts/python sonda.py
Console: resumo ~4x/s + uma linha por tiro. Ctrl+C encerra e imprime o resumo da sessão.
CSV (uma linha por tick) em sonda/sonda_<data>.csv — entrada do plota_spray.py.

Critérios da fase 1 (PRD §7): platô correndo de AK = 215; m_flMaxSpeed AK/Deagle = 215/230;
pente de 30 = 30 tiros; ponto efetivo do spray desenha o padrão da AK (plota_spray.py).
"""
import csv
import ctypes
import math
import sys
import time
from collections import defaultdict
from datetime import datetime
from pathlib import Path

import pymem.exception

from cs2mem import CS2

# Bits de m_nButtons (padrão Source 2; confirmar aqui na fase 1 — o hex cru também vai pro CSV).
KEYS = {"FIRE": 1 << 0, "JUMP": 1 << 1, "DUCK": 1 << 2, "W": 1 << 3, "S": 1 << 4,
        "A": 1 << 9, "D": 1 << 10, "ATK2": 1 << 11, "RELOAD": 1 << 13, "WALK": 1 << 16}
OUT = Path(__file__).with_name("sonda")

COLS = ["t", "stick", "ctick", "pawn", "vx", "vy", "vz", "speed", "buttons", "keys",
        "weapon", "max_speed", "scoped", "walking", "clip", "shots_fired", "recoil_f", "recoil_i",
        "pitch", "yaw",
        "pp_tick", "pp_interp", "pp_p", "pp_y", "pp_r", "ppv_p", "ppv_y", "ppv_r",
        "up_tick", "up_p", "up_y", "up_r", "cam_p", "cam_y", "cam_r",
        "shot"]


def sample(cs, F):
    """Uma leitura completa do jogador local (dict com as colunas de COLS, exceto t/shot)."""
    stick, ctick = cs.ticks()
    s = {"stick": stick, "ctick": ctick}
    pawn = cs.local_pawn()
    s["pawn"] = pawn
    if not pawn:
        return s
    vx, vy, vz = cs.vec(pawn + F("C_BaseEntity", "m_vecAbsVelocity"))
    ms = cs.u64(pawn + F("C_BasePlayerPawn", "m_pMovementServices"))
    buttons = cs.u64(ms + F("CPlayer_MovementServices", "m_nButtons") + 8) if ms else 0  # +0 = vtable
    w, vdata = cs.weapon(pawn)
    s.update(vx=vx, vy=vy, vz=vz, speed=math.hypot(vx, vy), buttons=hex(buttons),
             keys="".join(k + " " for k, bit in KEYS.items() if buttons & bit).strip(),
             weapon=cs.weapon_name(vdata) if vdata else "",
             max_speed=cs.f32(vdata + F("CCSWeaponBaseVData", "m_flMaxSpeed")) if vdata else "",
             scoped=cs.pm.read_bool(pawn + F("C_CSPlayerPawn", "m_bIsScoped")),
             walking=cs.pm.read_bool(pawn + F("C_CSPlayerPawn", "m_bIsWalking")),
             clip=cs.i32(w + F("C_BasePlayerWeapon", "m_iClip1")) if w else "",
             shots_fired=cs.i32(pawn + F("C_CSPlayerPawn", "m_iShotsFired")),
             recoil_f=cs.f32(w + F("C_CSWeaponBase", "m_flRecoilIndex")) if w else "",
             recoil_i=cs.i32(w + F("C_CSWeaponBase", "m_iRecoilIndex")) if w else "")
    s["pitch"], s["yaw"] = cs.view_angles()
    # Candidatos a aim punch (qual é o certo = fase 1, via plota_spray.py).
    aps = cs.u64(pawn + F("C_CSPlayerPawn", "m_pAimPunchServices"))
    if aps:
        A = "CCSPlayer_AimPunchServices"
        s["pp_tick"] = cs.i32(aps + F(A, "m_predictableBaseTick"))
        s["pp_interp"] = cs.f32(aps + F(A, "m_predictableBaseTickInterpAmount"))
        s["pp_p"], s["pp_y"], s["pp_r"] = cs.vec(aps + F(A, "m_predictableBaseAngle"))
        s["ppv_p"], s["ppv_y"], s["ppv_r"] = cs.vec(aps + F(A, "m_predictableBaseAngleVel"))
        s["up_tick"] = cs.i32(aps + F(A, "m_unpredictableBaseTick"))
        s["up_p"], s["up_y"], s["up_r"] = cs.vec(aps + F(A, "m_unpredictableBaseAngle"))
    cam = cs.u64(pawn + F("C_BasePlayerPawn", "m_pCameraServices"))
    if cam:
        s["cam_p"], s["cam_y"], s["cam_r"] = cs.vec(cam + F("CPlayer_CameraServices", "m_vecCsViewPunchAngle"))
    return s


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ctypes.windll.winmm.timeBeginPeriod(1)  # sleep(0.001) de verdade ~1 ms, não ~15 ms
    cs = CS2()
    F = cs.field
    print(f"offsets build {cs.build} · jogo build {cs.game_build()}")
    if cs.build != cs.game_build():
        print("AVISO: offsets de outro build — rode update_offsets.py")

    OUT.mkdir(exist_ok=True)
    path = OUT / f"sonda_{datetime.now():%Y%m%d_%H%M%S}.csv"
    f = path.open("w", newline="", encoding="utf-8")
    out = csv.DictWriter(f, COLS, extrasaction="ignore")
    out.writeheader()
    print(f"gravando {path}\nCtrl+C encerra\n")

    t0 = time.perf_counter()
    prev = None
    last_print = 0.0
    n_samples = skipped = 0
    shots_clip = shots_sf = 0  # tiros pela queda do pente vs pelos incrementos de m_iShotsFired
    plateau = defaultdict(float)  # maior velocidade horizontal por arma
    try:
        while True:
            try:
                s = sample(cs, F)
            except pymem.exception.MemoryReadError:
                time.sleep(0.001)
                continue
            if prev is not None and s["stick"] == prev["stick"]:
                time.sleep(0.001)
                continue
            now = time.perf_counter() - t0
            s["t"] = round(now, 4)
            s["shot"] = 0
            if prev is not None:
                d = s["stick"] - prev["stick"]
                if d > 1:
                    skipped += d - 1
                same_weapon = s.get("weapon") and s.get("weapon") == prev.get("weapon")
                if same_weapon and isinstance(s["clip"], int) and isinstance(prev["clip"], int) \
                        and 0 < prev["clip"] - s["clip"] <= 3:  # queda grande = troca/recarga, não tiro
                    s["shot"] = prev["clip"] - s["clip"]
                    shots_clip += s["shot"]
                if s.get("shots_fired", 0) > prev.get("shots_fired", 0):
                    shots_sf += s["shots_fired"] - prev["shots_fired"]
            if s.get("weapon"):
                plateau[s["weapon"]] = max(plateau[s["weapon"]], s["speed"])
            out.writerow(s)
            n_samples += 1

            if s["shot"]:
                print(f"  TIRO tick {s['stick']} · {s['weapon']} · {s['speed']:.0f} u/s · "
                      f"shotsFired {s['shots_fired']} · pente {s['clip']} · recoil {s['recoil_f']:.2f} · "
                      f"ang ({s['pitch']:.2f},{s['yaw']:.2f}) · pp ({s.get('pp_p', 0):.2f},{s.get('pp_y', 0):.2f}) "
                      f"up ({s.get('up_p', 0):.2f},{s.get('up_y', 0):.2f}) cam ({s.get('cam_p', 0):.2f},{s.get('cam_y', 0):.2f})",
                      flush=True)
            if now - last_print >= 0.25:
                last_print = now
                if s["pawn"]:
                    print(f"tick {s['stick']}/{s['ctick']} · {s['speed']:6.1f} u/s · max {s['max_speed']} · "
                          f"{s['weapon']} · [{s['keys']}] {s['buttons']} · scoped {s['scoped']:d} walk {s['walking']:d} · "
                          f"tiros {shots_clip}/{shots_sf} · ticks perdidos {skipped}", flush=True)
                else:
                    print(f"tick {s['stick']} · sem jogador local", flush=True)
            prev = s
    except KeyboardInterrupt:
        pass
    finally:
        f.close()
        ctypes.windll.winmm.timeEndPeriod(1)
    print(f"\n{n_samples} amostras · {skipped} ticks perdidos · tiros: {shots_clip} (pente) / {shots_sf} (m_iShotsFired)")
    for w, v in sorted(plateau.items()):
        print(f"  maior velocidade com {w}: {v:.1f} u/s")
    print(f"CSV: {path}")


if __name__ == "__main__":
    main()
