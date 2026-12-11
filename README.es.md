# cope-warm-up

[English](README.md) · [Português (BR)](README.pt-BR.md) · **Español**

Overlay **en vivo** de counter-strafe y spray para entrenar offline en CS2 (aim_botz, prefire, servidor local).

- Clasifica el 1.er disparo de cada ráfaga: **Quieto / Counter-strafe bueno / Anticipado / Moviéndose / Se pasó**. En los counter-strafes buenos, muestra el tiempo perdido en ms.
- Evalúa cada cambio A↔D (PERFECT / EARLY / LATE).
- Mide la compensación del spray en los rifles (AK, M4A4, M4A1-S, Galil, FAMAS).
- F10 abre y cierra una sesión. Al final el resultado aparece en el propio overlay, y la sesión se guarda en `sessoes\`.

Solo Windows. Solo offline.

## Requisitos

- Windows 10/11
- Python **3.11** ([python.org](https://www.python.org/downloads/)). Durante la instalación, marca "Add python.exe to PATH".
- CS2 instalado

## Instalación (una vez)

En `cmd.exe`, dentro de la carpeta del proyecto:

```
py -3.11 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
```

## Configurar CS2

En Steam: CS2 → Propiedades → Opciones de lanzamiento:

```
-insecure
```

- `-insecure` es **obligatorio**. La herramienta lee la memoria del juego y se niega a funcionar sin esta opción.
  **Con `-insecure` no puedes entrar a servidores con VAC.** Quita la opción antes de jugar online.
- Modo de pantalla: **pantalla completa en ventana** o ventana. En pantalla completa exclusiva el overlay no aparece.

## Uso

1. Abre CS2 y entra a un mapa offline (por ejemplo, aim_botz o un servidor local).
2. En `cmd.exe`, en la carpeta del proyecto:
   ```
   .venv\Scripts\python overlay.py
   ```

Atajos:

| Tecla | Acción |
|---|---|
| F10 | inicia la sesión → la termina y muestra el resultado → vuelve al vivo |
| Alt + rueda del mouse (sobre el overlay) | agranda/achica el overlay |
| Arrastrar | mueve el overlay |
| Ctrl+C (en la consola) | sale, guardando la sesión abierta |

Colores de los disparos en el gráfico: verde = bueno, gris = quieto, amarillo = anticipado, rojo = moviéndose, morado = se pasó.

## Idioma

Inglés por defecto; también portugués (BR) y español. Elige con `--lang en|pt|es`
(ej.: `.venv\Scripts\python overlay.py --lang es`, también sirve para `treino.py`). La elección se guarda en
`cope_warm_up_config.json` y se usa en las siguientes ejecuciones sin tener que repetirla. Los CSV de sesión no cambian
(columnas y categorías siguen iguales, para que el historial siga siendo comparable).

## Resultados

Quedan en la carpeta `sessoes\` (CSV con `;` y coma decimal, se abre directo en Excel):

- `sessoes.csv`: una fila por sesión
- `tiros_*.csv` (disparos) y `trocas_*.csv` (cambios A↔D): datos en bruto de cada sesión

Cierra `sessoes.csv` en Excel antes de terminar una sesión. Con el archivo abierto, el guardado falla.

## Después de un parche de CS2

Si la herramienta deja de leer datos (valores en cero o errores), cambiaron los offsets de memoria. Actualízalos con:

```
.venv\Scripts\python update_offsets.py
```

Descarga los offsets del proyecto público [cs2-dumper](https://github.com/a2x/cs2-dumper) a `offsets.json`.

## Otros scripts

- `treino.py`: el mismo entrenamiento, solo en la consola (sin overlay)
- `plota_desvio.py`: gráfico de la desviación por bala del spray
- Pruebas: `.venv\Scripts\python -m unittest`
