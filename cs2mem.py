"""Leitura SOMENTE-LEITURA da memória do cs2.exe — jogador local, ao vivo (cópia enxuta do cs2mem do Cope).

Recusa anexar se o CS2 não foi aberto com -insecure (PRD §5). Nenhuma escrita, nenhuma injeção.
"""
import json
from pathlib import Path

import psutil
import pymem
import pymem.process

from i18n import t

PROCESS_QUERY_INFORMATION = 0x0400
PROCESS_VM_READ = 0x0010
OFFSETS = Path(__file__).with_name("offsets.json")
ENTITY_STRIDE = 0x70  # tamanho de CEntityIdentity no entity list (confirmado no build 14201, no Cope)


class NotInsecure(RuntimeError):
    pass


class CS2:
    def __init__(self):
        proc = next((p for p in psutil.process_iter(["name", "cmdline"])
                     if (p.info["name"] or "").lower() == "cs2.exe"), None)
        if proc is None:
            raise RuntimeError(t("cs2_not_running"))
        if "-insecure" not in [a.lower() for a in proc.info["cmdline"]]:
            raise NotInsecure(t("not_insecure"))

        # Handle só de leitura, sem SeDebugPrivilege (o padrão do pymem pede acesso total).
        self.pm = pymem.Pymem()
        self.pm.process_id = proc.pid
        self.pm.process_handle = pymem.process.open(
            proc.pid, debug=False, process_access=PROCESS_QUERY_INFORMATION | PROCESS_VM_READ)
        if not self.pm.process_handle:
            raise RuntimeError(t("cant_open", pid=proc.pid))

        o = json.loads(OFFSETS.read_text(encoding="utf-8"))
        self.build = o["info"]["build_number"]
        self.off = o["offsets"]
        self.cls = o["client_dll"]
        client = pymem.process.module_from_name(self.pm.process_handle, "client.dll")
        engine = pymem.process.module_from_name(self.pm.process_handle, "engine2.dll")
        if not client or not engine:
            raise RuntimeError(t("cs2_loading"))
        self.client, self.engine = client.lpBaseOfDll, engine.lpBaseOfDll

    # --- primitivas ---
    def u64(self, a): return self.pm.read_ulonglong(a)
    def u32(self, a): return self.pm.read_uint(a)
    def i32(self, a): return self.pm.read_int(a)
    def f32(self, a): return self.pm.read_float(a)
    def vec(self, a, n=3): return [self.f32(a + 4 * i) for i in range(n)]
    def field(self, cls, name): return self.cls[cls]["fields"][name]

    def alive(self):
        return psutil.pid_exists(self.pm.process_id)

    def game_build(self):
        return self.i32(self.engine + self.off["engine2.dll"]["dwBuildNumber"])

    def entity(self, index):
        elist = self.u64(self.client + self.off["client.dll"]["dwEntityList"])
        chunk = self.u64(elist + 0x10 + 8 * (index >> 9))
        return self.u64(chunk + ENTITY_STRIDE * (index & 0x1FF)) if chunk else 0

    def ticks(self):
        """(serverTickCount, clientTickCount) do network game client. Qual usar ao vivo = fase 1."""
        e = self.off["engine2.dll"]
        ngc = self.u64(self.engine + e["dwNetworkGameClient"])
        return (self.i32(ngc + e["dwNetworkGameClient_serverTickCount"]),
                self.i32(ngc + e["dwNetworkGameClient_clientTickCount"]))

    def local_pawn(self):
        return self.u64(self.client + self.off["client.dll"]["dwLocalPlayerPawn"])

    def view_angles(self):
        """(pitch, yaw) da câmera local."""
        return self.vec(self.client + self.off["client.dll"]["dwViewAngles"], 2)

    def weapon(self, pawn):
        """(entidade, vdata) da arma em mão; (0, 0) se nenhuma.
        vdata = ponteiro em m_nSubclassID + 8 (a confirmar na fase 1 pelo nome/m_flMaxSpeed)."""
        ws = self.u64(pawn + self.field("C_BasePlayerPawn", "m_pWeaponServices"))
        h = self.u32(ws + self.field("CPlayer_WeaponServices", "m_hActiveWeapon")) if ws else 0
        if not h or h == 0xFFFFFFFF:
            return 0, 0
        w = self.entity(h & 0x7FFF)
        return (w, self.u64(w + self.field("C_BaseEntity", "m_nSubclassID") + 8)) if w else (0, 0)

    def weapon_name(self, vdata):
        p = self.u64(vdata + self.field("CCSWeaponBaseVData", "m_szName"))
        return self.pm.read_bytes(p, 64).split(b"\0")[0].decode("ascii", "replace") if p else "?"

    def weapon_type(self, vdata):
        """CSWeaponType: 0 faca, 1 pistola, 2 SMG, 3 rifle, 4 escopeta, 5 sniper, 6 metralhadora, ..."""
        return self.i32(vdata + self.field("CCSWeaponBaseVData", "m_WeaponType"))

    def weapon_max_speed(self, vdata, scoped):
        """m_flMaxSpeed é um par (normal, com mira); o 2º só difere em armas com zoom (AUG/SG)."""
        return self.f32(vdata + self.field("CCSWeaponBaseVData", "m_flMaxSpeed") + (4 if scoped else 0))

    def map_name(self):
        """Nome curto do mapa (ex.: de_mirage). Ponteiro em dwGlobalVars+0x188 (confirmado no build 14201)."""
        gv = self.u64(self.client + self.off["client.dll"]["dwGlobalVars"])
        p = self.u64(gv + 0x188) if gv else 0
        return self.pm.read_bytes(p, 64).split(b"\0")[0].decode("ascii", "replace") if p else "?"
