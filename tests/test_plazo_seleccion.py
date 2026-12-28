"""Pruebas del plazo, del parseo de respuestas, del lector de correo y del envío (SMTP simulado).

Ejecutar: python3 -m unittest discover -s tests -v
No toca red, ni el buzón, ni GitHub, ni producción: SMTP y GitHub se sustituyen por dobles.
"""
import json
import os
import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import notify  # noqa: E402
import plazo  # noqa: E402
import read_mail_reply as rmr  # noqa: E402
import seleccion  # noqa: E402

UTC = timezone.utc
VALIDOS = list(range(1, 35))  # listado de 34 eventos (como el del 10/12)


def utc(*a):
    return datetime(*a, tzinfo=UTC)


class PlazoTests(unittest.TestCase):
    def test_envio_normal_jueves_0705_cierra_viernes_0900(self):
        # Jue 10/12 07:05 Madrid (CET = UTC+1) → +24 h = vie 07:05 → de noche → vie 09:00 Madrid = 08:00Z
        self.assertEqual(plazo.iso_utc(plazo.cierre(utc(2026, 12, 10, 6, 5))), "2026-12-11T08:00:00Z")

    def test_retraso_jueves_2234_madrid_pasa_a_sabado_0900(self):
        # Envío real: jue 10/12 22:34 Madrid (21:34Z) → +24 h = vie 22:34 (de noche) → sáb 12/12 09:00 Madrid
        self.assertEqual(plazo.iso_utc(plazo.cierre(utc(2026, 12, 10, 21, 34, 20))), "2026-12-12T08:00:00Z")

    def test_envio_diurno_cierra_exactamente_a_las_24h(self):
        # Jue 10/12 12:00 Madrid → vie 12:00 Madrid (diurno, sin ajuste)
        self.assertEqual(plazo.iso_utc(plazo.cierre(utc(2026, 12, 10, 11, 0))), "2026-12-11T11:00:00Z")

    def test_cambio_de_hora_primavera(self):
        # Sáb 28/03/2026 10:00 CET (09:00Z) → dom 29/03 11:00 CEST (el cambio de hora cae en medio) = 09:00Z
        self.assertEqual(plazo.iso_utc(plazo.cierre(utc(2026, 3, 28, 9, 0))), "2026-03-29T09:00:00Z")

    def test_cambio_de_hora_primavera_de_noche(self):
        # Sáb 28/03 21:30 CET (20:30Z) → dom 29/03 22:30 CEST = de noche → lun 30/03 09:00 CEST = 07:00Z
        self.assertEqual(plazo.iso_utc(plazo.cierre(utc(2026, 3, 28, 20, 30))), "2026-03-30T07:00:00Z")

    def test_cambio_de_hora_otono(self):
        # Sáb 24/10/2026 21:00 CEST (19:00Z) → dom 25/10 20:00 CET (cambio de hora) = 19:00Z, diurno
        self.assertEqual(plazo.iso_utc(plazo.cierre(utc(2026, 10, 24, 19, 0))), "2026-10-25T19:00:00Z")

    def test_cierre_antes_de_la_semana_se_detecta(self):
        lunes = datetime(2026, 12, 14, tzinfo=plazo.TZ)
        self.assertTrue(plazo.cabe_antes_de_semana(utc(2026, 12, 12, 8, 0), lunes))
        self.assertFalse(plazo.cabe_antes_de_semana(utc(2026, 12, 15, 8, 0), lunes))

    def test_estado_antes_del_cierre_nunca_concluye(self):
        limite = utc(2026, 12, 12, 8, 0)
        self.assertEqual(plazo.estado(utc(2026, 12, 11, 8, 42), limite, False, False), "esperar")
        self.assertEqual(plazo.estado(utc(2026, 12, 11, 8, 42), limite, True, False), "esperar")

    def test_estado_tras_cierre(self):
        limite = utc(2026, 12, 12, 8, 0)
        self.assertEqual(plazo.estado(utc(2026, 12, 12, 9, 0), limite, True, False), "publicar")
        self.assertEqual(plazo.estado(utc(2026, 12, 12, 9, 0), limite, False, False), "sin_seleccion")
        self.assertEqual(plazo.estado(utc(2026, 12, 12, 9, 0), limite, True, True), "publicada")

    def test_envio_sin_zona_horaria_falla(self):
        with self.assertRaises(ValueError):
            plazo.cierre(datetime(2026, 12, 10, 22, 34))


