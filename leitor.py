"""Lê o jogador local da memória e entrega uma Amostra por tick novo, com os tiros detectados nele."""
import pymem.exception

from classificador import Amostra


class ContadorTiros:
    """Balas disparadas por tick, por dois métodos: queda do pente (falha com munição infinita, que repõe
    o pente a cada tiro) e incremento de m_iShotsFired. Os dois podem ver a mesma bala em ticks vizinhos,
    então o tiro sai do maior TOTAL acumulado menos o já emitido — nunca da soma nem do máximo tick a tick."""

    def __init__(self):
        self.arma_ent = None  # troca de arma não conta como tiro
        self.pente = None
        self.shots_fired = 0
        self.total_pente = self.total_sf = self.emitidos = 0

    def atualizar(self, arma_ent, pente, shots_fired):
        mesma = arma_ent == self.arma_ent
        if mesma and pente is not None and self.pente is not None and 0 < self.pente - pente <= 3:
            self.total_pente += self.pente - pente  # queda grande = recarga/troca, não tiro
        if mesma and 0 < shots_fired - self.shots_fired <= 3:
            self.total_sf += shots_fired - self.shots_fired
        tiros = max(0, max(self.total_pente, self.total_sf) - self.emitidos)
        self.emitidos += tiros
        self.arma_ent, self.pente, self.shots_fired = arma_ent, pente, shots_fired
        return tiros


class Leitor:
    def __init__(self, cs):
        self.cs = cs
        self.F = cs.field
        self.tick = None
        self.ticks_perdidos = 0
        self.contador = ContadorTiros()

    def ler(self):
        """Amostra do tick atual, ou None se o tick não mudou / sem jogador / leitura falhou."""
        cs, F = self.cs, self.F
        try:
            tick, _ = cs.ticks()
            if tick == self.tick:
                return None
            pawn = cs.local_pawn()
            if not pawn:
                return None
            vx, vy, _ = cs.vec(pawn + F("C_BaseEntity", "m_vecAbsVelocity"))
            ms = cs.u64(pawn + F("C_BasePlayerPawn", "m_pMovementServices"))
            botoes = cs.u64(ms + F("CPlayer_MovementServices", "m_nButtons") + 8) if ms else 0  # +0 = vtable
            movetype = cs.pm.read_uchar(pawn + F("C_BaseEntity", "m_nActualMoveType"))  # m_MoveType fica 2 no noclip
            shots_fired = cs.i32(pawn + F("C_CSPlayerPawn", "m_iShotsFired"))
            pitch, yaw = cs.view_angles()
            aps = cs.u64(pawn + F("C_CSPlayerPawn", "m_pAimPunchServices"))
            AP = "CCSPlayer_AimPunchServices"
            punch_p, punch_y = cs.vec(aps + F(AP, "m_predictableBaseAngle"), 2) if aps else (0.0, 0.0)
            punch_tick = cs.i32(aps + F(AP, "m_predictableBaseTick")) if aps else None
            ent, vdata = cs.weapon(pawn)
            if vdata:
                scoped = cs.pm.read_bool(pawn + F("C_CSPlayerPawn", "m_bIsScoped"))
                arma, tipo, vel_max = cs.weapon_name(vdata), cs.weapon_type(vdata), cs.weapon_max_speed(vdata, scoped)
                pente = cs.i32(ent + F("C_BasePlayerWeapon", "m_iClip1"))
            else:
                arma, tipo, vel_max, pente = "", -1, 0.0, None
        except pymem.exception.MemoryReadError:
            return None

        if self.tick is not None and tick - self.tick > 1:
            self.ticks_perdidos += tick - self.tick - 1
        tiros = self.contador.atualizar(ent, pente, shots_fired)
        self.tick = tick
        return Amostra(tick, vx, vy, botoes, arma, tipo, vel_max, movetype, tiros,
                       pitch=pitch, yaw=yaw, punch_p=punch_p, punch_y=punch_y, punch_tick=punch_tick)
