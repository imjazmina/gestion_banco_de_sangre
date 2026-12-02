"""Gestión de la cita vigente: consultar, reprogramar y cancelar."""
from flask import (Blueprint, render_template, request, redirect,
                   url_for, flash)
from sqlalchemy.exc import SQLAlchemyError

from app.controllers.licenciado.jornada import es_espontanea
from app.controllers.portal import agenda, cuestionario
from app.controllers.portal.programacion import programador
from app.controllers.sesion import requiere_login, usuario_actual
from app.models import db

mi_cita_bp = Blueprint("mi_cita", __name__, url_prefix="/mi-cita")

# La cita que abrió el personal en sala solo admite responder el cuestionario.
SIN_CAMBIOS_ESPONTANEA = ("Esta cita la registró el banco de sangre en la sala. "
                          "No se puede reprogramar ni cancelar desde acá.")


def _espontanea(cita):
    return cita is not None and es_espontanea(cita)


@mi_cita_bp.get("/")
@requiere_login
def ver():
    usuario = usuario_actual()
    cita = agenda.cita_vigente(usuario)
    return render_template(
        "portal/mi_cita.html",
        cita=cita,
        espontanea=_espontanea(cita),
        cuestionario=_estado_cuestionario(cita),
        historial=agenda.historial(usuario),
        etiqueta_tipo=agenda.etiqueta_tipo,
        confirmar=request.args.get("confirmar"))


def _estado_cuestionario(cita):
    """Cuánto del cuestionario previo lleva respondido esta cita."""
    if cita is None:
        return {"respondidas": 0, "total": 0,
                "completo": False, "habilitado": False}
    respondidas, total = cuestionario.avance(cita)
    return {"respondidas": respondidas, "total": total,
            "completo": total > 0 and respondidas >= total,
            "habilitado": cuestionario.habilitado(cita)}


@mi_cita_bp.get("/reprogramar")
@requiere_login
def reprogramar():
    usuario = usuario_actual()
    cita = agenda.cita_vigente(usuario)
    if cita is None:
        flash("No tenés una cita vigente para reprogramar.", "error")
        return redirect(url_for("mi_cita.ver"))
    if _espontanea(cita):
        flash(SIN_CAMBIOS_ESPONTANEA, "error")
        return redirect(url_for("mi_cita.ver"))
    if cuestionario.completo(cita):
        flash("No podés reprogramar porque el cuestionario ya fue enviado.", "error")
        return redirect(url_for("mi_cita.ver"))

    fecha = agenda.parsear_fecha(request.args.get("fecha"))
    dias = agenda.dias(fecha)
    franjas = agenda.franjas_de(fecha) if fecha else []
    sin_horarios = bool(fecha) and not any(f["libres"] > 0 for f in franjas)
    horario = agenda.franja_elegida(fecha, request.args.get("horario", type=int))

    return render_template("portal/reprogramar.html",
                           cita=cita, dias=dias, fecha=fecha,
                           franjas=franjas, sin_horarios=sin_horarios,
                           horario=horario,
                           etiqueta_tipo=agenda.etiqueta_tipo)


@mi_cita_bp.post("/reprogramar")
@requiere_login
def reprogramar_confirmar():
    usuario = usuario_actual()
    cita = agenda.cita_vigente(usuario)
    if cita is None:
        flash("No tenés una cita vigente para reprogramar.", "error")
        return redirect(url_for("mi_cita.ver"))
    if _espontanea(cita):
        flash(SIN_CAMBIOS_ESPONTANEA, "error")
        return redirect(url_for("mi_cita.ver"))

    fecha = agenda.parsear_fecha(request.form.get("fecha"))
    id_horario = request.form.get("horario", type=int)
    if not fecha or not id_horario:
        flash("Elegí una nueva fecha y horario.", "error")
        return redirect(url_for("mi_cita.reprogramar"))

    try:
        agenda.reprogramar(cita, fecha, id_horario)
    except (agenda.ErrorAgenda, SQLAlchemyError) as e:
        db.session.rollback()
        flash(agenda.mensaje_de_error(e), "error")
        return redirect(url_for("mi_cita.reprogramar", fecha=fecha.isoformat()))

    programador.agendar(cita, request.url_root.rstrip("/"))
    flash("Tu cita fue reprogramada.", "ok")
    return redirect(url_for("mi_cita.ver"))


@mi_cita_bp.post("/cancelar")
@requiere_login
def cancelar():
    usuario = usuario_actual()
    cita = agenda.cita_vigente(usuario)
    if cita is None:
        flash("No tenés una cita vigente para cancelar.", "error")
        return redirect(url_for("mi_cita.ver"))
    if _espontanea(cita):
        flash(SIN_CAMBIOS_ESPONTANEA, "error")
        return redirect(url_for("mi_cita.ver"))

    try:
        agenda.cancelar(cita)
        programador.cancelar(cita.id_cita)
    except (agenda.ErrorAgenda, SQLAlchemyError) as e:
        db.session.rollback()
        flash(agenda.mensaje_de_error(e), "error")
        return redirect(url_for("mi_cita.ver"))

    flash("Tu cita fue cancelada. Podés agendar una nueva cuando quieras.", "ok")
    return redirect(url_for("mi_cita.ver"))
