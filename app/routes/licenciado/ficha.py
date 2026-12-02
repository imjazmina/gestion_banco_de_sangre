"""Ficha interna del donante."""
from flask import Blueprint, flash, redirect, request, url_for

from app.controllers.comun.acceso import operador_actual, pintar, requiere
from app.controllers.comun.derivacion import ErrorDerivacion, pendientes, registrar
from app.controllers.licenciado import jornada
from app.controllers.licenciado.jornada import ErrorJornada
from app.models import RegistroDiferimiento, db

licenciado_ficha_bp = Blueprint("licenciado_ficha", __name__, url_prefix="/licenciado")


@licenciado_ficha_bp.get("/ficha/<int:donor_id>")
@requiere("lic", "personal_auth.ingresar")
def ver(donor_id):
    datos = jornada.ficha(donor_id)
    if datos is None:
        flash("No existe ese donante.", "error")
        return redirect(url_for("licenciado_agendamientos.lista"))
    return _pintar_ficha(donor_id, datos,
                         id_cita=request.args.get("cita", type=int),
                         volver=request.args.get("de", "agendamientos"),
                         espontaneo=request.args.get("espontaneo") == "1")


def _pintar_ficha(donor_id, datos, id_cita=None, volver="agendamientos",
                  espontaneo=False):
    # `cita` dice desde qué turno se abrió la ficha; `de` desde qué pantalla.
    cita_actual = None
    if id_cita is not None:
        cita_actual = jornada.cita_por_id(id_cita)
        if cita_actual is not None and cita_actual.id_usuario != donor_id:
            cita_actual = None
    if volver == "inicio":
        volver_url, volver_texto = url_for("licenciado_inicio.inicio"), "Inicio"
    else:
        volver_url, volver_texto = url_for("licenciado_agendamientos.lista"), "Agendamientos"
    cita_flujo = cita_actual or datos["cita_abierta"]
    # «Habilitar cuestionario» solo desde el panel de atención sin
    # agendamiento, y si no hay cita en curso ni diferimiento vigente.
    habilitar = espontaneo and cita_flujo is None and not datos["vigentes"]
    return pintar("licenciado/ficha.html", cita_actual=cita_actual,
                  volver_url=volver_url, volver_texto=volver_texto,
                  derivables=_derivables(donor_id),
                  habilitar=habilitar,
                  espera_parte_a=cita_flujo is not None and jornada.espera_parte_a(cita_flujo),
                  **datos)


@licenciado_ficha_bp.post("/ficha/<int:donor_id>/habilitar")
@requiere("lic", "personal_auth.ingresar")
def habilitar(donor_id):
    datos = jornada.ficha(donor_id)
    if datos is None:
        flash("No existe ese donante.", "error")
        return redirect(url_for("licenciado_inicio.inicio"))
    try:
        cita = jornada.habilitar_cuestionario(datos["donante"],
                                              operador_actual()["usuario"])
    except ErrorJornada as exc:
        # Se pinta en la misma respuesta: tras un redirect el aviso se pierde.
        flash(str(exc), "error")
        return _pintar_ficha(donor_id, jornada.ficha(donor_id),
                             volver="inicio", espontaneo=True)
    return redirect(url_for("licenciado_cuestionario.ver", cita_id=cita.id_cita))


def _derivables(donor_id):
    registros = (RegistroDiferimiento.query
                 .filter_by(id_donante=donor_id)
                 .order_by(RegistroDiferimiento.id_registro)
                 .all())
    return pendientes(registros)


@licenciado_ficha_bp.post("/ficha/<int:donor_id>/derivar")
@requiere("lic", "personal_auth.ingresar")
def derivar(donor_id):
    registro = db.session.get(RegistroDiferimiento, request.form.get("id_registro", type=int))
    if registro is None or registro.id_donante != donor_id:
        flash("Ese diferimiento no es de este donante.", "error")
        return redirect(url_for("licenciado_ficha.ver", donor_id=donor_id))
    try:
        registrar(registro, operador_actual()["usuario"],
                  request.form.get("motivo"))
        flash("Atención registrada.", "ok")
    except ErrorDerivacion as exc:
        flash(str(exc), "error")
    return redirect(url_for("licenciado_ficha.ver", donor_id=donor_id))
