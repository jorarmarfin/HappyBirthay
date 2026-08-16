#!/usr/bin/env python3
"""Recordatorio de cumpleaños: lee un CSV y notifica los próximos vía
notify-send, correo electrónico y una ventana emergente llamativa."""

from __future__ import annotations

import csv
import datetime as dt
import os
import smtplib
import subprocess
import sys
from dataclasses import dataclass
from email.mime.text import MIMEText
from typing import Optional


TIPOS_VALIDOS = {"cumpleanos", "aniversario"}


@dataclass
class Persona:
    """Una fila válida del CSV de cumpleaños."""

    nombre: str
    mes: int
    dia: int
    anio: Optional[int]
    telefono: str
    notas: str
    tipo: str = "cumpleanos"


@dataclass
class ProximoCumple:
    """Resultado del cálculo de proximidad para una persona."""

    persona: Persona
    dias_restantes: int
    edad: Optional[int]


def parsear_fecha(fecha_str: str) -> tuple[int, int, Optional[int]]:
    """Parsea 'YYYY-MM-DD' o '--MM-DD' y devuelve (mes, dia, anio|None).

    Lanza ValueError si el formato o los valores son inválidos.
    """
    fecha_str = fecha_str.strip()
    if fecha_str.startswith("--"):
        partes = fecha_str[2:].split("-")
        if len(partes) != 2:
            raise ValueError(f"fecha sin año mal formada: {fecha_str!r}")
        mes, dia = int(partes[0]), int(partes[1])
        anio = None
    else:
        partes = fecha_str.split("-")
        if len(partes) != 3:
            raise ValueError(f"fecha mal formada: {fecha_str!r}")
        anio, mes, dia = int(partes[0]), int(partes[1]), int(partes[2])

    if not (1 <= mes <= 12):
        raise ValueError(f"mes fuera de rango: {mes}")
    if not (1 <= dia <= 31):
        raise ValueError(f"día fuera de rango: {dia}")
    # Validar día del mes (excepto 29/feb, que se maneja como caso especial
    # en el cálculo del próximo cumpleaños, no aquí).
    if not (mes == 2 and dia == 29):
        dt.date(2000, mes, dia)  # año bisiesto de referencia, lanza si es inválido

    return mes, dia, anio


def parsear_fila(fila: dict[str, str]) -> Persona:
    """Convierte una fila cruda del CSV en una Persona. Lanza ValueError si es inválida."""
    nombre = (fila.get("nombre") or "").strip()
    if not nombre:
        raise ValueError("fila sin nombre")

    fecha_str = (fila.get("fecha") or "").strip()
    if not fecha_str:
        raise ValueError("fila sin fecha")

    mes, dia, anio = parsear_fecha(fecha_str)

    telefono = (fila.get("telefono") or "").strip()
    notas = (fila.get("notas") or "").strip()

    tipo = (fila.get("tipo") or "").strip() or "cumpleanos"
    if tipo not in TIPOS_VALIDOS:
        raise ValueError(f"tipo inválido: {tipo!r}")

    return Persona(nombre=nombre, mes=mes, dia=dia, anio=anio, telefono=telefono, notas=notas, tipo=tipo)


def _dia_efectivo(mes: int, dia: int, anio_objetivo: int) -> int:
    """29/feb en año no bisiesto -> 28/feb. Cualquier otra fecha se devuelve tal cual."""
    if mes == 2 and dia == 29:
        es_bisiesto = anio_objetivo % 4 == 0 and (anio_objetivo % 100 != 0 or anio_objetivo % 400 == 0)
        if not es_bisiesto:
            return 28
    return dia


