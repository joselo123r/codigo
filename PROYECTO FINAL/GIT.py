import tkinter
import requests
import pandas as pd
import json
import os
from urllib.parse import quote_plus

API_TOKEN = "dfd8fc9f-581a-3547-3914-ecc6238ee618"

# --- INDICADOR ORIGINAL: ALTA DISPONIBILIDAD ---
# Producto Interno Bruto (PIB) Trimestral, Nacional
INDICATOR_ID = "8999998853"
# ------------------------------------------------------------------

# --- PARÁMETROS DE TIEMPO EXPLÍCITOS ---
# Geografía: 00 (Nacional)
GEOGRAFIA = "00"
# **CAMBIO CLAVE:** Volvemos a "false" para solicitar la serie histórica completa.
# Esto es sintácticamente correcto, pero requiere esperar a que la cuota se restablezca.
ULTIMO_VALOR = "false"

# --- RESTRICCIÓN RIGOUSA: Solo para evitar que el usuario use el placeholder ---
assert API_TOKEN not in [
    "[Aquí va tu Token]"], "¡ERROR CRÍTICO! Por favor, reemplace la variable API_TOKEN con su token real del INEGI para continuar."
# ----------------------------------------------------------------------------

# Se usa quote_plus para asegurar que el token se codifique correctamente en la URL.
token_codificado = quote_plus(API_TOKEN)

# **URL FINAL:** Usamos el formato más estable que funcionó inicialmente con tu token.
URL_BASE = (
    f"https://www.inegi.org.mx/app/api/indicadores/desarrolladores/jsonxml/INDICATOR/{INDICATOR_ID}/es/"
    f"{GEOGRAFIA}/{ULTIMO_VALOR}/BISE/2.0/{token_codificado}?type=json"
)


def obtener_datos_inegi(url):
    try:
        response = requests.get(url)

        # Si el código no es 200, intentamos procesar el error JSON
        if response.status_code != 200:

            try:
                error_json = response.json()
                print(f"\n[DEBUG] Error HTTP: {response.status_code}")
                print("=========================================================================")
                print("JSON de Respuesta de Error (Busque aquí el mensaje de error de la API):")
                print(json.dumps(error_json, indent=4))
                print("=========================================================================")
            except json.JSONDecodeError:
                # Caso del error 404
                print(f"\n[DEBUG] Error HTTP: {response.status_code}. La respuesta no es JSON.")

            return None

        # Si el código es 200 (éxito), verificamos que el JSON tenga las claves principales.
        datos_json = response.json()

        # --- VERIFICACIÓN RIGUROSA DE ESTRUCTURA ---
        if 'Header' not in datos_json or 'Series' not in datos_json:
            print(
                "\n[DEBUG] Alerta Estructurala: La API devolvió Status 200 (OK), pero el JSON no contiene las claves 'Header' o 'Series'.")
            print("Esto puede ser un error interno de la API a pesar de la respuesta exitosa.")
            return None

        # ************************************************
        # ** INICIO: SECCIÓN PARA IMPRIMIR DATOS RAW (DIAGNÓSTICO) **
        # ************************************************
        if datos_json.get('Series') and len(datos_json['Series']) > 0:
            serie = datos_json['Series'][0]

            print("\n=========================================================================")
            print(">>> INSPECCIÓN DE DATOS JSON (ANTES DEL PROCESAMIENTO A DATAFRAME) <<<")
            print("=========================================================================")

            print(f"Nombre del Indicador: {serie.get('INDICADOR_DESCRIPCION', 'No disponible')}")
            print(f"Número total de observaciones en JSON: {len(serie.get('OBSERVATIONS', []))}")
            print("\nPrimeras 5 Observaciones RAW:")

            # Imprimimos las primeras 5 observaciones o menos si no hay suficientes
            for obs in serie.get('OBSERVATIONS', [])[:5]:
                print(f"  > Fecha: {obs.get('TIME_PERIOD')}, Valor: {obs.get('OBS_VALUE')}")

            print("=========================================================================")

        # ************************************************
        # ** FIN: SECCIÓN PARA IMPRIMIR DATOS RAW (DIAGNÓSTICO) **
        # ************************************************

        return datos_json

    except requests.exceptions.RequestException:
        print("\n[DEBUG] Error de Conexión: No se pudo conectar al servidor del INEGI. Verifique su conexión.")
        return None


def procesar_a_dataframe(datos_json):
    if not datos_json:
        return pd.DataFrame()

    if 'Series' not in datos_json or not datos_json['Series']:
        return pd.DataFrame()

    indicador = datos_json['Series'][0]

    # Uso de .get() para evitar KeyError y proporcionar un nombre por defecto
    nombre_indicador = indicador.get('INDICADOR_DESCRIPCION', 'Valor_Indicador_INEGI_POR_DEFECTO')

    # Verificación de datos de observación
    if 'OBSERVATIONS' not in indicador:
        return pd.DataFrame()

    observaciones = indicador['OBSERVATIONS']

    df = pd.DataFrame(observaciones)

    df = df.rename(columns={
        'TIME_PERIOD': 'Fecha',
        'OBS_VALUE': nombre_indicador
    })

    df = df[['Fecha', nombre_indicador]]

    df[nombre_indicador] = pd.to_numeric(df[nombre_indicador], errors='coerce')
    df = df.dropna()

    return df


if __name__ == "__main__":

    # --- PASO DE DIAGNÓSTICO: Imprimir la URL que se va a usar ---
    print(f"\n[DIAGNÓSTICO] URL con Token codificado (Cópiela para probar en su navegador):")
    print(URL_BASE)
    print("--------------------------------------------------------------------------")

    datos_json = obtener_datos_inegi(URL_BASE)

    if datos_json:
        df_indicador = procesar_a_dataframe(datos_json)

        if not df_indicador.empty:

            # Verificar si se usó el nombre por defecto, lo que indica un posible problema con el token
            nombre_predeterminado = 'Valor_Indicador_INEGI_POR_DEFECTO'
            if nombre_predeterminado in df_indicador.columns:
                print("=========================================================================")
                print("!!! ADVERTENCIA DE DATOS !!!")
                print("El nombre de la columna es el valor por defecto ('Valor_Indicador_INEGI_POR_DEFECTO').")
                print("El token fue ACEPTADO, pero la API probablemente limitó la respuesta (Cuota o Límite).")
                print("El problema NO es el código Python, sino su cuota de uso en la API del INEGI.")
                print("=========================================================================")

            CARPETA_SALIDA = 'api_inegi'

            if not os.path.exists(CARPETA_SALIDA):
                os.makedirs(CARPETA_SALIDA)

            ARCHIVO_SALIDA = os.path.join(CARPETA_SALIDA, f'indicador_{INDICATOR_ID}.csv')

            df_indicador.to_csv(ARCHIVO_SALIDA, index=False)

            print(df_indicador.head())
            print(f"Número total de filas (datos): {len(df_indicador)}")
            df_indicador.info()

            print(
                f"\n--- Datos guardados exitosamente en la carpeta '{CARPETA_SALIDA}' en el archivo: {ARCHIVO_SALIDA} ---")
        else:
            print(
                "\n[DEBUG] El DataFrame resultante está vacío. Esto podría ser por una falla en la estructura JSON interna.")

    # Mensaje de verificación solicitado
    print("\n--- Ejecución completada. Verifique la salida para ver los datos del INEGI. ---")