"""
Registra la punta de las cadenas que ya existían antes de guardarla aparte.

Se ejecuta una sola vez al actualizar:  python -m app.anclar
Da por buenos los extremos actuales y los eventos sin sello que encuentre, así que no
reemplaza un registro existente.
"""
import asyncio

from app.cadena import avanzar, legado, puntas_de, recorrer, sin_sellar
from app.database import get_collection
from app.models import INMUTABLES


async def anclar(col) -> dict:
    """Devuelve, por tipo, lo que se hizo."""
    resultado = {}
    for tipo in INMUTABLES:
        ids = await sin_sellar(col, tipo)
        if ids and not await puntas_de(col).find_one({"_id": f"{tipo}:sin_sello"}):
            await puntas_de(col).insert_one(legado(tipo, ids))
            print(f"{tipo}: registrados {len(ids)} eventos anteriores al sello")
        if await puntas_de(col).find_one({"_id": tipo}):
            resultado[tipo] = "ya tenía punta: no se cambia"
            continue
        _, _, ultimo, problema = await recorrer(col, tipo)
        if problema:
            resultado[tipo] = f"no se ancla: {problema}"
        elif ultimo is None:
            resultado[tipo] = "sin eventos sellados"
        else:
            docs = [d async for d in col.find({"type": tipo, "seq": {"$exists": True}}).sort("seq", 1)]
            await puntas_de(col).insert_one(avanzar(None, tipo, docs))
            resultado[tipo] = f"anclada en la posición {ultimo['seq']}"
    return resultado


async def main():
    for tipo, hecho in (await anclar(get_collection())).items():
        print(f"{tipo}: {hecho}")


if __name__ == "__main__":
    asyncio.run(main())
