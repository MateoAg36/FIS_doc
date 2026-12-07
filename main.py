import sqlite3
from datetime import date
from pathlib import Path

from src.activities import (
    ActivityCategory,
    ActivityLevel,
    Installation,
    RegistrationsAlreadyOpenError,
    Weekday,
    add_activity,
    assign_activity_to_installation,
    estimate_historical_activity_capacity,
    get_available_installations,
    get_installations,
    list_installation_conflicts,
    list_activities,
    list_unassigned_activities,
    migrate_activity_installation,
    validate_times,
    validate_start_date,
)
from src.actividades.actividades_modelo import migrate_cancellation_status
from src.control_plazas import control_plazas
from src.config import CONSTRAINTS, DATA, DATABASE, SCHEMA
from src.actividades.actividades_vista import iniciar_cancelacion, iniciar_inscripcion
from src.asistencia import (
    iniciar_registro_asistencia,
    migrate_attendance_installation,
)
from src.ocupacion_instalaciones import iniciar_consulta_ocupacion
from src.comparacion_ocupacion import iniciar_consulta_ocupacion_real
from src.recibos import consultar_recibos
from src.informe_demanda import iniciar_informe_demanda
from src.fechas_inscripcion import (
    configurar_inscripciones,
    migrate_registration_dates,
)
from src.util.database import DataBase
from src.util.pretty_tables import print_table
from src.util.unexpectedException import UnexpectedException


from src.remesas import generar_remesa
from src.usuarios.registro_usuarios_vista import (
    iniciar_registro_no_socio,
    iniciar_registro_socio,
)
from src.usuarios.registrar_usuarios import migrar_genero


def main() -> None:
    database_exists = Path(DATABASE).is_file()
    database = DataBase(DATABASE)
    try:
        database.executeScript(SCHEMA)
        migrar_genero(database)
        migrate_registration_dates(database)
        migrate_activity_installation(database)
        migrate_attendance_installation(database)
        migrate_cancellation_status(database)
        database.executeScript(CONSTRAINTS)
        if not database_exists:
            # Comment this line to create an empty database instead.
            database.executeScript(DATA)
        run_menu(database)
    except UnexpectedException as error:
        print(f"Error al acceder a la base de datos: {error}")


