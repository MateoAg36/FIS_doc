from src.util.database import DataBase


RECEIPT_STATES = ("cobrado", "devuelto", "pendiente")


def get_receipt_report(
    database: DataBase, estado: str | None = None
) -> dict[str, object]:
    if estado is not None and estado not in RECEIPT_STATES:
        raise ValueError("El estado debe ser cobrado, devuelto o pendiente.")

    query = """
        SELECT
            recibo.id,
            inscripcion.nombre || ' ' || inscripcion.apellidos AS usuario,
            activity.category || ' - ' || activity.level AS actividad,
            recibo.importe_centimos,
            recibo.estado
        FROM recibo
        JOIN inscripcion ON inscripcion.id = recibo.inscripcion_id
        JOIN activity ON activity.id = inscripcion.activity_id
    """
    parameters: tuple[str, ...] = ()
    if estado is not None:
        query += " WHERE recibo.estado = ?"
        parameters = (estado,)
    query += " ORDER BY recibo.id"
    receipts = database.executeQuery(query, *parameters)

    totals = database.executeQuery(
        """
        SELECT
            COUNT(*) AS cantidad,
            COUNT(CASE WHEN estado = 'cobrado' THEN 1 END)
                AS cantidad_cobrados,
            COUNT(CASE WHEN estado = 'devuelto' THEN 1 END)
                AS cantidad_devueltos,
            COUNT(CASE WHEN estado = 'pendiente' THEN 1 END)
                AS cantidad_pendientes,
            COALESCE(
                SUM(CASE WHEN estado = 'cobrado' THEN importe_centimos ELSE 0 END),
                0
            ) AS total_ingresos_reales_centimos,
            COALESCE(
                SUM(CASE WHEN estado = 'devuelto' THEN importe_centimos ELSE 0 END),
                0
            ) AS total_devuelto_centimos,
            COALESCE(
                SUM(CASE WHEN estado = 'pendiente' THEN importe_centimos ELSE 0 END),
                0
            ) AS total_pendiente_centimos
        FROM recibo
        """
    )[0]
    return {"recibos": receipts, "resumen": totals}


def consultar_recibos(database: DataBase) -> None:
    print("\n--- PANEL DE CONSULTA DE RECIBOS ---")
    print("1. Todos")
    print("2. Cobrados")
    print("3. Devueltos")
    print("4. Pendientes")
    selections = {
        "1": None,
        "2": "cobrado",
        "3": "devuelto",
        "4": "pendiente",
    }
    selection = input("Filtrar por estado: ").strip()
    if selection not in selections:
        print("Selecciona 1, 2, 3 o 4.")
        return

    report = get_receipt_report(database, selections[selection])
    receipts = report["recibos"]
    if receipts:
        print("\nID | Usuario | Actividad | Importe | Estado")
        for receipt in receipts:
            print(
                f"{receipt['id']} | {receipt['usuario']} | "
                f"{receipt['actividad']} | "
                f"{_format_amount(receipt['importe_centimos'])} | "
                f"{receipt['estado']}"
            )
    else:
        print("\nNo hay recibos para el filtro seleccionado.")

    summary = report["resumen"]
    print("\nRESUMEN GLOBAL")
    print(f"Recibos totales: {summary['cantidad']}")
    print(
        f"Cobrados: {summary['cantidad_cobrados']} | "
        f"Importe: {_format_amount(summary['total_ingresos_reales_centimos'])}"
    )
    print(
        f"Devueltos: {summary['cantidad_devueltos']} | "
        f"Importe: {_format_amount(summary['total_devuelto_centimos'])}"
    )
    print(
        f"Pendientes: {summary['cantidad_pendientes']} | "
        f"Importe: {_format_amount(summary['total_pendiente_centimos'])}"
    )


def _format_amount(amount_centimos: int) -> str:
    euros, centimos = divmod(amount_centimos, 100)
    return f"{euros},{centimos:02d} €"
