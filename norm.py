import pandas as pd
import unicodedata

def quitar_acentos(texto):
    if isinstance(texto, str):
        texto = unicodedata.normalize('NFKD', texto)
        texto = texto.encode('ascii', 'ignore').decode('utf-8')
    return texto

entrada = r"C:\Users\halop\Downloads\Hab\datos_rendimiento_universidad.csv"
salida = r"C:\Users\halop\Downloads\Hab\datos_normalizados.csv"

df = pd.read_csv(entrada)

df.columns = [quitar_acentos(col).lower() for col in df.columns]

for col in df.select_dtypes(include="object").columns:
    df[col] = df[col].map(quitar_acentos)

df.to_csv(salida, index=False)

print(" Archivo normalizado creado:")
print(salida)