"""Interpreta la respuesta con números a la lista de eventos (correo o comentario).

Admite comas, espacios, barras, punto y coma, «y» / «e» como separadores: "1, 4 7", "17/20", "1 y 4".
NO parte tokens pegados: "1720" puede ser 17+20, 1+7+20… y se marca como ambiguo, no se reparte.
Un número fuera del rango del listado también se marca, no se descarta en silencio.

Resultado:
  ok=True  → numeros = selección completa y sin dudas.
  ok=False → motivo + ambiguos/fuera_de_rango: nada se publica hasta que Leo lo aclare.
"""
import re

SEPARADORES = re.compile(r"[\s,;/.]+")
PALABRAS_SEP = {"y", "e"}


def parsear(texto: str, validos: set[int]) -> dict:
    numeros: set[int] = set()
    ambiguos: list[str] = []
    fuera: list[str] = []
    for tok in SEPARADORES.split(texto or ""):
        if not tok or tok.lower() in PALABRAS_SEP:
            continue
        if tok.isdigit():
            if len(tok) > 2:
                ambiguos.append(tok)          # pegado: no se sabe cómo partirlo
            elif int(tok) in validos:
                numeros.add(int(tok))
            else:
                fuera.append(tok)
        elif re.search(r"\d", tok):
            ambiguos.append(tok)              # p. ej. "3-5", "12:30", "4a"
        # palabras sin dígitos (gracias, hola…) se ignoran
    if ambiguos or fuera:
        motivo = "tokens ambiguos" if ambiguos else "números fuera del listado"
        return {"ok": False, "numeros": sorted(numeros), "ambiguos": ambiguos, "fuera_de_rango": fuera,
                "motivo": motivo}
    if not numeros:
        return {"ok": False, "numeros": [], "ambiguos": [], "fuera_de_rango": [], "motivo": "sin números"}
    return {"ok": True, "numeros": sorted(numeros), "ambiguos": [], "fuera_de_rango": [], "motivo": ""}
