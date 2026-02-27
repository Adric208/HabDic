from flask import Flask, render_template, jsonify, request, send_file
import pandas as pd
import os
from io import BytesIO

app = Flask(__name__)

JSON_PATH = "data.json"
CALIFICACION_APROBATORIA = 6.0

COLUMNAS_REQUERIDAS = [
    "id_estudiante",
    "carrera",
    "materia",
    "semestre",
    "ano",
    "calificacion"
]

# ==============================
# UTILIDADES JSON
# ==============================

def guardar_json(df):
    df.to_json(JSON_PATH, orient="records", indent=4)


def cargar_json():
    if not os.path.exists(JSON_PATH):
        return pd.DataFrame(columns=COLUMNAS_REQUERIDAS)

    try:
        return pd.read_json(JSON_PATH)
    except:
        return pd.DataFrame(columns=COLUMNAS_REQUERIDAS)


# ==============================
# VALIDACIÓN CSV FLEXIBLE
# ==============================

def validar_csv(df):

    # Verificar que existan las columnas necesarias
    for col in COLUMNAS_REQUERIDAS:
        if col not in df.columns:
            return False, f"Falta la columna requerida: {col}"

    # Tomar solo columnas necesarias (ignorar extras)
    df = df[COLUMNAS_REQUERIDAS]

    try:
        df["id_estudiante"] = df["id_estudiante"].astype(int)
        df["semestre"] = df["semestre"].astype(int)
        df["ano"] = df["ano"].astype(int)
        df["calificacion"] = pd.to_numeric(df["calificacion"])
    except:
        return False, "Tipos de datos inválidos en el archivo"

    # Validar rango de calificaciones
    if df["calificacion"].min() < 0 or df["calificacion"].max() > 10:
        return False, "Las calificaciones deben estar entre 0 y 10"

    return True, df


# ==============================
# FILTROS
# ==============================

def aplicar_filtros(df, carrera, ano):

    if carrera and carrera != "":
        df = df[df["carrera"] == carrera]

    if ano and ano != "":
        df = df[df["ano"] == int(ano)]

    return df


# ==============================
# RUTA PRINCIPAL
# ==============================

@app.route("/")
def index():
    return render_template("main.html")


# ==============================
# API PRINCIPAL
# ==============================

@app.route("/api/data")
def api_data():

    df_completo = cargar_json()

    # Si no hay datos aún
    if df_completo.empty:
        return jsonify({
            "average": 0,
            "fail_rate": 0,
            "risk_count": 0,
            "materias": {},
            "carreras": {},
            "tendencia": [],
            "riesgo": [],
            "lista_carreras": [],
            "lista_anos": []
        })

    carrera = request.args.get("carrera")
    ano = request.args.get("ano")

    df = aplicar_filtros(df_completo.copy(), carrera, ano)

    # Si el filtro deja vacío
    if df.empty:
        return jsonify({
            "average": 0,
            "fail_rate": 0,
            "risk_count": 0,
            "materias": {},
            "carreras": {},
            "tendencia": [],
            "riesgo": [],
            "lista_carreras": sorted(df_completo["carrera"].unique().tolist()),
            "lista_anos": sorted(df_completo["ano"].unique().tolist())
        })

    # =============================
    # MÉTRICAS GENERALES
    # =============================

    promedio = round(df["calificacion"].mean(), 2)

    fail_rate = round(
        (df["calificacion"] < CALIFICACION_APROBATORIA).mean() * 100, 2
    )

    riesgo = df[df["calificacion"] < CALIFICACION_APROBATORIA]

    # =============================
    # MATERIAS
    # =============================

    materias = (
        df.assign(reprobado=df["calificacion"] < CALIFICACION_APROBATORIA)
        .groupby("materia")["reprobado"]
        .mean()
        .mul(100)
        .round(2)
        .sort_values(ascending=False)
        .head(6)
        .to_dict()
    )

    # =============================
    # CARRERAS
    # =============================

    carreras = (
        df.groupby("carrera")["calificacion"]
        .mean()
        .round(2)
        .sort_values(ascending=False)
        .to_dict()
    )

    # =============================
    # TENDENCIA
    # =============================

    tendencia = (
        df.groupby(["ano", "semestre"])["calificacion"]
        .mean()
        .round(2)
        .reset_index()
    )

    tendencia["label"] = (
        "S" + tendencia["semestre"].astype(str) +
        " " + tendencia["ano"].astype(str)
    )

    # =============================
    # RESPUESTA JSON
    # =============================

    return jsonify({
        "average": promedio,
        "fail_rate": fail_rate,
        "risk_count": riesgo["id_estudiante"].nunique(),
        "materias": materias,
        "carreras": carreras,
        "tendencia": tendencia[["label", "calificacion"]].to_dict(orient="records"),
        "riesgo": riesgo.head(20).to_dict(orient="records"),
        "lista_carreras": sorted(df_completo["carrera"].unique().tolist()),
        "lista_anos": sorted(df_completo["ano"].unique().tolist())
    })


# ==============================
# IMPORTAR CSV → JSON
# ==============================

@app.route("/import", methods=["POST"])
def import_data():

    if "file" not in request.files:
        return jsonify({"error": "No se envió archivo"}), 400

    file = request.files["file"]

    if not file.filename.endswith(".csv"):
        return jsonify({"error": "Solo se permiten archivos CSV"}), 400

    try:
        df = pd.read_csv(file)
    except:
        return jsonify({"error": "CSV inválido o corrupto"}), 400

    valido, resultado = validar_csv(df)

    if not valido:
        return jsonify({"error": resultado}), 400

    guardar_json(resultado)

    return jsonify({"success": "Datos importados correctamente"})


# ==============================
# EXPORTAR JSON → CSV
# ==============================

@app.route("/export")
def export_data():

    df = cargar_json()

    output = BytesIO()
    df.to_csv(output, index=False)
    output.seek(0)

    return send_file(
        output,
        mimetype="text/csv",
        download_name="export.csv",
        as_attachment=True
    )


# ==============================
# RUN
# ==============================

if __name__ == "__main__":
    app.run(debug=True)