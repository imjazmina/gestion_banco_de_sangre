"""Inicio de jefatura: citaciones del día de consejería."""
from flask import Blueprint

from app.controllers.comun.acceso import pintar, requiere
from app.controllers.comun.informes import vista_previa
from app.controllers.jefatura import consejeria
from app.models import Usuario, db

jefatura_inicio_bp = Blueprint("jefatura_inicio", __name__, url_prefix="/jefatura")

COLORES = {
    "Pendiente": "#2563EB",
    "Confirmada": "#0891B2",
    "Realizada": "#059669",
    "Ausente": "#D97706",
    "Cancelada": "#6B7280",
}


@jefatura_inicio_bp.get("/")
@requiere("jef", "personal_auth.ingresar")
def inicio():
    # Sin las «Pendiente» (no confirmadas por el donante). Las confirmadas
    # se cuentan y muestran como «Pendiente» de atención, igual que la
    # agenda de Licenciado/a. Los estados de la base no cambian.
    filas = consejeria.citaciones()
    orden = ["Pendiente", "Realizada", "Ausente", "Cancelada"]
    total = len(filas) or 1
    resumen = []
    for estado in orden:
        n = sum(1 for c in filas if consejeria.estado_lista(c.estado) == estado)
        resumen.append({"estado": estado, "n": n, "pct": round(100 * n / total, 1),
                        "color": COLORES[estado]})
    por_atender = [c for c in filas if c.estado == "Confirmada"]
    # Jefatura no ve diferimientos: la vista previa no los trae.
    previa = vista_previa(con_diferimientos=False)
    return pintar(
        "jefatura/inicio.html",
        resumen=resumen,
        proxima=_fila(por_atender[0]) if por_atender else None,
        siguientes=[_fila(c) for c in por_atender[1:4]],
        previa=previa,
    )


def _fila(citacion):
    donante = db.session.get(Usuario, citacion.id_donante)
    return {
        "id": citacion.id_citacion,
        "hora": citacion.fecha_hora.strftime("%d/%m %H:%M") if citacion.fecha_hora else (
            citacion.horario.hora_inicio.strftime("%H:%M") if citacion.horario else "—"),
        "donante": donante.nombre_completo if donante else "—",
        "ci": donante.documento if donante else "",
        "estado": citacion.estado,
        "estadoLista": consejeria.estado_lista(citacion.estado),
    }
