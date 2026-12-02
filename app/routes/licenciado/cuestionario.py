"""Parte B del cuestionario, en sala."""
from datetime import date, timedelta

from flask import Blueprint, flash, redirect, request, url_for

from app.controllers.comun.acceso import operador_actual, pintar, requiere
from app.controllers.comun.derivacion import externo_vigente
from app.controllers.licenciado import jornada
from app.controllers.licenciado.jornada import ErrorJornada
from app.controllers.portal import cuestionario as parte_a

licenciado_cuestionario_bp = Blueprint(
    "licenciado_cuestionario", __name__, url_prefix="/licenciado")


def _cita_o_volver(cita_id):
    cita = jornada.cita_por_id(cita_id)
    if cita is None:
        flash("No existe esa cita.", "error")
    return cita


@licenciado_cuestionario_bp.get("/atencion/<int:cita_id>/cuestionario")
@requiere("lic", "personal_auth.ingresar")
def ver(cita_id):
    cita = _cita_o_volver(cita_id)
    if cita is None:
        return redirect(url_for("licenciado_agendamientos.lista"))
    if externo_vigente(cita.id_usuario):
        flash("Hay un diferimiento vigente de otro establecimiento. "
              "La evaluación queda desactivada.", "error")
        return redirect(url_for("licenciado_ficha.ver", donor_id=cita.id_usuario,
                                cita=cita.id_cita))
    # Parte A: lo que el donante respondió en el portal. Solo lectura acá.
    filas_a, atencion = parte_a.resumen(cita)
    secciones_a = []
    for seccion in parte_a.SECCIONES:
        items = [(p, valor.split(" — ", 1), marcada)
                 for p, valor, marcada in filas_a if p.seccion == seccion]
        if items:
            secciones_a.append((seccion, items))
    return pintar(
        "licenciado/cuestionario.html",
        cita=cita,
        secciones_a=secciones_a,
        atencion_a=atencion,
        parte_a_completa=parte_a.completo(cita),
        espera_parte_a=jornada.espera_parte_a(cita),
        consentimiento=parte_a.consentimiento_aceptado(cita),
        preguntas=jornada.preguntas_parte_b(),
        respuestas=jornada.respuestas_de(cita),
        motivos=jornada.motivos_cuestionario(cita),
        causas=jornada.causas_cuestionario(),
        hasta=lambda dias: (date.today() + timedelta(days=dias)).strftime("%d/%m/%Y"),
        institucion=jornada.INSTITUCION_LOCAL,
    )


@licenciado_cuestionario_bp.post("/atencion/<int:cita_id>/cuestionario")
@requiere("lic", "personal_auth.ingresar")
def guardar(cita_id):
    cita = _cita_o_volver(cita_id)
    if cita is None:
        return redirect(url_for("licenciado_agendamientos.lista"))
    if externo_vigente(cita.id_usuario):
        flash("Hay un diferimiento vigente de otro establecimiento. "
              "La evaluación queda desactivada.", "error")
        return redirect(url_for("licenciado_ficha.ver", donor_id=cita.id_usuario,
                                cita=cita.id_cita))
    personal = operador_actual()["usuario"]
    try:
        if request.form.get("accion") == "diferir":
            jornada.registrar_diferimiento(
                cita, personal,
                request.form.getlist("id_diferimiento"),
                request.form.get("institucion"),
            )
            flash("La cita quedó como no apta y se registraron los diferimientos.", "ok")
            return redirect(url_for("licenciado_ficha.ver",
                                    donor_id=cita.id_usuario, cita=cita.id_cita))
        jornada.guardar_parte_b(cita, personal, request.form)
    except ErrorJornada as exc:
        flash(str(exc), "error")
        return redirect(url_for("licenciado_cuestionario.ver", cita_id=cita_id))
    return redirect(url_for("licenciado_evaluacion.ver", cita_id=cita_id))