def calcular_proximo_cumple(persona: Persona, hoy: dt.date) -> ProximoCumple:
    """Calcula días restantes y edad (si aplica) para el próximo cumpleaños de una persona.

    Función pura: recibe 'hoy' como parámetro para ser testeable sin mockear el reloj.
    """
    dia_este_anio = _dia_efectivo(persona.mes, persona.dia, hoy.year)
    proximo = dt.date(hoy.year, persona.mes, dia_este_anio)

    if proximo < hoy:
        anio_siguiente = hoy.year + 1
        dia_siguiente = _dia_efectivo(persona.mes, persona.dia, anio_siguiente)
        proximo = dt.date(anio_siguiente, persona.mes, dia_siguiente)

    dias_restantes = (proximo - hoy).days

    edad: Optional[int] = None
    if persona.anio is not None:
        edad = proximo.year - persona.anio

    return ProximoCumple(persona=persona, dias_restantes=dias_restantes, edad=edad)


def leer_personas(ruta_csv: str) -> list[Persona]:
    """Lee el CSV de cumpleaños. Filas malformadas se saltan y se registran en stderr."""
    personas: list[Persona] = []
    with open(ruta_csv, newline="", encoding="utf-8") as f:
        lector = csv.DictReader(f)
        for numero_fila, fila in enumerate(lector, start=2):
            if not any((v or "").strip() for v in fila.values()):
                continue
            try:
                personas.append(parsear_fila(fila))
            except (ValueError, TypeError) as exc:
                print(f"cumples: fila {numero_fila} inválida, se omite: {exc}", file=sys.stderr)
    return personas


def _describir(p: ProximoCumple) -> str:
    """Genera la línea descriptiva de una persona/familia próxima, distinguiendo tipo."""
    cuando = "¡HOY!" if p.dias_restantes == 0 else f"en {p.dias_restantes} día(s)"
    grupo_txt = f" ({p.persona.notas})" if p.persona.notas else ""
    if p.persona.tipo == "aniversario":
        icono = "💍"
        edad_txt = f", {p.edad} años de casados" if p.edad is not None else ""
    else:
        icono = "🎂"
        edad_txt = f", cumple {p.edad} años" if p.edad is not None else ""
    return f"{icono} {p.persona.nombre}{grupo_txt}: {cuando}{edad_txt}"


def formatear_mensaje(proximos: list[ProximoCumple]) -> str:
    """Construye el cuerpo de la notificación agrupando a todas las personas próximas."""
    return "\n".join(_describir(p) for p in proximos)


def notificar(titulo: str, mensaje: str) -> None:
    """Envía una notificación de escritorio vía notify-send, preparando el entorno D-Bus."""
    env = os.environ.copy()
    uid = os.getuid()
    env.setdefault("DBUS_SESSION_BUS_ADDRESS", f"unix:path=/run/user/{uid}/bus")
    env.setdefault("DISPLAY", ":0")
    subprocess.run(["notify-send", "-u", "critical", titulo, mensaje], env=env, check=True)


def enviar_email(asunto: str, mensaje: str) -> None:
    """Envía el aviso por correo vía SMTP, configurado por variables de entorno.

    Si falta configuración (host/usuario/clave/destinatario), se omite en
    silencio salvo un aviso en stderr — nunca aborta el programa.
    """
    host = os.environ.get("CUMPLES_SMTP_HOST")
    usuario = os.environ.get("CUMPLES_SMTP_USER")
    clave = os.environ.get("CUMPLES_SMTP_PASS")
    destinatarios = os.environ.get("CUMPLES_EMAIL_TO")

    if not (host and usuario and clave and destinatarios):
        print("cumples: correo no configurado, se omite envío de email", file=sys.stderr)
        return

    puerto = int(os.environ.get("CUMPLES_SMTP_PORT", "587"))
    remitente = os.environ.get("CUMPLES_EMAIL_FROM", usuario)
    lista_destinatarios = [d.strip() for d in destinatarios.split(",") if d.strip()]

    correo = MIMEText(mensaje, "plain", "utf-8")
    correo["Subject"] = asunto
    correo["From"] = remitente
    correo["To"] = ", ".join(lista_destinatarios)

    try:
        with smtplib.SMTP(host, puerto, timeout=30) as smtp:
            smtp.starttls()
            smtp.login(usuario, clave)
            smtp.sendmail(remitente, lista_destinatarios, correo.as_string())
    except (smtplib.SMTPException, OSError) as exc:
        print(f"cumples: fallo al enviar email: {exc}", file=sys.stderr)


