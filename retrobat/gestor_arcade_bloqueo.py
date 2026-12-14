"""Opciones de máquina arcade para RetroBat: juego siempre adelante, juegos de Windows a pantalla
completa y menú restringido (solo elegir y jugar).

Qué toca cada opción (verificado en el código de RetroBat emulatorLauncher y en su wiki, 2026-12-14):

- Juego siempre adelante
  · es_settings.cfg global.nopauseonlostfocus = 1: el juego no se pausa si otra ventana pasa delante.
  · retrobat.ini [RetroBat] DisableWindowsInterface = 2: RetroBat esconde avisos, barra de tareas,
    carpetas abiertas y ventanas de error mientras está abierto (3 con el menú restringido).
  · Ayudante «juego-al-frente» (user/tecnotics-gestor) que RetroBat abre con AppLauncherN: si otra
    ventana le quita el frente al juego, lo vuelve a poner adelante.
- Juegos de Windows a pantalla completa: RetroBat no tiene esa opción para el sistema «windows» (solo
  para Mugen e Ikemen). El mismo ayudante quita el borde a la ventana del juego y la estira a la pantalla.
- Menú restringido
  · retrobat.ini [EmulationStation] InterfaceMode = 1 (modo quiosco forzado: se juega todo, pero no se
    entra a ajustes; el código de desbloqueo no sirve mientras esté forzado).
  · es_settings.cfg global.disable_controlcenter = 1: Hotkey + B (o F12) ya no abre el centro de control.
  · user/inputmapping/controller_hotkeys.yml y retroarch_controller_hotkeys.yml con un único atajo:
    Hotkey + Start sale del juego. Así Hotkey + A ya no abre el menú de RetroArch ni otros atajos.
  · MAME independiente (mame64) escribe su propio menú (Hotkey + Botón 1) en cada partida y RetroBat no
    deja quitarlo; se avisa si ese es el emulador de MAME.
"""

import json
from pathlib import Path

import gestor_core
import gestor_medios
from gestor_pantalla_juegos import _fijar, _quitar, _valor
from gestor_teknoparrot_pantalla import guardar_ajustes, leer_ajustes

CARPETA = Path("user") / "tecnotics-gestor"
AYUDANTE = "juego-al-frente"
MARCA_ATAJOS = "# Creado por el Gestor Arcade Tecnoticis (menú restringido)."
ATAJOS = (MARCA_ATAJOS + "\n"
          "# Solo deja salir del juego con Hotkey + Start; los demás atajos (menú del emulador,\n"
          "# guardar partida, avanzar rápido...) quedan desactivados. Se quita desde el Gestor.\n"
          "default:\n"
          "  start: exit_emulator\n")
ARCHIVOS_ATAJOS = ("controller_hotkeys.yml", "retroarch_controller_hotkeys.yml")
SUFIJO_RESPALDO = ".antes-de-tecnotics"
LANZADORES = ["AppLauncher"] + [f"AppLauncher{n}" for n in range(2, 21)]


def _ruta_ayudante(raiz):
    return Path(raiz) / CARPETA / AYUDANTE


def _lanzador_propio(valores):
    """Clave AppLauncherN que abre el ayudante, o None."""
    for clave in LANZADORES:
        if (AYUDANTE + ".cmd").casefold() in valores.get(clave.casefold(), "").casefold():
            return clave
    return None


def _atajos_propios(raiz):
    archivo = Path(raiz) / "user" / "inputmapping" / ARCHIVOS_ATAJOS[0]
    try:
        return archivo.read_text(encoding="utf-8-sig").startswith(MARCA_ATAJOS)
    except OSError:
        return False


