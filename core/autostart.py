"""
Inicio con Windows: entrada en HKCU\\...\\Run.

El nombre del valor NO lleva espacios al principio: hasta la 1.1.4 se usaba
APP_NAME (" ApiPagoElectronico", con un espacio delante) y Windows no lanzaba
esa entrada al iniciar sesión, aunque el Administrador de tareas la mostrara
como habilitada. migrar_nombre_antiguo() cambia la entrada vieja por la nueva.

Las funciones reciben el módulo winreg como parámetro para poder probarlas
en Linux con un registro simulado.
"""
import logging

from config.settings import APP_NAME

logger = logging.getLogger(APP_NAME)

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
# Donde el Administrador de tareas guarda si cada programa de inicio está habilitado.
APPROVED_KEY = r"Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run"

VALUE_NAME = "ApiPagoElectronico"
LEGACY_VALUE_NAME = " ApiPagoElectronico"  # versiones <= 1.1.4 (Windows no la ejecuta)


def _leer(winreg, key_path, nombre):
    """(datos, tipo) del valor, o None si la clave o el valor no existen."""
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path, 0, winreg.KEY_READ) as k:
            return winreg.QueryValueEx(k, nombre)
    except OSError:
        return None


def _borrar(winreg, key_path, nombre):
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path, 0, winreg.KEY_SET_VALUE) as k:
            winreg.DeleteValue(k, nombre)
    except OSError:
        pass


def esta_habilitado(winreg) -> bool:
    return _leer(winreg, RUN_KEY, VALUE_NAME) is not None


def habilitar(winreg, comando: str):
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as k:
        winreg.SetValueEx(k, VALUE_NAME, 0, winreg.REG_SZ, comando)
    # Si alguien lo había deshabilitado en el Administrador de tareas, "Habilitar"
    # en el panel lo vuelve a habilitar también ahí (si no, Windows no lo abre).
    _borrar(winreg, APPROVED_KEY, VALUE_NAME)
    _borrar(winreg, RUN_KEY, LEGACY_VALUE_NAME)
    _borrar(winreg, APPROVED_KEY, LEGACY_VALUE_NAME)


def deshabilitar(winreg):
    for nombre in (VALUE_NAME, LEGACY_VALUE_NAME):
        _borrar(winreg, RUN_KEY, nombre)
        _borrar(winreg, APPROVED_KEY, nombre)


def migrar_nombre_antiguo(winreg) -> bool:
    """
    Cambia la entrada " ApiPagoElectronico" (con espacio) por "ApiPagoElectronico".
    Conserva el comando y el estado habilitado/deshabilitado del Administrador
    de tareas. Devuelve True si había algo que migrar.
    """
    viejo = _leer(winreg, RUN_KEY, LEGACY_VALUE_NAME)
    if viejo is None:
        return False
    comando, tipo = viejo
    if _leer(winreg, RUN_KEY, VALUE_NAME) is None:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as k:
            winreg.SetValueEx(k, VALUE_NAME, 0, tipo, comando)
        aprobado = _leer(winreg, APPROVED_KEY, LEGACY_VALUE_NAME)
        if aprobado is not None:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, APPROVED_KEY, 0, winreg.KEY_SET_VALUE) as k:
                winreg.SetValueEx(k, VALUE_NAME, 0, aprobado[1], aprobado[0])
    _borrar(winreg, RUN_KEY, LEGACY_VALUE_NAME)
    _borrar(winreg, APPROVED_KEY, LEGACY_VALUE_NAME)
    return True


def migrar_al_iniciar():
    """Llamar al arrancar la app (solo hace algo en Windows)."""
    import platform
    if platform.system() != "Windows":
        return
    try:
        import winreg
        if migrar_nombre_antiguo(winreg):
            logger.info("Inicio con Windows: entrada del registro renombrada a '%s' (sin espacio)", VALUE_NAME)
    except Exception as e:
        logger.warning("No se pudo migrar la entrada de inicio con Windows: %s", e)