def mostrar_popup(titulo: str, proximos: list[ProximoCumple]) -> None:
    """Muestra una ventana emergente grande, colorida y parpadeante en pantalla.

    Requiere entorno gráfico (tkinter). Si falla (p. ej. sin DISPLAY), se
    registra el error en stderr sin abortar el resto del programa.
    """
    try:
        import tkinter as tk
    except ImportError as exc:
        print(f"cumples: tkinter no disponible, se omite ventana emergente: {exc}", file=sys.stderr)
        return

    colores = ["#FF3B30", "#FFCC00", "#34C759", "#007AFF", "#AF52DE"]

    try:
        ventana = tk.Tk()
        ventana.title(titulo)
        ventana.attributes("-topmost", True)
        try:
            ventana.attributes("-fullscreen", False)
        except tk.TclError:
            pass

        ancho, alto = 640, 480
        ventana.update_idletasks()
        x = (ventana.winfo_screenwidth() - ancho) // 2
        y = (ventana.winfo_screenheight() - alto) // 2
        ventana.geometry(f"{ancho}x{alto}+{x}+{y}")

        marco = tk.Frame(ventana)
        marco.pack(expand=True, fill="both")

        etiqueta_titulo = tk.Label(
            marco, text=f"🎉 {titulo} 🎉", font=("DejaVu Sans", 26, "bold"), pady=20
        )
        etiqueta_titulo.pack(fill="x")

        texto = tk.Text(marco, font=("DejaVu Sans", 16), wrap="word", bd=0, height=12)
        cuerpo = "\n".join(_describir(p) for p in proximos)
        texto.insert("1.0", cuerpo)
        texto.config(state="disabled")
        texto.pack(expand=True, fill="both", padx=30)

        boton = tk.Button(
            marco,
            text="Entendido",
            font=("DejaVu Sans", 14, "bold"),
            command=ventana.destroy,
            pady=10,
        )
        boton.pack(pady=20)

        estado = {"i": 0}

        def parpadear() -> None:
            color = colores[estado["i"] % len(colores)]
            marco.configure(bg=color)
            etiqueta_titulo.configure(bg=color, fg="white")
            boton.configure(bg="white", fg=color, activebackground="white")
            estado["i"] += 1
            ventana.after(500, parpadear)

        parpadear()
        ventana.bell()
        ventana.mainloop()
    except tk.TclError as exc:
        print(f"cumples: fallo al mostrar ventana emergente: {exc}", file=sys.stderr)


def main() -> int:
    """Punto de entrada: lee configuración, calcula y notifica."""
    ruta_csv = os.environ.get("CUMPLES_CSV", os.path.expanduser("~/cumples.csv"))
    try:
        aviso_previo = int(os.environ.get("CUMPLES_AVISO_PREVIO", "3"))
    except ValueError:
        aviso_previo = 3

    if not os.path.exists(ruta_csv):
        print(f"cumples: no existe el archivo {ruta_csv}", file=sys.stderr)
        return 0

    personas = leer_personas(ruta_csv)
    hoy = dt.date.today()

    proximos = [calcular_proximo_cumple(p, hoy) for p in personas]
    proximos = [p for p in proximos if p.dias_restantes <= aviso_previo]
    proximos.sort(key=lambda p: p.dias_restantes)

    if not proximos:
        return 0

    titulo = "Cumpleaños próximos" if len(proximos) > 1 else "Cumpleaños próximo"
    mensaje = formatear_mensaje(proximos)

    try:
        notificar(titulo, mensaje)
    except (subprocess.SubprocessError, OSError) as exc:
        print(f"cumples: fallo al notificar con notify-send: {exc}", file=sys.stderr)

    enviar_email(f"🎂 {titulo}", mensaje)

    if os.environ.get("CUMPLES_POPUP", "1") != "0":
        mostrar_popup(titulo, proximos)

    return 0


if __name__ == "__main__":
    sys.exit(main())
