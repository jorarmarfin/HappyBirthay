"""Tests unitarios para cumples.py (lógica pura, sin tocar el sistema)."""

import datetime as dt
import importlib.util
import os
import sys
import tempfile
import unittest

_RUTA_MODULO = os.path.expanduser("~/bin/cumples.py")
_spec = importlib.util.spec_from_file_location("cumples", _RUTA_MODULO)
cumples = importlib.util.module_from_spec(_spec)
sys.modules["cumples"] = cumples
_spec.loader.exec_module(cumples)


class TestParsearFecha(unittest.TestCase):
    def test_fecha_con_anio(self):
        self.assertEqual(cumples.parsear_fecha("1990-03-14"), (3, 14, 1990))

    def test_fecha_sin_anio(self):
        self.assertEqual(cumples.parsear_fecha("--07-02"), (7, 2, None))

    def test_fecha_invalida(self):
        with self.assertRaises(ValueError):
            cumples.parsear_fecha("no-es-una-fecha")


class TestAnioBisiesto(unittest.TestCase):
    def test_29_febrero_en_anio_no_bisiesto(self):
        persona = cumples.Persona(
            nombre="Bisiesto", mes=2, dia=29, anio=1996, telefono="", notas=""
        )
        hoy = dt.date(2025, 2, 1)  # 2025 no es bisiesto
        resultado = cumples.calcular_proximo_cumple(persona, hoy)
        # Se trata como 28 de febrero.
        self.assertEqual(resultado.dias_restantes, 27)
        self.assertEqual(resultado.edad, 29)

    def test_29_febrero_en_anio_bisiesto(self):
        persona = cumples.Persona(
            nombre="Bisiesto", mes=2, dia=29, anio=1996, telefono="", notas=""
        )
        hoy = dt.date(2028, 2, 1)  # 2028 es bisiesto
        resultado = cumples.calcular_proximo_cumple(persona, hoy)
        self.assertEqual(resultado.dias_restantes, 28)


class TestFechaSinAnio(unittest.TestCase):
    def test_omite_edad(self):
        persona = cumples.Persona(
            nombre="SinAnio", mes=7, dia=2, anio=None, telefono="", notas=""
        )
        hoy = dt.date(2026, 6, 30)
        resultado = cumples.calcular_proximo_cumple(persona, hoy)
        self.assertIsNone(resultado.edad)
        self.assertEqual(resultado.dias_restantes, 2)


class TestCumpleQueYaPaso(unittest.TestCase):
    def test_pasa_al_anio_siguiente(self):
        persona = cumples.Persona(
            nombre="YaPaso", mes=1, dia=10, anio=2000, telefono="", notas=""
        )
        hoy = dt.date(2026, 6, 1)
        resultado = cumples.calcular_proximo_cumple(persona, hoy)
        dias_esperados = (dt.date(2027, 1, 10) - hoy).days
        self.assertEqual(resultado.dias_restantes, dias_esperados)
        self.assertEqual(resultado.edad, 27)


class TestAniversario(unittest.TestCase):
    def test_calculo_igual_que_cumpleanos_pero_tipo_aniversario(self):
        persona = cumples.Persona(
            nombre="Familia X", mes=11, dia=1, anio=2013, telefono="", notas="",
            tipo="aniversario",
        )
        hoy = dt.date(2026, 10, 1)
        resultado = cumples.calcular_proximo_cumple(persona, hoy)
        self.assertEqual(resultado.edad, 13)  # años de casados
        linea = cumples._describir(resultado)
        self.assertIn("💍", linea)
        self.assertIn("años de casados", linea)

    def test_tipo_invalido_se_rechaza(self):
        with self.assertRaises(ValueError):
            cumples.parsear_fila(
                {"nombre": "X", "fecha": "--01-01", "tipo": "quinceanos"}
            )


class TestLeerPersonas(unittest.TestCase):
    def test_csv_inexistente(self):
        with self.assertRaises(FileNotFoundError):
            cumples.leer_personas("/ruta/que/no/existe.csv")

    def test_fila_malformada_se_omite(self):
        contenido = (
            "nombre,fecha,telefono,notas\n"
            "Ana Torres,1990-03-14,+51987654321,hermana\n"
            "Malformado,fecha-invalida,,\n"
            ",--07-02,,sin nombre\n"
            "\n"
            "Carlos Ruiz,--07-02,,compañero\n"
        )
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".csv", delete=False, encoding="utf-8"
        ) as f:
            f.write(contenido)
            ruta = f.name
        try:
            personas = cumples.leer_personas(ruta)
        finally:
            os.unlink(ruta)

        nombres = [p.nombre for p in personas]
        self.assertEqual(nombres, ["Ana Torres", "Carlos Ruiz"])


if __name__ == "__main__":
    unittest.main()
