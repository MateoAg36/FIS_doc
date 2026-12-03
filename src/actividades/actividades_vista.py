import sqlite3
from decimal import Decimal, InvalidOperation
from pathlib import Path

from src.config import DATABASE
from .actividades_modelo import (
    cancelar_inscripcion,
    get_actividades_disponibles,
    get_inscripciones_cancelables,
    inscribir_no_socio,
    inscribir_socio,
)


def iniciar_inscripcion(db_path: str | Path = DATABASE) -> None:
    print("\n--- NUEVA INSCRIPCIÓN ---")
    group = input("¿Inscripción de socio? (s/n): ").strip().lower()
    if group not in {"s", "n"}:
        print("Indica 's' para socio o 'n' para no socio.")
        return

    try:
        activities = get_actividades_disponibles(db_path, es_socio=group == "s")
        if not activities:
            group_name = "socios" if group == "s" else "no socios"
            print(f"No hay actividades con plazo abierto para {group_name}.")
            return

        dni = input("Introduce el DNI: ").strip()
        if group == "s":
            name = ""
            surname = ""
        else:
            name = input("Introduce el nombre: ").strip()
            surname = input("Introduce los apellidos: ").strip()

        print("\nActividades disponibles:")
        for activity in activities:
            print(
                f"[{activity['id']}] {activity['nombre']} "
                f"({activity['modalidad']} - {activity['nivel']}) | "
                f"{activity['periodicidad']} | Plazas libres: "
                f"{activity['plazas_libres']}"
            )

        selection = input("\nIntroduce el ID de la actividad: ").strip()
        try:
            activity_id = int(selection)
        except ValueError:
            print("El identificador de actividad debe ser numérico.")
            return

        importe_centimos = _prompt_receipt_amount()
        if importe_centimos is None:
            return
        if group == "s":
            receipt = inscribir_socio(
                dni, activity_id, db_path, importe_centimos=importe_centimos
            )
        else:
            receipt = inscribir_no_socio(
                dni,
                name,
                surname,
                activity_id,
                db_path,
                importe_centimos=importe_centimos,
            )
        print("\n--- JUSTIFICANTE DE INSCRIPCIÓN ---")
        print(f"Persona: {receipt['nombre']}")
        print(f"Actividad: {receipt['actividad']} ({receipt['nivel']})")
        print(f"Horario: {receipt['periodicidad']}")
        print(f"ESTADO: {receipt['estado'].upper()}")
        print(f"Importe: {_format_amount(importe_centimos)}")
        print("Estado del recibo: PENDIENTE")
        if receipt.get("posicion_lista_espera") is not None:
            print(
                f"Posición en lista de espera: {receipt['posicion_lista_espera']}"
            )
        print("-----------------------------------")
    except ValueError as error:
        print(f"\nERROR: {error}")
    except sqlite3.Error as error:
        print(f"\nError al acceder a la base de datos: {error}")


def _prompt_receipt_amount() -> int | None:
    while True:
        value = input("Importe del recibo en euros: ").strip().replace(",", ".")
        try:
            amount = Decimal(value)
            if (
                not amount.is_finite()
                or amount < 0
                or amount != amount.quantize(Decimal("0.01"))
            ):
                raise ValueError
            return int(amount * 100)
        except (InvalidOperation, ValueError):
            print("Introduce un importe no negativo con un máximo de dos decimales.")


def _format_amount(amount_centimos: int) -> str:
    euros, centimos = divmod(amount_centimos, 100)
    return f"{euros},{centimos:02d} €"


def iniciar_cancelacion(db_path: str | Path = DATABASE) -> None:
    print("\n--- CANCELAR INSCRIPCIÓN ---")
    dni = input("Introduce tu DNI: ").strip()
    try:
        activities = get_inscripciones_cancelables(dni, db_path)
        if not activities:
            print(
                "No tienes inscripciones activas dentro del plazo de cancelación."
            )
            return

        print("\nInscripciones que puedes cancelar:")
        for activity in activities:
            print(
                f"[{activity['id']}] {activity['nombre']} | "
                f"Estado: {activity['estado']} | "
                f"Fecha límite: {activity['fecha_limite_cancelacion']}"
            )

        selection = input(
            "\nIntroduce el ID de la actividad a cancelar (o 'salir'): "
        ).strip()
        if selection.lower() == "salir":
            return
        try:
            activity_id = int(selection)
        except ValueError:
            print("El identificador de actividad debe ser numérico.")
            return

        cancelar_inscripcion(dni, activity_id, db_path)
        print("La inscripción se ha cancelado correctamente.")
        print("Si había una plaza confirmada, se ha ofrecido a la lista de espera.")
    except ValueError as error:
        print(f"\nERROR: {error}")
    except sqlite3.Error as error:
        print(f"\nError al acceder a la base de datos: {error}")