class SeleccionTests(unittest.TestCase):
    def test_formatos_validos(self):
        for txt, esperado in [
            ("1, 4, 7, 12", [1, 4, 7, 12]),
            ("1 4 7", [1, 4, 7]),
            ("17/20", [17, 20]),
            ("25/26", [25, 26]),
            ("1 y 4", [1, 4]),
            ("gracias, 3.", [3]),
            ("1;2", [1, 2]),
        ]:
            with self.subTest(txt=txt):
                r = seleccion.parsear(txt, set(VALIDOS))
                self.assertTrue(r["ok"], r)
                self.assertEqual(r["numeros"], esperado)

    def test_numeros_pegados_no_se_parten(self):
        for txt in ["1720", "2526"]:
            with self.subTest(txt=txt):
                r = seleccion.parsear(txt, set(VALIDOS))
                self.assertFalse(r["ok"])
                self.assertEqual(r["ambiguos"], [txt])
                self.assertEqual(r["numeros"], [])

    def test_fuera_de_rango_no_se_descarta_en_silencio(self):
        r = seleccion.parsear("3, 35", set(VALIDOS))
        self.assertFalse(r["ok"])
        self.assertEqual(r["fuera_de_rango"], ["35"])

    def test_rangos_y_horas_son_ambiguos(self):
        self.assertFalse(seleccion.parsear("3-5", set(VALIDOS))["ok"])
        self.assertFalse(seleccion.parsear("12:30", set(VALIDOS))["ok"])

    def test_sin_numeros(self):
        r = seleccion.parsear("gracias", set(VALIDOS))
        self.assertFalse(r["ok"])
        self.assertEqual(r["motivo"], "sin números")


def msg(fecha, msgid, cuerpo, dominio="ricetomeetyou.fun"):
    return {"fecha": fecha, "dominio": dominio, "refs": {msgid}, "cuerpo": cuerpo}


REG = {"semana": "2026-12-14", "msgid": "<agenda-1@ricetomeetyou.fun>",
       "enviado": "2026-12-10T21:34:20Z", "cierre": "2026-12-12T08:00:00Z"}


class LectorTests(unittest.TestCase):
    def test_respuesta_valida_con_barras_dentro_del_plazo(self):
        r = rmr.elegir_respuesta([msg(utc(2026, 12, 11, 11, 25), REG["msgid"], "17/20")], REG, VALIDOS)
        self.assertEqual((r["estado"], r["numeros"]), ("valida", [17, 20]))

    def test_numeros_pegados_piden_aclaracion_y_no_publican_parcial(self):
        r = rmr.elegir_respuesta([msg(utc(2026, 12, 11, 11, 25), REG["msgid"], "1720")], REG, VALIDOS)
        self.assertEqual(r["estado"], "ambiguo")
        self.assertEqual(r["tokens"], ["1720"])

    def test_otra_semana_con_los_mismos_numeros_se_ignora(self):
        otra = "<agenda-2@ricetomeetyou.fun>"
        r = rmr.elegir_respuesta([msg(utc(2026, 12, 11, 11, 25), otra, "17/20")], REG, VALIDOS)
        self.assertEqual(r["estado"], "sin_respuesta")

    def test_remitente_no_autorizado_se_ignora(self):
        r = rmr.elegir_respuesta([msg(utc(2026, 12, 11, 11, 25), REG["msgid"], "17/20", "gmail.com")], REG, VALIDOS)
        self.assertEqual(r["estado"], "sin_respuesta")

    def test_respuesta_despues_del_cierre_no_cuenta(self):
        r = rmr.elegir_respuesta([msg(utc(2026, 12, 12, 8, 1), REG["msgid"], "17/20")], REG, VALIDOS)
        self.assertEqual(r["estado"], "sin_respuesta")

    def test_respuesta_con_retraso_del_envio_se_acepta(self):
        # Correo enviado jue 22:34; respuesta vie 12:25 (dentro del plazo ampliado a sáb 09:00)
        r = rmr.elegir_respuesta([msg(utc(2026, 12, 11, 11, 25), REG["msgid"], "25/26")], REG, VALIDOS)
        self.assertEqual((r["estado"], r["numeros"]), ("valida", [25, 26]))

    def test_gana_la_ultima_valida(self):
        ms = [msg(utc(2026, 12, 11, 11, 25), REG["msgid"], "1, 4"),
              msg(utc(2026, 12, 11, 12, 0), REG["msgid"], "2, 5"),
              msg(utc(2026, 12, 11, 13, 0), REG["msgid"], "1720")]
        r = rmr.elegir_respuesta(ms, REG, VALIDOS)
        self.assertEqual((r["estado"], r["numeros"]), ("valida", [2, 5]))

    def test_texto_citado_no_cuenta(self):
        cuerpo = "3\n\nEl vie, 11 dic 2026, escribió:\n> 1720"
        r = rmr.elegir_respuesta([msg(utc(2026, 12, 11, 11, 25), REG["msgid"], cuerpo)], REG, VALIDOS)
        self.assertEqual((r["estado"], r["numeros"]), ("valida", [3]))

    def test_correo_desde_la_pagina_se_casa_por_la_etiqueta_del_asunto(self):
        m = {"fecha": utc(2026, 12, 11, 11, 25), "dominio": "ricetomeetyou.fun", "refs": set(),
             "asunto": "Selección agenda 14–20 dic [rtmy-agenda:2026-12-14]", "cuerpo": "3, 7, 12"}
        r = rmr.elegir_respuesta([m], REG, VALIDOS)
        self.assertEqual((r["estado"], r["numeros"]), ("valida", [3, 7, 12]))

    def test_etiqueta_de_otra_semana_no_cuenta(self):
        m = {"fecha": utc(2026, 12, 11, 11, 25), "dominio": "ricetomeetyou.fun", "refs": set(),
             "asunto": "Selección agenda [rtmy-agenda:2026-12-21]", "cuerpo": "3, 7"}
        self.assertEqual(rmr.elegir_respuesta([m], REG, VALIDOS)["estado"], "sin_respuesta")

    def test_etiqueta_correcta_desde_otro_dominio_no_cuenta(self):
        m = {"fecha": utc(2026, 12, 11, 11, 25), "dominio": "gmail.com", "refs": set(),
             "asunto": "[rtmy-agenda:2026-12-14]", "cuerpo": "3, 7"}
        self.assertEqual(rmr.elegir_respuesta([m], REG, VALIDOS)["estado"], "sin_respuesta")


