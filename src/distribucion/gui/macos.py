"""App Nap de macOS frena los temporizadores de una app sin foco: la ventana y las mediciones se volverían lentas."""
import ctypes
import ctypes.util
import sys

# NSActivityUserInitiatedAllowingIdleSystemSleep | NSActivityLatencyCritical
OPCIONES = 0x00EFFFFF | 0xFF00000000
_actividad = None  # mientras viva, macOS no pone el proceso en App Nap


def evitar_app_nap() -> bool:
    global _actividad
    if sys.platform != "darwin" or _actividad is not None:
        return _actividad is not None
    try:
        ctypes.cdll.LoadLibrary("/System/Library/Frameworks/Foundation.framework/Foundation")
        objc = ctypes.cdll.LoadLibrary(ctypes.util.find_library("objc"))
        objc.objc_getClass.restype = objc.sel_registerName.restype = ctypes.c_void_p
        objc.objc_getClass.argtypes = objc.sel_registerName.argtypes = [ctypes.c_char_p]
        enviar = objc.objc_msgSend
        enviar.restype = ctypes.c_void_p

        def llamar(objeto, selector, *argumentos, tipos=()):
            enviar.argtypes = [ctypes.c_void_p, ctypes.c_void_p, *tipos]
            return enviar(objeto, objc.sel_registerName(selector), *argumentos)

        info = llamar(objc.objc_getClass(b"NSProcessInfo"), b"processInfo")
        motivo = llamar(objc.objc_getClass(b"NSString"), b"stringWithUTF8String:",
                        b"Simulacion y medicion de tiempos", tipos=[ctypes.c_char_p])
        actividad = llamar(info, b"beginActivityWithOptions:reason:", OPCIONES, motivo,
                           tipos=[ctypes.c_uint64, ctypes.c_void_p])
        _actividad = llamar(actividad, b"retain") if actividad else None
    except (OSError, AttributeError, TypeError):
        _actividad = None
    return _actividad is not None
