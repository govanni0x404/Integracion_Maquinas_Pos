"""Inicio con Windows: nombre sin espacio y migración de la entrada vieja (registro simulado)."""
import pytest

from core import autostart
from core.autostart import RUN_KEY, APPROVED_KEY, VALUE_NAME, LEGACY_VALUE_NAME


class _Clave:
    def __init__(self, reg, path):
        self.reg, self.path = reg, path

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


class FakeWinreg:
    HKEY_CURRENT_USER = "HKCU"
    KEY_READ = 1
    KEY_SET_VALUE = 2
    REG_SZ = 1
    REG_BINARY = 3

    def __init__(self):
        self.claves = {RUN_KEY: {}, APPROVED_KEY: {}}

    def OpenKey(self, root, path, reserved, access):
        if path not in self.claves:
            raise FileNotFoundError(path)
        return _Clave(self, path)

    def QueryValueEx(self, k, nombre):
        try:
            return self.claves[k.path][nombre]
        except KeyError:
            raise FileNotFoundError(nombre)

    def SetValueEx(self, k, nombre, reserved, tipo, datos):
        self.claves[k.path][nombre] = (datos, tipo)

    def DeleteValue(self, k, nombre):
        try:
            del self.claves[k.path][nombre]
        except KeyError:
            raise FileNotFoundError(nombre)


@pytest.fixture
def reg():
    return FakeWinreg()


EXE = '"C:\\ApiPagoElectronico\\ApiPagoElectronico.exe"'
DESHABILITADO = b"\x03" + b"\x00" * 11


def test_nombre_sin_espacios():
    assert VALUE_NAME == VALUE_NAME.strip() and LEGACY_VALUE_NAME != VALUE_NAME


def test_habilitar_usa_nombre_sin_espacio_y_borra_el_viejo(reg):
    reg.claves[RUN_KEY][LEGACY_VALUE_NAME] = (EXE, reg.REG_SZ)
    reg.claves[APPROVED_KEY][VALUE_NAME] = (DESHABILITADO, reg.REG_BINARY)
    autostart.habilitar(reg, EXE)
    assert reg.claves[RUN_KEY] == {VALUE_NAME: (EXE, reg.REG_SZ)}
    assert VALUE_NAME not in reg.claves[APPROVED_KEY]  # vuelve a quedar habilitado en el Adm. de tareas
    assert autostart.esta_habilitado(reg)


def test_deshabilitar_borra_ambos_nombres(reg):
    reg.claves[RUN_KEY][LEGACY_VALUE_NAME] = (EXE, reg.REG_SZ)
    reg.claves[RUN_KEY][VALUE_NAME] = (EXE, reg.REG_SZ)
    autostart.deshabilitar(reg)
    assert reg.claves[RUN_KEY] == {} and not autostart.esta_habilitado(reg)


def test_solo_la_entrada_vieja_no_cuenta_como_habilitado(reg):
    reg.claves[RUN_KEY][LEGACY_VALUE_NAME] = (EXE, reg.REG_SZ)
    assert not autostart.esta_habilitado(reg)


def test_migrar_cambia_el_nombre_y_conserva_comando_y_estado(reg):
    reg.claves[RUN_KEY]["OneDrive"] = ("onedrive.exe", reg.REG_SZ)
    reg.claves[RUN_KEY][LEGACY_VALUE_NAME] = (EXE, reg.REG_SZ)
    reg.claves[APPROVED_KEY][LEGACY_VALUE_NAME] = (DESHABILITADO, reg.REG_BINARY)
    assert autostart.migrar_nombre_antiguo(reg) is True
    assert reg.claves[RUN_KEY] == {"OneDrive": ("onedrive.exe", reg.REG_SZ), VALUE_NAME: (EXE, reg.REG_SZ)}
    assert reg.claves[APPROVED_KEY] == {VALUE_NAME: (DESHABILITADO, reg.REG_BINARY)}


def test_migrar_sin_entrada_vieja_no_hace_nada(reg):
    reg.claves[RUN_KEY][VALUE_NAME] = (EXE, reg.REG_SZ)
    assert autostart.migrar_nombre_antiguo(reg) is False
    assert reg.claves[RUN_KEY] == {VALUE_NAME: (EXE, reg.REG_SZ)}


def test_migrar_con_ambas_conserva_la_nueva(reg):
    reg.claves[RUN_KEY][VALUE_NAME] = ('"D:\\nuevo.exe"', reg.REG_SZ)
    reg.claves[RUN_KEY][LEGACY_VALUE_NAME] = (EXE, reg.REG_SZ)
    assert autostart.migrar_nombre_antiguo(reg) is True
    assert reg.claves[RUN_KEY] == {VALUE_NAME: ('"D:\\nuevo.exe"', reg.REG_SZ)}


def test_migrar_al_iniciar_no_falla_fuera_de_windows():
    autostart.migrar_al_iniciar()