class PaginaSeleccionTests(unittest.TestCase):
    def test_pagina_lista_todos_los_eventos_y_lleva_la_etiqueta(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(notify, "ROOT", Path(tmp)):
            (Path(tmp) / "data" / "shortlists").mkdir(parents=True)
            src = ROOT / "data" / "shortlists" / "2026-12-28.json"
            (Path(tmp) / "data" / "shortlists" / "2026-12-28.json").write_text(src.read_text(encoding="utf-8"), encoding="utf-8")
            out = notify.pagina_seleccion("2026-12-28")
            texto = out.read_text(encoding="utf-8")
        n = len(json.loads(src.read_text(encoding="utf-8"))["eventos"])
        self.assertEqual(texto.count("type='checkbox'"), n)
        self.assertIn("[rtmy-agenda:2026-12-28]", texto)
        self.assertIn("mailto:info@ricetomeetyou.fun", texto)


class ComentariosIssueTests(unittest.TestCase):
    def _sel(self, comentarios):
        import selection_from_issue as sfi
        issue = [{"number": 9, "title": "x", "html_url": "https://x", "body": "- [x] **2** · a\n<!-- rtmy-agenda:2026-12-28 -->"}]
        llamadas = iter([json.dumps(issue), json.dumps(comentarios)])
        import tempfile
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(sfi, "gh_api", lambda *a: next(llamadas)), \
                mock.patch.object(sfi, "ROOT", Path(tmp)), mock.patch.object(sys, "argv", ["x"]), \
                mock.patch("builtins.print"):
            (Path(tmp) / "data" / "shortlists").mkdir(parents=True)
            (Path(tmp) / "data" / "shortlists" / "2026-12-28.json").write_text(
                (ROOT / "data" / "shortlists" / "2026-12-28.json").read_text(encoding="utf-8"), encoding="utf-8")
            sfi.main()
            return json.loads((Path(tmp) / "data" / "selections" / "2026-12-28.json").read_text(encoding="utf-8"))

    def test_comentario_de_un_desconocido_no_cuenta(self):
        r = self._sel([{"body": "5, 6", "user": {"type": "User", "login": "otro"}, "author_association": "NONE"}])
        self.assertEqual((r["origen"], r["seleccionados"]), ("casillas", [2]))

    def test_comentario_del_propietario_manda(self):
        r = self._sel([{"body": "5, 6", "user": {"type": "User", "login": "RTMYBCN"}, "author_association": "OWNER"}])
        self.assertEqual((r["origen"], r["seleccionados"]), ("comentario", [5, 6]))

    def test_seleccion_por_email_del_bot_manda(self):
        r = self._sel([{"body": "Selección recibida por email: 7, 8", "user": {"type": "Bot", "login": "github-actions[bot]"},
                        "author_association": "NONE"}])
        self.assertEqual((r["origen"], r["seleccionados"]), ("comentario", [7, 8]))


def cuerpo_html(m):
    """Texto HTML decodificado del correo (el original va en quoted-printable)."""
    return m.get_body(preferencelist=("html",)).get_content()


class FakeSMTP:
    """Doble de smtplib.SMTP_SSL: registra los correos enviados (no hay red)."""
    enviados = []
    fallar = False

    def __init__(self, *a, **k):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def login(self, *a):
        pass

    def send_message(self, m):
        if FakeSMTP.fallar:
            raise OSError("SMTP caído (simulado)")
        FakeSMTP.enviados.append(m)


class EnvioTests(unittest.TestCase):
    def setUp(self):
        FakeSMTP.enviados = []
        FakeSMTP.fallar = False
        self.env = mock.patch.dict(os.environ, {"SMTP_PASSWORD": "simulada"})
        self.env.start()
        self.smtp = mock.patch.object(notify.smtplib, "SMTP_SSL", FakeSMTP)
        self.smtp.start()

    def tearDown(self):
        self.smtp.stop()
        self.env.stop()

    def test_envio_normal_registra_plazo_desde_envio_real_y_msgid(self):
        ahora = utc(2026, 12, 10, 6, 5)
        reg = notify.mail_shortlist("2026-12-14", "https://x", [], ahora=ahora)
        self.assertEqual(len(FakeSMTP.enviados), 1)
        self.assertEqual(reg["cierre"], "2026-12-11T08:00:00Z")
        self.assertEqual(FakeSMTP.enviados[0]["Message-ID"], reg["msgid"])
        self.assertIn("Tienes hasta vie 11 dic a las 09:00", cuerpo_html(FakeSMTP.enviados[0]))
        self.assertIn(notify.url_pagina_seleccion("2026-12-14"), cuerpo_html(FakeSMTP.enviados[0]))

    def test_retraso_22h34_el_correo_anuncia_sabado(self):
        reg = notify.mail_shortlist("2026-12-14", "https://x", [], ahora=utc(2026, 12, 10, 21, 34, 20))
        self.assertEqual(reg["cierre"], "2026-12-12T08:00:00Z")
        self.assertIn("Tienes hasta sáb 12 dic a las 09:00", cuerpo_html(FakeSMTP.enviados[0]))

    def test_reintento_no_duplica_el_envio(self):
        reg = notify.mail_shortlist("2026-12-14", "https://x", [], ahora=utc(2026, 12, 10, 21, 34, 20))
        comentario = {"body": notify.ENVIO_MARK.format(json.dumps(reg))}
        otra = notify.mail_shortlist("2026-12-14", "https://x", [comentario], ahora=utc(2026, 12, 11, 7, 0))
        self.assertIsNone(otra)
        self.assertEqual(len(FakeSMTP.enviados), 1)

    def test_correo_que_no_sale_no_deja_registro_y_permite_reintento(self):
        FakeSMTP.fallar = True
        with self.assertRaises(OSError):
            notify.mail_shortlist("2026-12-14", "https://x", [], ahora=utc(2026, 12, 10, 21, 34, 20))
        FakeSMTP.fallar = False
        reg = notify.mail_shortlist("2026-12-14", "https://x", [], ahora=utc(2026, 12, 11, 7, 0))
        self.assertIsNotNone(reg)
        self.assertEqual(len(FakeSMTP.enviados), 1)

    def test_sin_password_no_envia_ni_registra(self):
        with mock.patch.dict(os.environ, {"SMTP_PASSWORD": ""}):
            self.assertIsNone(notify.mail_shortlist("2026-12-14", "https://x", [], ahora=utc(2026, 12, 10, 6, 5)))
        self.assertEqual(FakeSMTP.enviados, [])


if __name__ == "__main__":
    unittest.main()
