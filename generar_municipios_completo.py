import json
import os
from collections import defaultdict
from access_parser import AccessParser

print("⏳ Leyendo Presupuestos2026.accdb (cruzando Programas + Gastos Económicos de los 7.242 ayuntamientos)...")
db = AccessParser(r"csv_crudos\Presupuestos2026.accdb")

inv = db.parse_table("tb_inventario")
progs = db.parse_table("tb_cuentasProgramas")
cuentas_eco = db.parse_table("tb_cuentasEconomica")
func = db.parse_table("tb_funcional")
eco = db.parse_table("tb_economica")
provs = db.parse_table("tb_Provincias")

# 1. Catálogo de provincias
catalogo_prov = {}
for i in range(len(provs["Provincia"])):
    cod_p = str(provs["Provincia"][i]).strip().zfill(2)
    catalogo_prov[cod_p] = {
        "nombre": str(provs["Nombre"][i]).strip(),
        "ccaa": str(provs["CCAA"][i]).strip().zfill(2)
    }

# 2. Catálogo de programas (1 y 3 dígitos)
nombres_prog = {}
for i in range(len(progs["cdfgr"])):
    cod = str(progs["cdfgr"][i]).strip()
    nombres_prog[cod] = str(progs["nombre"][i]).strip()

# 3. Catálogo de cuentas económicas de GASTO (tipreig == 'G')
nombres_eco = {}
for i in range(len(cuentas_eco["cdcta"])):
    if str(cuentas_eco["tipreig"][i]).strip().upper() == "G":
        cod = str(cuentas_eco["cdcta"][i]).strip()
        nombres_eco[cod] = str(cuentas_eco["nombre"][i]).strip()

# 4. Localizar todos los Ayuntamientos (AA000)
municipios = {}
for i in range(len(inv["idente"])):
    codente = str(inv["codente"][i]).strip()
    if codente.endswith("AA000"):
        idente = str(inv["idente"][i]).strip()
        cod_ine = codente[:5]
        municipios[idente] = {
            "cod_ine": cod_ine,
            "nombre": str(inv["nombreppal"][i]).strip(),
            "prov": cod_ine[:2]
        }

# 5. Sumar clasificación funcional (Área -> Programa)
gastos_func = defaultdict(lambda: defaultdict(lambda: defaultdict(float)))
for i in range(len(func["idente"])):
    idente = str(func["idente"][i]).strip()
    if idente not in municipios:
        continue
    cdfgr = str(func["cdfgr"][i]).strip()
    if len(cdfgr) < 3:
        continue
    try:
        imp = float(str(func["importe"][i]).strip())
    except ValueError:
        continue
    if imp > 0:
        gastos_func[idente][cdfgr[0]][cdfgr[:3]] += imp

# 6. Sumar clasificación económica de gasto (3 dígitos: Combustible, Vestuario, Luz, etc.)
gastos_eco = defaultdict(lambda: defaultdict(float))
for i in range(len(eco["idente"])):
    if str(eco["tipreig"][i]).strip().upper() != "G":
        continue
    idente = str(eco["idente"][i]).strip()
    if idente not in municipios:
        continue
    cdcta = str(eco["cdcta"][i]).strip()
    if len(cdcta) < 3:
        continue
    try:
        imp = float(str(eco["importe"][i]).strip())
    except ValueError:
        continue
    if imp > 0:
        gastos_eco[idente][cdcta[:3]] += imp

# 7. Construir JSON único enriquecido
resultado = {
    "anio": 2026,
    "provincias": catalogo_prov,
    "catalogo_programas": nombres_prog,
    "catalogo_economico": nombres_eco,
    "municipios": {}
}

con_datos = 0
for idente, info in municipios.items():
    areas_dict = gastos_func.get(idente, {})
    if not areas_dict:
        continue

    areas_lista = []
    for area_cod, progs_dict in areas_dict.items():
        progs_lista = sorted(
            [[p_cod, round(imp, 2)] for p_cod, imp in progs_dict.items()],
            key=lambda x: x[1],
            reverse=True
        )
        areas_lista.append({
            "c": area_cod,
            "i": round(sum(p[1] for p in progs_lista), 2),
            "h": progs_lista
        })
    areas_lista.sort(key=lambda x: x["i"], reverse=True)

    eco_lista = sorted(
        [[e_cod, round(imp, 2)] for e_cod, imp in gastos_eco.get(idente, {}).items()],
        key=lambda x: x[1],
        reverse=True
    )

    resultado["municipios"][info["cod_ine"]] = {
        "n": info["nombre"],
        "p": info["prov"],
        "a": areas_lista,
        "e": eco_lista
    }
    con_datos += 1

ruta_salida = os.path.join("json_listos_github", "todos_municipios.json")
with open(ruta_salida, "w", encoding="utf-8") as f:
    json.dump(resultado, f, ensure_ascii=False, separators=(",", ":"))

tamano_mb = round(os.path.getsize(ruta_salida) / (1024 * 1024), 2)
print(f"🎉 ¡Listo! {con_datos} ayuntamientos con doble desglose (Programas + Económico) en '{ruta_salida}' ({tamano_mb} MB).")
