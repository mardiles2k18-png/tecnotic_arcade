"""Captura las entradas físicas con la SDL2 de EmulationStation para conservar sus índices y GUID."""

import ctypes as ct
from pathlib import Path
from tkinter import messagebox, simpledialog
import xml.etree.ElementTree as ET


PASOS = (
    ("up", "Cruceta arriba"), ("down", "Cruceta abajo"),
    ("left", "Cruceta izquierda"), ("right", "Cruceta derecha"),
    ("a", "Botón A"), ("b", "Botón B"), ("start", "Inicio (Start)"), ("select", "Selección (Select)"),
    ("joystick1up", "Palanca izquierda hacia arriba"), ("joystick1left", "Palanca izquierda hacia la izquierda"),
    ("joystick2up", "Palanca derecha hacia arriba"), ("joystick2left", "Palanca derecha hacia la izquierda"),
    ("x", "Botón X"), ("y", "Botón Y"), ("pageup", "Botón superior izquierdo (L1)"),
    ("pagedown", "Botón superior derecho (R1)"), ("l2", "Gatillo izquierdo (L2)"),
    ("r2", "Gatillo derecho (R2)"), ("l3", "Clic de la palanca izquierda (L3)"),
    ("r3", "Clic de la palanca derecha (R3)"),
)
NECESARIAS = frozenset(("up", "down", "left", "right", "a", "b", "start", "select"))
TITULO = "Configurar mando"


class GuidSDL(ct.Structure):
    _fields_ = [("data", ct.c_uint8 * 16)]


class LectorSDL:
    def __init__(self, raiz):
        carpeta = Path(raiz).resolve()
        ruta = carpeta / "emulationstation" / "SDL2.dll"
        if not ruta.is_file():
            raise OSError("Esta instalación de RetroBat no tiene la biblioteca SDL2 de EmulationStation.")
        self.dll = ct.CDLL(str(ruta))
        self.mando = None
        puntero, entero = ct.c_void_p, ct.c_int
        firmas = {
            "SetHint": (entero, [ct.c_char_p, ct.c_char_p]),
            "GetHintBoolean": (entero, [ct.c_char_p, entero]),
            "InitSubSystem": (entero, [ct.c_uint32]), "QuitSubSystem": (None, [ct.c_uint32]),
            "NumJoysticks": (entero, []), "JoystickNameForIndex": (ct.c_char_p, [entero]),
            "JoystickGetDeviceInstanceID": (ct.c_int32, [entero]),
            "JoystickOpen": (puntero, [entero]), "JoystickClose": (None, [puntero]),
            "JoystickInstanceID": (ct.c_int32, [puntero]), "JoystickName": (ct.c_char_p, [puntero]),
            "JoystickGetGUID": (GuidSDL, [puntero]), "JoystickUpdate": (None, []),
            "JoystickGetAttached": (entero, [puntero]), "PumpEvents": (None, []),
            "JoystickNumAxes": (entero, [puntero]), "JoystickNumButtons": (entero, [puntero]),
            "JoystickNumHats": (entero, [puntero]), "JoystickGetAxis": (ct.c_int16, [puntero, entero]),
            "JoystickGetButton": (ct.c_uint8, [puntero, entero]), "JoystickGetHat": (ct.c_uint8, [puntero, entero]),
        }
        try:
            for nombre, (salida, argumentos) in firmas.items():
                funcion = getattr(self.dll, "SDL_" + nombre)
                funcion.restype = salida
                funcion.argtypes = argumentos
        except AttributeError as error:
            raise OSError("La versión de SDL2 de esta instalación no admite la lectura de mandos.") from error
        # Los diálogos pertenecen a Tk; SDL carece de una ventana con foco.
        clave_foco = b"SDL_JOYSTICK_ALLOW_BACKGROUND_EVENTS"
        self.dll.SDL_SetHint(clave_foco, b"1")
        if not self.dll.SDL_GetHintBoolean(clave_foco, 0):
            raise OSError("La configuración de SDL2 impide leer el mando con el Gestor en primer plano.")
        if self.dll.SDL_InitSubSystem(0x200) != 0:
            raise OSError("SDL2 no pudo iniciar la lectura del mando.")

    def mandos(self):
        self.dll.SDL_PumpEvents()
        return [(i, (self.dll.SDL_JoystickNameForIndex(i) or b"").decode("utf-8", "replace"),
                 self.dll.SDL_JoystickGetDeviceInstanceID(i)) for i in range(self.dll.SDL_NumJoysticks())]

    def abrir(self, indice, instancia):
        self.dll.SDL_PumpEvents()
        self.mando = self.dll.SDL_JoystickOpen(indice)
        if not self.mando or self.dll.SDL_JoystickInstanceID(self.mando) != instancia:
            raise OSError("Cambió la lista de mandos. Vuelve a elegir el mando conectado.")
        nombre = (self.dll.SDL_JoystickName(self.mando) or b"").decode("utf-8", "replace")
        guid = bytes(self.dll.SDL_JoystickGetGUID(self.mando).data).hex()
        if not nombre or guid == "0" * 32:
            raise OSError("SDL2 no pudo identificar este mando.")
        return self.mando, nombre, guid

    def muestra(self):
        self.dll.SDL_PumpEvents()
        self.dll.SDL_JoystickUpdate()
        if not self.dll.SDL_JoystickGetAttached(self.mando):
            raise OSError("Se desconectó el mando. Conéctalo y comienza otra vez.")
        return tuple(tuple(lectura(self.mando, i) for i in range(cantidad(self.mando)))
                     for lectura, cantidad in (
                         (self.dll.SDL_JoystickGetAxis, self.dll.SDL_JoystickNumAxes),
                         (self.dll.SDL_JoystickGetButton, self.dll.SDL_JoystickNumButtons),
                         (self.dll.SDL_JoystickGetHat, self.dll.SDL_JoystickNumHats)))

    def cerrar(self):
        if self.mando:
            self.dll.SDL_JoystickClose(self.mando)
        self.dll.SDL_QuitSubSystem(0x200)


