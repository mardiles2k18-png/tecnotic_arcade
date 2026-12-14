"""Evita el aviso «Necesitas una aplicación nueva para abrir este vínculo a ms-gamingoverlay».

Windows lo muestra cuando un juego (o el botón Xbox del control) intenta abrir la
Barra de juegos de Xbox y esa aplicación no está instalada, algo habitual en un
arcade con Windows aligerado. Con la Barra ausente, el Gestor apaga la grabación
de juegos y el botón Xbox del usuario actual. No pide permisos de administrador y
no cambia nada si la Barra de juegos está instalada.
"""
import os

AJUSTES = (
    (r"Software\Microsoft\Windows\CurrentVersion\GameDVR", "AppCaptureEnabled"),
    (r"System\GameConfigStore", "GameDVR_Enabled"),
    (r"Software\Microsoft\GameBar", "UseNexusForGameBarEnabled"),
)


def barra_instalada(winreg):
    """True si Windows sabe abrir los vínculos ms-gamingoverlay."""
    try:
        winreg.CloseKey(winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, "ms-gamingoverlay"))
        return True
    except OSError:
        return False


def evitar_aviso(winreg=None):
    """Aplica los ajustes si hace falta. Devuelve cuántos valores cambió (0 si nada)."""
    if winreg is None:
        if os.name != "nt":
            return 0
        import winreg
    if barra_instalada(winreg):
        return 0
    cambios = 0
    for ruta, nombre in AJUSTES:
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, ruta) as clave:
                actual, _ = winreg.QueryValueEx(clave, nombre)
        except OSError:
            actual = None
        if actual == 0:
            continue
        with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, ruta, 0, winreg.KEY_SET_VALUE) as clave:
            winreg.SetValueEx(clave, nombre, 0, winreg.REG_DWORD, 0)
        cambios += 1
    return cambios
