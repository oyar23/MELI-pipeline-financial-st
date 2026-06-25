import json
import pandas as pd
from config import BRONZE_DIR, SILVER_DIR

def transform_section(section_dict, period_type, category):
    """
    Toma un diccionario de sección crudo {fecha: {metrica: valor}} 
    y lo transforma en un DataFrame unpivoted (formato largo).
    """
    if not section_dict:
        return pd.DataFrame()
    
    # Cargar en DataFrame: columnas son fechas, índice son métricas
    df = pd.DataFrame(section_dict)
    
    # Transponer columnas (fechas) y filas (métricas) a formato largo
    df_stacked = df.stack(future_stack=True).reset_index()
    df_stacked.columns = ['codigo_metrica', 'fecha', 'valor']
    
    # Agregar metadatos de clasificación
    df_stacked['periodo_tipo'] = period_type
    df_stacked['categoria'] = category
    
    return df_stacked

def transform_financial_data(ticker_symbol: str):
    """
    Lee los datos crudos de la capa Bronce, realiza la limpieza, 
    normalización y transposición de datos, y los guarda en la capa Plata.
    """
    raw_file = BRONZE_DIR / f"{ticker_symbol}_raw.json"
    print(f"Iniciando transformación para: {ticker_symbol} desde {raw_file}...")
    
    if not raw_file.exists():
        raise FileNotFoundError(f"No se encontró el archivo crudo en la capa Bronce: {raw_file}")
        
    with open(raw_file, "r", encoding="utf-8") as f:
        raw_data = json.load(f)
        
    info = raw_data.get("info", {})
    moneda_original = info.get("moneda", "USD")
    
    # Lista para almacenar los DataFrames transformados de cada sección
    dfs = []
    
    # Mapeo de secciones JSON con su clasificación
    sections_mapping = [
        ("financials_annual", "Annual", "Income Statement"),
        ("financials_quarterly", "Quarterly", "Income Statement"),
        ("balance_sheet_annual", "Annual", "Balance Sheet"),
        ("balance_sheet_quarterly", "Quarterly", "Balance Sheet"),
        ("cashflow_annual", "Annual", "Cash Flow"),
        ("cashflow_quarterly", "Quarterly", "Cash Flow")
    ]
    
    for key, period, category in sections_mapping:
        section_data = raw_data.get(key, {})
        df_sec = transform_section(section_data, period, category)
        if not df_sec.empty:
            dfs.append(df_sec)
            
    if not dfs:
        raise ValueError(f"No se encontraron datos financieros válidos para transformar en {raw_file}")
        
    # Concatenar todas las secciones en un único DataFrame
    df_all = pd.concat(dfs, ignore_index=True)
    
    # Agregar columnas generales
    df_all['ticker'] = ticker_symbol
    df_all['moneda'] = moneda_original
    
    # --- Limpieza de Datos ---
    
    # 1. Eliminar registros con valores nulos
    inicial_len = len(df_all)
    df_all = df_all.dropna(subset=['valor'])
    print(f"Limpieza: Se eliminaron {inicial_len - len(df_all)} filas con valores nulos.")
    
    # 2. Formatear tipos de datos
    df_all['fecha'] = pd.to_datetime(df_all['fecha']).dt.strftime('%Y-%m-%d')
    df_all['valor'] = df_all['valor'].astype(float)
    df_all['codigo_metrica'] = df_all['codigo_metrica'].str.strip()
    
    # 3. Eliminar duplicados si existieran (ej. misma empresa, métrica, fecha y período)
    duplicados = df_all.duplicated(subset=['ticker', 'codigo_metrica', 'fecha', 'periodo_tipo']).sum()
    if duplicados > 0:
        df_all = df_all.drop_duplicates(subset=['ticker', 'codigo_metrica', 'fecha', 'periodo_tipo'])
        print(f"Limpieza: Se eliminaron {duplicados} registros duplicados.")
        
    # Ordenar los datos para mejor legibilidad
    df_all = df_all.sort_values(by=['categoria', 'periodo_tipo', 'fecha', 'codigo_metrica']).reset_index(drop=True)
    
    # Guardar en la capa Plata como CSV
    silver_file = SILVER_DIR / f"{ticker_symbol}_clean.csv"
    df_all.to_csv(silver_file, index=False, encoding="utf-8")
    
    print(f"Transformación exitosa. Datos limpios y unpivoted en: {silver_file}")
    print(f"Total registros limpios: {len(df_all)}")
    
    return silver_file

if __name__ == "__main__":
    transform_financial_data("MELI")