def _leer_marcas(raiz):
    try:
        return json.loads((_ruta_ayudante(raiz).with_suffix(".json")).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def leer_estado(raiz):
    """{"al_frente", "windows_completa", "menu_restringido", "mame_independiente"}."""
    raiz = Path(raiz)
    _, _, config = leer_ajustes(raiz)
    retrobat = gestor_medios._leer_ini(raiz, "RetroBat")
    interfaz = gestor_medios._leer_ini(raiz, "EmulationStation")
    ayudante = _lanzador_propio(retrobat) is not None and _ruta_ayudante(raiz).with_suffix(".ps1").is_file()
    marcas = _leer_marcas(raiz) if ayudante else {}
    emulador_mame = _valor(config, "mame.emulator").casefold()
    return {
        "al_frente": bool(marcas.get("al_frente")) and
                     _valor(config, "global.nopauseonlostfocus").casefold() in ("1", "true"),
        "windows_completa": bool(marcas.get("windows_completa")),
        "menu_restringido": interfaz.get("interfacemode", "0").strip() == "1" and _atajos_propios(raiz),
        "mame_independiente": emulador_mame in ("mame", "mame64", "groovymame"),
    }


def _poner_atajos(raiz):
    carpeta = Path(raiz) / "user" / "inputmapping"
    carpeta.mkdir(parents=True, exist_ok=True)
    for nombre in ARCHIVOS_ATAJOS:
        archivo = carpeta / nombre
        respaldo = archivo.with_name(nombre + SUFIJO_RESPALDO)
        if archivo.is_file() and not archivo.read_text(encoding="utf-8-sig", errors="replace").startswith(MARCA_ATAJOS):
            if respaldo.exists():
                respaldo.unlink()
            archivo.replace(respaldo)
        archivo.write_text(ATAJOS, encoding="utf-8")


def _quitar_atajos(raiz):
    carpeta = Path(raiz) / "user" / "inputmapping"
    for nombre in ARCHIVOS_ATAJOS:
        archivo = carpeta / nombre
        respaldo = archivo.with_name(nombre + SUFIJO_RESPALDO)
        if archivo.is_file() and archivo.read_text(encoding="utf-8-sig", errors="replace").startswith(MARCA_ATAJOS):
            archivo.unlink()
        if respaldo.is_file() and not archivo.exists():
            respaldo.replace(archivo)


def _instalar_ayudante(raiz, marcas):
    base = _ruta_ayudante(raiz)
    base.parent.mkdir(parents=True, exist_ok=True)
    base.with_suffix(".ps1").write_text(SCRIPT_AYUDANTE, encoding="utf-8-sig")
    # «start /b» no abre otra consola y deja que RetroBat siga sin esperar al ayudante.
    base.with_suffix(".cmd").write_text(
        "@echo off\r\n"
        'start "" /b powershell.exe -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden '
        f'-File "%~dp0{AYUDANTE}.ps1"\r\n', encoding="ascii")
    base.with_suffix(".json").write_text(json.dumps(marcas), encoding="utf-8")


def aplicar(raiz, *, al_frente, windows_completa, menu_restringido):
    """Guarda las tres opciones. Devuelve el respaldo de es_settings.cfg (o None)."""
    from gestor_categorias import retrobat_abierto

    if retrobat_abierto():
        raise ValueError("Cierra RetroBat antes de guardar: al salir reescribe sus ajustes.")
    raiz = Path(raiz)
    if not (raiz / "retrobat.exe").is_file():
        raise ValueError("Selecciona la carpeta que contiene retrobat.exe.")
    archivo, original, config = leer_ajustes(raiz)
    retrobat = gestor_medios._leer_ini(raiz, "RetroBat")
    interfaz = gestor_medios._leer_ini(raiz, "EmulationStation")

    # Ayudante: se abre con RetroBat si hace falta para alguna de las dos opciones.
    valores_retrobat = {}
    propio = _lanzador_propio(retrobat)
    if al_frente or windows_completa:
        clave = propio or next((c for c in LANZADORES if not retrobat.get(c.casefold(), "").strip()), None)
        if clave is None:
            raise ValueError("retrobat.ini ya usa los 20 lanzadores (AppLauncher). Libera uno para el ayudante.")
        _instalar_ayudante(raiz, {"al_frente": bool(al_frente), "windows_completa": bool(windows_completa)})
        valores_retrobat[clave] = f'"{_ruta_ayudante(raiz).resolve().with_suffix(".cmd")}" -nowindow'
    elif propio:
        valores_retrobat[propio] = ""

    # Interferencia de Windows: 3 = máquina arcade, 2 = esconder lo que tapa el juego.
    actual = retrobat.get("disablewindowsinterface", "0").strip()
    if menu_restringido:
        valores_retrobat["DisableWindowsInterface"] = "3"
    elif al_frente:
        valores_retrobat["DisableWindowsInterface"] = "2"
    elif actual in ("2", "3"):
        valores_retrobat["DisableWindowsInterface"] = "0"

    _quitar(config, ".nopauseonlostfocus")
    if al_frente:
        _fijar(config, "global.nopauseonlostfocus", "1")
    _quitar(config, ".disable_controlcenter")
    if menu_restringido:
        _fijar(config, "global.disable_controlcenter", "1")

    respaldo = guardar_ajustes(raiz, archivo, original, config)
    if valores_retrobat:
        gestor_core.editar_ini(raiz, "RetroBat", valores_retrobat)
    if menu_restringido:
        gestor_core.editar_ini(raiz, "EmulationStation", {"InterfaceMode": "1"})
        _poner_atajos(raiz)
    else:
        if interfaz.get("interfacemode", "0").strip() == "1" or _atajos_propios(raiz):
            gestor_core.editar_ini(raiz, "EmulationStation", {"InterfaceMode": "0"})
        _quitar_atajos(raiz)
    return respaldo


# Ayudante que RetroBat abre al iniciar. Funciona solo mientras RetroBat está abierto.
SCRIPT_AYUDANTE = r"""# Ayudante del Gestor Arcade Tecnoticis: mantiene el juego adelante y pone a pantalla completa
# los juegos de Windows. Lo abre RetroBat (retrobat.ini, AppLauncher) y se cierra solo con RetroBat.
param([switch]$Prueba)
$ErrorActionPreference = 'SilentlyContinue'
$carpeta = Split-Path -Parent $MyInvocation.MyCommand.Path
$registro = Join-Path $carpeta 'juego-al-frente.log'
$creado = $false
$unico = New-Object System.Threading.Mutex($true, 'Local\TecnoticsJuegoAlFrente', [ref]$creado)
if (-not $creado) { exit }
$marcas = Get-Content (Join-Path $carpeta 'juego-al-frente.json') -Raw | ConvertFrom-Json
$alFrente = [bool]$marcas.al_frente
$windowsCompleta = [bool]$marcas.windows_completa

Add-Type -ErrorAction Stop @'
using System;
using System.Collections.Generic;
using System.Runtime.InteropServices;
public static class TecnoticsVentanas {
    delegate bool EnumProc(IntPtr h, IntPtr l);
    [DllImport("user32.dll")] static extern bool EnumWindows(EnumProc f, IntPtr l);
    [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr h, out uint pid);
    [DllImport("user32.dll")] static extern bool IsWindowVisible(IntPtr h);
    [DllImport("user32.dll")] static extern bool IsIconic(IntPtr h);
    [DllImport("user32.dll")] static extern IntPtr GetWindow(IntPtr h, uint cmd);
    [DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow();
    [DllImport("user32.dll")] static extern bool SetForegroundWindow(IntPtr h);
    [DllImport("user32.dll")] static extern bool BringWindowToTop(IntPtr h);
    [DllImport("user32.dll")] static extern bool ShowWindow(IntPtr h, int c);
    [DllImport("user32.dll", EntryPoint = "GetWindowLongPtrW")] static extern IntPtr GetLong(IntPtr h, int i);
    [DllImport("user32.dll", EntryPoint = "SetWindowLongPtrW")] static extern IntPtr SetLong(IntPtr h, int i, IntPtr v);
    [DllImport("user32.dll")] static extern bool GetWindowRect(IntPtr h, out RECT r);
    [DllImport("user32.dll")] static extern bool SetWindowPos(IntPtr h, IntPtr a, int x, int y, int cx, int cy, uint f);
    [DllImport("user32.dll")] static extern IntPtr MonitorFromWindow(IntPtr h, uint f);
    [DllImport("user32.dll")] static extern bool GetMonitorInfo(IntPtr m, ref MONITORINFO i);
    [DllImport("user32.dll")] static extern void keybd_event(byte vk, byte scan, uint flags, UIntPtr extra);
    [StructLayout(LayoutKind.Sequential)] public struct RECT { public int Left, Top, Right, Bottom; }
    [StructLayout(LayoutKind.Sequential)] struct MONITORINFO { public int cbSize; public RECT rcMonitor; public RECT rcWork; public uint dwFlags; }

    // Ventana principal (visible, sin dueño, la más grande) de los procesos dados.
    public static IntPtr Principal(uint[] pids) {
        var conjunto = new HashSet<uint>(pids);
        IntPtr mejor = IntPtr.Zero; long area = 0;
        EnumWindows(delegate (IntPtr h, IntPtr l) {
            uint pid; GetWindowThreadProcessId(h, out pid);
            if (!conjunto.Contains(pid) || !IsWindowVisible(h) || GetWindow(h, 4) != IntPtr.Zero) return true;
            RECT r; GetWindowRect(h, out r);
            long a = (long)(r.Right - r.Left) * (r.Bottom - r.Top);
            if (IsIconic(h)) a = 1;
            if ((r.Right - r.Left >= 200 && r.Bottom - r.Top >= 150 || IsIconic(h)) && a > area) { area = a; mejor = h; }
            return true;
        }, IntPtr.Zero);
        return mejor;
    }

    static RECT Pantalla(IntPtr h) {
        var info = new MONITORINFO(); info.cbSize = Marshal.SizeOf(typeof(MONITORINFO));
        GetMonitorInfo(MonitorFromWindow(h, 2), ref info);
        return info.rcMonitor;
    }

    public static bool CubrePantalla(IntPtr h) {
        RECT r; GetWindowRect(h, out r); RECT p = Pantalla(h);
        return r.Left <= p.Left && r.Top <= p.Top && r.Right >= p.Right && r.Bottom >= p.Bottom;
    }

    public static void PantallaCompleta(IntPtr h) {
        if (IsIconic(h)) ShowWindow(h, 9);
        long estilo = GetLong(h, -16).ToInt64() & ~0x00CF0000L;   // sin título, borde ni botones
        long extendido = GetLong(h, -20).ToInt64() & ~0x00020301L;  // sin marcos extra
        SetLong(h, -16, new IntPtr(estilo));
        SetLong(h, -20, new IntPtr(extendido));
        RECT p = Pantalla(h);
        SetWindowPos(h, IntPtr.Zero, p.Left, p.Top, p.Right - p.Left, p.Bottom - p.Top, 0x0020 | 0x0004 | 0x0200 | 0x0040);
    }

    public static void AlFrente(IntPtr h) {
        if (IsIconic(h)) ShowWindow(h, 9);
        // Windows solo deja pasar al frente tras una tecla: se envía Alt (sin efecto en la ventana de delante).
        keybd_event(0x12, 0, 0, UIntPtr.Zero); keybd_event(0x12, 0, 2, UIntPtr.Zero);
        SetForegroundWindow(h); BringWindowToTop(h);
    }
}
'@

function Anotar($texto) {
    if ((Test-Path $registro) -and (Get-Item $registro).Length -gt 200KB) { Remove-Item $registro }
    Add-Content -Path $registro -Value ("{0:yyyy-MM-dd HH:mm:ss} {1}" -f (Get-Date), $texto) -Encoding UTF8
}

Anotar "Inicio (adelante: $alFrente, Windows a pantalla completa: $windowsCompleta)"
$sinRetroBat = 0
$conocidos = @{}
$vistas = @{}
$ajustadas = @{}
while ($true) {
    Start-Sleep -Milliseconds 1000
    if (-not $Prueba) {
        if (Get-Process -Name retrobat, emulationstation, emulatorLauncher -ErrorAction SilentlyContinue) { $sinRetroBat = 0 }
        else {
            $sinRetroBat++
            if ($sinRetroBat -ge 20) { Anotar 'RetroBat cerrado: fin'; break }
        }
    }
    if (-not (Get-Process -Name emulatorLauncher -ErrorAction SilentlyContinue)) {
        $conocidos = @{}; $vistas = @{}; $ajustadas = @{}; continue
    }
    $procesos = @(Get-CimInstance Win32_Process -Property ProcessId, ParentProcessId, Name, CommandLine)
    $lanzadores = @($procesos | Where-Object { $_.Name -ieq 'emulatorLauncher.exe' })
    $esWindows = [bool]($lanzadores | Where-Object { $_.CommandLine -match '(?i)-system\s+"?windows"?(\s|$)' })
    $propios = @{}
    foreach ($l in $lanzadores) { $propios[[uint32]$l.ProcessId] = $true }
    # Árbol de procesos del juego; se recuerdan los ya vistos por si el lanzador del juego se cierra.
    do {
        $nuevos = 0
        foreach ($p in $procesos) {
            $id = [uint32]$p.ProcessId
            if (-not $conocidos.ContainsKey($id) -and ($propios.ContainsKey([uint32]$p.ParentProcessId) -or
                    $conocidos.ContainsKey([uint32]$p.ParentProcessId))) { $conocidos[$id] = $true; $nuevos++ }
        }
    } while ($nuevos -gt 0)
    $vivos = @{}
    foreach ($p in $procesos) { $vivos[[uint32]$p.ProcessId] = $true }
    foreach ($id in @($conocidos.Keys)) { if (-not $vivos.ContainsKey($id)) { $conocidos.Remove($id) } }
    if ($conocidos.Count -eq 0) { continue }

    $juego = [TecnoticsVentanas]::Principal([uint32[]]@($conocidos.Keys))
    if ($juego -eq [IntPtr]::Zero) { continue }
    if (-not $vistas.ContainsKey($juego)) { $vistas[$juego] = Get-Date }

    if ($windowsCompleta -and $esWindows -and -not $ajustadas.ContainsKey($juego) -and
            ((Get-Date) - $vistas[$juego]).TotalSeconds -ge 2) {
        $ajustadas[$juego] = $true
        if (-not [TecnoticsVentanas]::CubrePantalla($juego)) {
            [TecnoticsVentanas]::PantallaCompleta($juego)
            Anotar 'Juego de Windows puesto a pantalla completa'
        }
    }

    if ($alFrente) {
        $delante = [TecnoticsVentanas]::GetForegroundWindow()
        $idDelante = [uint32]0
        [void][TecnoticsVentanas]::GetWindowThreadProcessId($delante, [ref]$idDelante)
        if ($delante -ne $juego -and -not $conocidos.ContainsKey($idDelante) -and -not $propios.ContainsKey($idDelante)) {
            [TecnoticsVentanas]::AlFrente($juego)
            Anotar "Juego devuelto al frente (tapaba el proceso $idDelante)"
        }
    }
}
"""