def run_menu(database: DataBase) -> None:
    while True:
        conflicts = list_installation_conflicts(database)
        registration_state = database.executeQuery(
            """
            SELECT member_registration_status, non_member_registration_status
            FROM offer WHERE id = 1
            """
        )
        if not registration_state:
            raise UnexpectedException("No se ha inicializado la oferta de actividades.")
        member_status = registration_state[0]["member_registration_status"]
        non_member_status = registration_state[0]["non_member_registration_status"]
        state_label = (
            "ABIERTAS"
            if "open" in {member_status, non_member_status}
            else (
                "CERRADAS"
                if member_status == non_member_status == "closed"
                else "PROGRAMADAS"
            )
        )
        print_table("CENTRO DEPORTIVO", ["Inscripciones"], [[state_label]])
        menu_options = [] if conflicts else [["1", "Añadir actividad"]]
        if conflicts:
            display_existing_conflicts(database, conflicts)
            print("Las altas están bloqueadas hasta resolver los solapamientos.")
        menu_options.extend(
            [
                ["2", "Ver actividades"],
                ["3", "Asignar instalación"],
                ["4", "Gestionar inscripciones globales"],
                ["5", "Inscribir persona"],
                ["6", "Controlar plazas e inscripciones"],
                ["7", "Cancelar inscripción"],
                ["8", "Registrar nuevo usuario (no socio)"],
                ["9", "Registrar nuevo socio"],
                ["10", "Registrar asistencia"],
                ["11", "Consultar ocupación por espacio"],
                ["12", "Comparar ocupación planificada y real"],
                ["13", "Consultar recibos"],
                ["14", "Generar remesa mensual"],
                ["15", "Comparar demanda de actividades"],
                ["0", "Salir"],
            ]
        )
        print_table("MENÚ PRINCIPAL", ["Opción", "Acción"], menu_options)
        option = input("Selecciona una opción: ").strip()

        if option == "0":
            print("Hasta luego.")
            return
        if option == "1":
            if conflicts:
                print("No se pueden añadir actividades hasta resolver los solapamientos.")
                continue
            try:
                activity = create_activity_from_input(database)
                if activity is None:
                    continue
                installation = activity["installation"] or "Pendiente de asignación"
                print_table(
                    "Actividad añadida correctamente",
                    ["Categoría", "Nivel", "Instalación", "Días", "Horario",
                     "Capacidad", "Ocupación"],
                    [[
                        activity["category"],
                        activity["level"],
                        installation,
                        ", ".join(activity["weekdays"]),
                        f"{activity['start_time']} - {activity['end_time']}",
                        f"{activity['available_places']} plazas",
                        "0% (0 plazas)",
                    ]],
                )
            except ValueError as error:
                print(f"Datos no válidos: {error}")
            except RegistrationsAlreadyOpenError as error:
                print(error)
            except UnexpectedException as error:
                print(f"Error al acceder a la base de datos: {error}")
            continue

        if option == "2":
            try:
                activities = list_activities(database)
                if activities:
                    display_activities(activities)
                else:
                    print("Todavía no hay actividades en la oferta.")
            except UnexpectedException as error:
                print(f"Error al acceder a la base de datos: {error}")
            continue

        if option == "3":
            try:
                _assign_installation_from_input(database)
            except ValueError as error:
                print(error)
            except UnexpectedException as error:
                print(f"Error al acceder a la base de datos: {error}")
            continue
        if option == "4":
            try:
                _open_registration_period_from_input(database)
            except UnexpectedException as error:
                print(f"Error al acceder a la base de datos: {error}")
            continue
        if option == "5":
            iniciar_inscripcion(database.dbname)
            continue
        if option == "6":
            try:
                control_plazas(database)
            except UnexpectedException as error:
                print(f"Error al acceder a la base de datos: {error}")
            continue
        if option == "7":
            iniciar_cancelacion(database.dbname)
            continue
        if option == "8":
            try:
                iniciar_registro_no_socio(database.dbname)
            except UnexpectedException as error:
                print(f"Error al acceder a la base de datos: {error}")
            continue
        if option == "9":
            try:
                iniciar_registro_socio(database.dbname)
            except UnexpectedException as error:
                print(f"Error al acceder a la base de datos: {error}")
            continue
        if option == "10":
            try:
                iniciar_registro_asistencia(database)
            except ValueError as error:
                print(f"Datos no válidos: {error}")
            except UnexpectedException as error:
                print(f"Error al acceder a la base de datos: {error}")
            continue
        if option == "11":
            try:
                iniciar_consulta_ocupacion(database)
            except ValueError as error:
                print(f"Datos no válidos: {error}")
            except UnexpectedException as error:
                print(f"Error al acceder a la base de datos: {error}")
            continue
        if option == "12":
            try:
                iniciar_consulta_ocupacion_real(database)
            except ValueError as error:
                print(f"Datos no válidos: {error}")
            except UnexpectedException as error:
                print(f"Error al acceder a la base de datos: {error}")
            continue
        if option == "13":
            try:
                consultar_recibos(database)
            except UnexpectedException as error:
                print(f"Error al acceder a la base de datos: {error}")
            continue
        if option == "14":
            month = input("Mes de la remesa (AAAA-MM): ").strip()
            try:
                output_path = generar_remesa(database.dbname, month)
                print(f"Remesa generada correctamente: {output_path}")
            except ValueError as error:
                print(f"Datos no válidos: {error}")
            except (sqlite3.Error, OSError) as error:
                print(f"Error al generar la remesa: {error}")
            continue
        if option == "15":
            try:
                iniciar_informe_demanda(database)
            except ValueError as error:
                print(f"No se pudo generar el informe: {error}")
            except UnexpectedException as error:
                print(f"Error al acceder a la base de datos: {error}")
            continue

        print(
            "Opción no válida. Elige 1, 2, 3, 4, 5, 6, 7, 8, 9, "
            "10, 11, 12, 13, 14, 15 o 0."
        )


def display_activities(activities: list[dict[str, object]]) -> None:
    print_table(
        "ACTIVIDADES DISPONIBLES",
        ["ID", "Categoría", "Nivel", "Instalación", "Días", "Inicio",
         "Horario", "Ocupación"],
        [
            [
                activity["id"],
                activity["category"],
                activity["level"],
                activity["installation"] or "Sin asignar",
                ", ".join(activity["weekdays"]),
                activity["start_date"] or "Sin asignar",
                f"{activity['start_time']} - {activity['end_time']}",
                f"{activity['occupied_places']}/{activity['available_places']} "
                f"({activity['occupancy_percentage']}%)",
            ]
            for activity in activities
        ],
    )


