# Recordatorio de cumpleaños

Lee `~/cumples.csv`, calcula próximos cumpleaños y avisa por tres canales:
`notify-send`, correo electrónico y una ventana emergente grande y
parpadeante (tkinter). Solo librería estándar de Python 3.10+.

## Formato del CSV (`~/cumples.csv`)

```csv
nombre,fecha,telefono,notas,tipo
Ana Torres,1990-03-14,+51987654321,hermana,cumpleanos
Carlos Ruiz,--07-02,,compañero de trabajo,cumpleanos
Familia Pérez,2010-01-31,,aniversario de bodas,aniversario
```

- `fecha`: `YYYY-MM-DD` si se conoce el año, `--MM-DD` si no.
- `tipo`: `cumpleanos` (default si se deja vacío) o `aniversario`. Cambia el
  ícono y el texto del mensaje (🎂 "cumple X años" vs 💍 "X años de casados"),
  pero el cálculo de fecha próxima/días restantes es el mismo.
- El CSV actual (`~/cumples.csv`, 128 filas) se armó combinando dos fuentes:
  - `miembros.txt` → 102 personas, sin año de nacimiento (`--MM-DD`, sin
    edad), grupo/ministerio entre paréntesis pasó a `notas`.
  - `familias.json` (export de la app Flutter) → 20 cumpleaños de
    padres/hijos y 6 aniversarios de boda (`tipo=aniversario`, con fecha
    completa). 7 personas de `familias.json` que ya estaban en
    `miembros.txt` (mismo nombre + mismo día/mes) se omitieron para no
    duplicar avisos.

## Configuración (variables de entorno)

- `CUMPLES_CSV`: ruta al CSV (default `~/cumples.csv`).
- `CUMPLES_AVISO_PREVIO`: días de anticipación para notificar (default `3`).
- `CUMPLES_POPUP`: poner en `0` para desactivar la ventana emergente (default activada).
- Correo (SMTP), todas requeridas para que se envíe el email; si falta
  alguna, el script lo omite y sigue con notify-send/popup:
  - `CUMPLES_SMTP_HOST`, `CUMPLES_SMTP_PORT` (default `587`)
  - `CUMPLES_SMTP_USER`, `CUMPLES_SMTP_PASS`
  - `CUMPLES_EMAIL_FROM` (default = `CUMPLES_SMTP_USER`)
  - `CUMPLES_EMAIL_TO` (uno o varios, separados por coma)

Estas variables de correo ya están cargadas en
`~/.config/cumples.env` (permisos `600`, solo lectura para tu usuario) y
el `cumples.service` las carga vía `EnvironmentFile=`. El destinatario
configurado por defecto es `luis.mayta@gmail.com` — cámbialo editando ese
archivo si quieres otro correo.

## Instalación

```sh
mkdir -p ~/bin ~/.config/systemd/user

cp cumples.py ~/bin/cumples.py
chmod +x ~/bin/cumples.py

cp cumples.service cumples.timer ~/.config/systemd/user/

cp cumples.env.example ~/.config/cumples.env   # editar con tus credenciales SMTP reales
chmod 600 ~/.config/cumples.env
```

(El script y las unidades ya quedaron instalados en esas rutas si seguiste
esta conversación; los comandos de arriba sirven para reinstalar desde una
copia del repo.)

## Activar el timer

```sh
systemctl --user daemon-reload
systemctl --user enable --now cumples.timer
```

## Verificar

```sh
systemctl --user list-timers cumples.timer
systemctl --user start cumples.service   # ejecución manual inmediata
journalctl --user -u cumples.service -f  # ver logs
```

## Tests

```sh
python3 -m unittest test_cumples -v
```
