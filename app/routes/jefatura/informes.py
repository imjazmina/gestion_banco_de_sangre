"""Informes simulados de jefatura."""
from flask import Blueprint, Response, request

from app.controllers.comun.acceso import pintar, requiere
from app.controllers.comun import informes

jefatura_informes_bp = Blueprint("jefatura_informes", __name__, url_prefix="/jefatura")


def _vista():
    desde, hasta, error = informes.leer_periodo(
        request.args.get("desde"), request.args.get("hasta"))
    # Jefatura: sin Diferimientos.
    return informes.presentacion(desde, hasta, error, con_hemovigilancia=False,
                                 con_diferimientos=False)


def _tab(datos):
    pedido = request.args.get("tab") or "donaciones"
    ids = [p["id"] for p in datos["pestanas"]]
    return pedido if pedido in ids else "donaciones"


@jefatura_informes_bp.get("/informes")
@requiere("jef", "personal_auth.ingresar")
def ver():
    datos = _vista()
    return pintar(
        "comun/informes.html",
        datos=datos,
        tab=_tab(datos),
        volver_url="jefatura_inicio.inicio",
        volver="Inicio",
        exportar_url="jefatura_informes.exportar",
    )


@jefatura_informes_bp.get("/informes/exportar")
@requiere("jef", "personal_auth.ingresar")
def exportar():
    datos = _vista()
    tab = _tab(datos)
    nombre = f"{tab}_{datos['desde'].isoformat()}_{datos['hasta'].isoformat()}.csv"
    return Response(
        informes.csv_maqueta(datos, tab),
        mimetype="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{nombre}"'},
    )