def display_existing_conflicts(
    database: DataBase, conflicts: list[dict[str, object]] | None = None
) -> None:
    if conflicts is None:
        conflicts = list_installation_conflicts(database)
    if not conflicts:
        return

    print_table(
        "SOLAPAMIENTOS EXISTENTES",
        ["Actividad 1", "Horario 1", "Actividad 2", "Horario 2", "Instalación",
         "Día"],
        [
            [
                conflict["first_activity_id"],
                f"{conflict['first_start_time']}-{conflict['first_end_time']}",
                conflict["second_activity_id"],
                f"{conflict['second_start_time']}-{conflict['second_end_time']}",
                conflict["installation"],
                conflict["weekday"],
            ]
            for conflict in conflicts
        ],
    )
    print("Usa «Asignar instalación a una actividad» para resolverlos.")


def create_activity_from_input(database: DataBase) -> dict[str, object] | None:
    category = _choose_option("Categoría", list(ActivityCategory))
    level = _choose_option("Nivel", list(ActivityLevel))
    weekdays = _choose_weekdays()
    while True:
        start_date = input(
            "Fecha de inicio de la actividad (AAAA-MM-DD): "
        ).strip()
        try:
            validate_start_date(start_date)
            break
        except ValueError as error:
            print(error)

    while True:
        start_time = input("Hora de inicio (HH:MM): ").strip()
        end_time = input("Hora de fin (HH:MM): ").strip()
        try:
            validate_times(start_time, end_time)
            break
        except ValueError as error:
            print(error)

    installations = get_available_installations(
        database, category, weekdays, start_time, end_time
    )
    if not installations:
        raise ValueError(
            "No hay instalaciones compatibles y disponibles para ese horario."
        )
    print_table(
        "INSTALACIONES COMPATIBLES Y DISPONIBLES",
        ["ID", "Instalación"],
        [[installation["id"], installation["name"]] for installation in installations],
    )
    installation_ids = {
        int(installation["id"]) for installation in installations
    }
    installation_names = {
        int(installation["id"]): str(installation["name"])
        for installation in installations
    }
    capacity_estimate = None
    while True:
        selection = input(
            "ID de instalación, A para elegir automáticamente o Q para cancelar: "
        ).strip().lower()
        if selection == "q":
            print("Creación cancelada.")
            return None
        if selection == "a":
            capacity_estimate = estimate_historical_activity_capacity(
                database,
                category,
                level,
                installation_ids=installation_ids,
            )
            if capacity_estimate is None:
                print(
                    "No hay histórico suficiente para elegir automáticamente; "
                    "selecciona una instalación."
                )
                continue
            installation_id = capacity_estimate["installation_id"]
            break
        try:
            installation_id = int(selection)
        except ValueError:
            print("Selecciona un ID de la lista, A o Q.")
            continue
        if installation_id in installation_ids:
            break
        print("Selecciona un ID de instalación de la lista.")

    if capacity_estimate is None:
        capacity_estimate = estimate_historical_activity_capacity(
            database,
            category,
            level,
            installation_ids={installation_id},
        )

    if capacity_estimate is None:
        print(
            "No hay suficiente asistencia histórica compatible; "
            "introduce el número de plazas manualmente."
        )
        while True:
            places = input("Número de plazas: ").strip()
            try:
                available_places = int(places)
                if available_places <= 0:
                    raise ValueError
                break
            except ValueError:
                print("El número de plazas debe ser un entero mayor que cero.")
    else:
        available_places = capacity_estimate["recommended_places"]
        print(
            f"Plazas estimadas: {available_places}. Promedio de asistencia "
            f"histórica: {capacity_estimate['average_attendance']:.1f}; "
            f"espacio de referencia: "
            f"{capacity_estimate['reference_installation']} "
            f"(ocupación histórica "
            f"{capacity_estimate['installation_attendance_rate']:.1%})."
        )

    print_table(
        "RESUMEN DE LA ACTIVIDAD",
        ["Categoría", "Nivel", "Días", "Fecha de inicio", "Horario", "Plazas",
         "Instalación"],
        [[
            category.value,
            level.value,
            ", ".join(day.value for day in weekdays),
            start_date,
            f"{start_time} - {end_time}",
            available_places,
            installation_names[installation_id],
        ]],
    )
    answer = input("¿Guardar la actividad? (s/n): ").strip().lower()
    if answer not in {"s", "si", "sí"}:
        print("Creación cancelada.")
        return None

    return add_activity(
        database,
        category,
        level,
        weekdays,
        start_time,
        end_time,
        available_places,
        installation_id=installation_id,
        start_date=start_date,
    )


