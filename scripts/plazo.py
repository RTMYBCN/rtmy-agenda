"""Plazo de selección de la agenda semanal.

Regla: mínimo 24 h desde el envío REAL del correo, con el cierre en horario diurno de Barcelona
(Europe/Madrid). Si 24 h después cae de noche (antes de DIA_DESDE o desde DIA_HASTA), el cierre
pasa a las DIA_DESDE de la franja diurna siguiente.

Todo el cálculo es puro (sin red ni reloj) para poder probarlo: se pasan los instantes como argumento.
"""
from datetime import datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

TZ = ZoneInfo("Europe/Madrid")
MIN_HORAS = 24
DIA_DESDE = time(9, 0)    # primera hora diurna
DIA_HASTA = time(21, 0)   # desde aquí es de noche


def cierre(envio: datetime) -> datetime:
    """Devuelve el cierre (aware, Europe/Madrid) a partir del instante real de envío (aware)."""
    if envio.tzinfo is None:
        raise ValueError("el envío debe incluir zona horaria")
    # Las 24 h se suman en UTC (tiempo absoluto); sumarlas en hora local daría 23 h o 25 h en el cambio de hora.
    base = (envio.astimezone(timezone.utc) + timedelta(hours=MIN_HORAS)).astimezone(TZ)
    hora = base.time()
    if DIA_DESDE <= hora < DIA_HASTA:
        return base
    if hora < DIA_DESDE:
        return base.replace(hour=DIA_DESDE.hour, minute=0, second=0, microsecond=0)
    siguiente = base + timedelta(days=1)
    return siguiente.replace(hour=DIA_DESDE.hour, minute=0, second=0, microsecond=0)


def iso_utc(dt: datetime) -> str:
    """Forma única de guardar el plazo (UTC, ISO 8601), para correo, issue y tarea."""
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def cabe_antes_de_semana(limite: datetime, lunes: datetime) -> bool:
    """True si el cierre llega antes del lunes de la semana de la agenda (00:00 Madrid)."""
    inicio = lunes.replace(tzinfo=TZ) if lunes.tzinfo is None else lunes.astimezone(TZ)
    return limite < inicio.replace(hour=0, minute=0, second=0, microsecond=0)


def estado(ahora: datetime, limite: datetime, hay_seleccion_valida: bool, ya_publicada: bool) -> str:
    """Decisión de la ejecución del viernes. Nunca concluye «sin selección» antes del cierre.

    - "publicada"  : ya se publicó esta semana (no repetir).
    - "esperar"    : antes del cierre; no comentar ni publicar.
    - "publicar"   : tras el cierre y con una selección válida recogida dentro del plazo.
    - "sin_seleccion": tras el cierre y sin selección válida (tokens ambiguos o ninguna respuesta).
    """
    if ya_publicada:
        return "publicada"
    if ahora < limite:
        return "esperar"
    return "publicar" if hay_seleccion_valida else "sin_seleccion"