def entradas(reposo, actual):
    ejes, botones, crucetas = actual
    resultado = [("axis", i, 1 if valor > inicial else -1)
                 for i, (inicial, valor) in enumerate(zip(reposo[0], ejes))
                 if abs(valor - inicial) > 16000 and abs(valor) > 10000]
    resultado.extend(("button", i, 1) for i, valor in enumerate(botones) if valor and not reposo[1][i])
    resultado.extend(("hat", i, valor) for i, valor in enumerate(crucetas)
                     if valor in (1, 2, 4, 8) and valor != reposo[2][i])
    return resultado


def perfil(nombre, guid, datos):
    if NECESARIAS - datos.keys():
        raise ValueError("Faltan direcciones o botones básicos en el perfil.")
    for prefijo in ("joystick1", "joystick2"):
        arriba, izquierda = datos.get(prefijo + "up"), datos.get(prefijo + "left")
        if (arriba or izquierda) and not (arriba and izquierda and arriba[0] == izquierda[0] == "axis"
                                          and arriba[1] != izquierda[1]):
            raise ValueError("Cada palanca necesita un eje vertical y otro horizontal.")
    nodo = ET.Element("inputConfig", type="joystick", deviceName=nombre, deviceGUID=guid)
    for accion, (tipo, indice, valor) in {**datos, "hotkey": datos["select"]}.items():
        ET.SubElement(nodo, "input", name=accion, type=tipo, id=str(indice), value=str(valor))
    return nodo


def configurar_mando(padre, raiz):
    """Devuelve el mapa completo o None al cancelar. El llamador guarda el resultado."""
    sdl = LectorSDL(raiz)
    try:
        mandos = sdl.mandos()
        if not mandos:
            raise OSError("RetroBat no detectó ningún mando. Conecta uno y vuelve a intentarlo.")
        numero = 1
        if len(mandos) > 1:
            lista = "\n".join(f"{n}. {nombre}" for n, (_, nombre, _) in enumerate(mandos, 1))
            numero = simpledialog.askinteger(TITULO, f"Elige el número del mando que quieres configurar.\n\n{lista}",
                                              parent=padre, minvalue=1, maxvalue=len(mandos))
            if numero is None:
                return None
        indice, _, instancia = mandos[numero - 1]
        _, nombre, guid = sdl.abrir(indice, instancia)
        if not messagebox.askokcancel(TITULO, f"{nombre}\n\nSuelta los botones, gatillos y palancas. "
                                     "Pulsa Aceptar con el ratón para medir el mando en reposo.", parent=padre):
            return None
        reposo = sdl.muestra()
        if any(reposo[1]) or any(reposo[2]):
            raise ValueError("Había un botón o la cruceta pulsados al medir el reposo. Comienza otra vez.")
        datos = {}
        for accion, etiqueta in PASOS:
            opcional = accion not in NECESARIAS
            if accion in ("joystick1left", "joystick2left"):
                if accion.replace("left", "up") not in datos:
                    continue
                opcional = False
            while True:
                texto = (f"{etiqueta}\n\nMantén ese control pulsado o inclinado y haz clic con el ratón en "
                         + ("Sí. Para omitirlo, pulsa No." if opcional else "Aceptar."))
                if opcional:
                    respuesta = messagebox.askyesnocancel(TITULO, texto, parent=padre)
                    if respuesta is False:
                        break
                else:
                    respuesta = True if messagebox.askokcancel(TITULO, texto, parent=padre) else None
                if respuesta is None:
                    return None
                candidatas = entradas(reposo, sdl.muestra())
                if accion.startswith("joystick"):
                    candidatas = [entrada for entrada in candidatas if entrada[0] == "axis"]
                ocupadas = [asignada for clave, asignada in datos.items()
                            if not (accion.startswith("joystick1") and clave in ("up", "down", "left", "right"))]
                if len(candidatas) == 1 and candidatas[0] not in ocupadas:
                    entrada = candidatas[0]
                    if accion.startswith("joystick") and any(
                        otra[:2] == entrada[:2] for clave, otra in datos.items() if clave.startswith("joystick")
                    ):
                        messagebox.showinfo(TITULO, "Ese eje ya está asignado a una palanca. Prueba el otro eje.",
                                            parent=padre)
                        continue
                    datos[accion] = entrada
                    break
                messagebox.showinfo(TITULO, "Mantén un solo control activo. Para una palanca, inclínala en una "
                                    "dirección. Elige un control que aún esté libre.", parent=padre)
        return perfil(nombre, guid, datos)
    finally:
        sdl.cerrar()