def _assign_installation_from_input(database: DataBase) -> None:
    activities = list_unassigned_activities(database)
    if not activities:
        print("Todavía no hay actividades pendientes de asignación.")
        return

    print_table(
        "ACTIVIDADES SIN ASIGNAR",
        ["ID", "Categoría", "Nivel", "Días", "Horario"],
        [
            [
                activity["id"],
                activity["category"],
                activity["level"],
                ", ".join(activity["weekdays"]),
                f"{activity['start_time']}-{activity['end_time']}",
            ]
            for activity in activities
        ],
    )

    selection = input("\nIntroduce el ID o nombre de la actividad: ").strip()
    activity = _find_activity_by_reference(activities, selection)
    if activity is None:
        print("No existe una actividad con ese identificador o nombre.")
        return

    installations = get_installations(database, activity["category"])
    if not installations:
        print("No hay instalaciones compatibles disponibles.")
        return
    installation = _choose_installation(installations)

    print_table(
        "RESUMEN DE LA ASIGNACIÓN",
        ["ID", "Actividad", "Días", "Fecha de inicio", "Horario", "Plazas",
         "Ocupación", "Espacio"],
        [[
            activity["id"],
            f"{activity['category']} - {activity['level']}",
            ", ".join(activity["weekdays"]),
            activity["start_date"] or "Sin asignar",
            f"{activity['start_time']} - {activity['end_time']}",
            activity["available_places"],
            f"{activity['occupied_places']}/{activity['available_places']} "
            f"({activity['occupancy_percentage']}%)",
            installation["name"],
        ]],
    )
    answer = input("¿Guardar la asignación? (s/n): ").strip().lower()
    if answer not in {"s", "si", "sí"}:
        print("Operación cancelada.")
        return

    assigned = assign_activity_to_installation(
        database, activity["id"], installation["id"]
    )
    print_table(
        "Instalación asignada",
        ["Actividad", "Instalación"],
        [[activity["id"], assigned["installation"]]],
    )


def _open_registration_period_from_input(database: DataBase) -> None:
    print("Elige una acción para socios y otra para no socios.")
    print_table(
        "GESTIÓN GLOBAL DE INSCRIPCIONES",
        ["Opción", "Acción"],
        [
            ["1", "Programar apertura y cierre"],
            ["2", "Abrir ahora"],
            ["3", "Cerrar ahora"],
            ["4", "No cambiar"],
        ],
    )
    member_action = _choose_registration_action("socios")
    non_member_action = _choose_registration_action("no socios")

    member_start = member_end = None
    non_member_start = non_member_end = None
    if member_action == "schedule":
        member_start, member_end = _prompt_registration_dates("socios")
    if non_member_action == "schedule":
        non_member_start, non_member_end = _prompt_registration_dates("no socios")

    try:
        result = configurar_inscripciones(
            database,
            member_action,
            non_member_action,
            member_start,
            member_end,
            non_member_start,
            non_member_end,
        )
    except ValueError as error:
        print(f"Datos no válidos: {error}")
        return

    registration_rows = []
    for group, status_key, start_key, end_key in (
        (
            "Socios",
            "member_registration_status",
            "member_registration_start",
            "member_registration_end",
        ),
        (
            "No socios",
            "non_member_registration_status",
            "non_member_registration_start",
            "non_member_registration_end",
        ),
    ):
        status = result[status_key]
        period = (
            f"{result[start_key] or 'sin inicio programado'} - "
            f"{result[end_key] or 'sin cierre programado'}"
            if status == "scheduled"
            else "-"
        )
        registration_rows.append([group, status, period])
    print_table(
        "ESTADO GLOBAL DE INSCRIPCIÓN ACTUALIZADO",
        ["Grupo", "Estado", "Periodo"],
        registration_rows,
    )
    print("El cambio se aplica simultáneamente a todas las actividades.")


def _choose_registration_action(group: str) -> str:
    options = {
        "1": "schedule",
        "2": "open",
        "3": "close",
        "4": "keep",
    }
    while True:
        selection = input(f"Acción para {group} (1/2/3/4): ").strip()
        if selection in options:
            return options[selection]
        print("Selecciona 1, 2, 3 o 4.")


def _prompt_registration_dates(group: str) -> tuple[str, str]:
    while True:
        start_value = input(
            f"Fecha de apertura para {group} (AAAA-MM-DD, hoy o posterior): "
        ).strip()
        start_date = _parse_input_date(start_value, "apertura")
        if start_date is None:
            continue
        if start_date < date.today():
            print("La fecha de apertura no puede ser anterior a hoy.")
            continue

        end_value = input(
            f"Fecha de cierre para {group} (AAAA-MM-DD, posterior a la apertura): "
        ).strip()
        end_date = _parse_input_date(end_value, "cierre")
        if end_date is None:
            continue
        if end_date <= start_date:
            print("La fecha de cierre debe ser posterior a la de apertura.")
            continue
        return start_date.isoformat(), end_date.isoformat()


def _parse_input_date(value: str, field: str) -> date | None:
    try:
        parsed_date = date.fromisoformat(value)
    except ValueError:
        print(f"La fecha de {field} debe tener el formato AAAA-MM-DD.")
        return None
    if parsed_date.isoformat() != value:
        print(f"La fecha de {field} debe tener el formato AAAA-MM-DD.")
        return None
    return parsed_date


def _find_activity_by_reference(
    activities: list[dict[str, object]], selection: str
) -> dict[str, object] | None:
    if not selection:
        return None

    try:
        activity_id = int(selection)
    except ValueError:
        activity_id = None

    normalized_selection = selection.strip().lower()
    for activity in activities:
        activity_name = (
            f"{activity['category']} {activity['level']}"
        ).lower()
        category_name = str(activity["category"]).lower()
        level_name = str(activity["level"]).lower()
        if activity_id is not None and activity["id"] == activity_id:
            return activity
        if normalized_selection in {activity_name, category_name, level_name}:
            return activity
        if normalized_selection in {
            f"{activity['category']} - {activity['level']}",
            f"{activity['category']} {activity['level']}",
        }:
            return activity
    return None


def _choose_option(
    title: str, options: list[ActivityCategory | ActivityLevel]
) -> ActivityCategory | ActivityLevel:
    print_table(
        title.upper(),
        ["Opción", "Valor"],
        [[index, option.value] for index, option in enumerate(options, start=1)],
    )

    while True:
        selection = input("Selecciona una opción: ").strip()
        try:
            index = int(selection) - 1
            if 0 <= index < len(options):
                return options[index]
        except ValueError:
            pass
        print("Selección no válida.")


def _choose_weekdays() -> list[Weekday]:
    weekdays = list(Weekday)
    selected = []
    while True:
        print_table(
            "DÍAS SELECCIONADOS",
            ["Día"],
            [[weekday.value] for weekday in selected] or [["Ninguno"]],
        )
        print("Selecciona un día para añadirlo o 0 para terminar:")
        weekday_options = [
            [index, weekday.value, "Añadido" if weekday in selected else ""]
            for index, weekday in enumerate(weekdays, start=1)
        ]
        weekday_options.append([0, "Terminar selección", ""])
        print_table("DÍAS DISPONIBLES", ["Opción", "Día", "Estado"], weekday_options)

        selection = input("Día: ").strip()
        try:
            index = int(selection)
            if index == 0:
                if selected:
                    return selected
                print("Selecciona al menos un día.")
                continue
            if 1 <= index <= len(weekdays):
                weekday = weekdays[index - 1]
                if weekday in selected:
                    print(f"{weekday.value} ya está seleccionado.")
                else:
                    selected.append(weekday)
                continue
        except ValueError:
            pass
        print("Selecciona un número de día válido.")


def _choose_installation(installations: list[Installation]) -> Installation:
    if not installations:
        raise ValueError("No hay instalaciones compatibles disponibles.")
    print_table(
        "INSTALACIONES DISPONIBLES",
        ["Opción", "Instalación"],
        [
            [index, installation["name"]]
            for index, installation in enumerate(installations, start=1)
        ],
    )

    while True:
        selection = input("Selecciona una instalación: ").strip()
        try:
            index = int(selection) - 1
            if 0 <= index < len(installations):
                return installations[index]
        except ValueError:
            pass
        print("Selección no válida.")


if __name__ == "__main__":
    main()
