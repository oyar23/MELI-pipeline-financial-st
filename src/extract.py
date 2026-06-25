import json
import yfinance as yf
from datetime import datetime, timezone
from config import BRONZE_DIR

def clean_dataframe(df):
    """Convierte un DataFrame de yfinance en un diccionario serializable a JSON."""
    if df is None or df.empty:
        return {}
    
    # Crear una copia para evitar modificar el original
    df_copy = df.copy()
    
    # Asegurar que las columnas (fechas) sean strings en formato YYYY-MM-DD
    df_copy.columns = [
        col.strftime('%Y-%m-%d') if hasattr(col, 'strftime') else str(col) 
        for col in df_copy.columns
    ]
    
    # Reemplazar NaN y NaT con None para compatibilidad con JSON (null)
    df_copy = df_copy.where(df_copy.notna(), None)
    
    # Orientación 'dict': {columna (fecha): {fila (métrica): valor}}
    return df_copy.to_dict(orient='dict')

def extract_financial_data(ticker_symbol: str):
    """
    Descarga estados financieros de yfinance para un ticker dado
    y los guarda en formato JSON en la capa Bronce.
    """
    print(f"Iniciando extracción para: {ticker_symbol}...")
    
    try:
        ticker = yf.Ticker(ticker_symbol)
        
        # 1. Información general de la empresa (con manejo de error ya que yf.info suele fallar)
        print("Descargando información general (info)...")
        try:
            info = ticker.info
            # Filtrar solo campos clave para evitar JSONs excesivos o fallos de serialización
            key_info = {
                "ticker": ticker_symbol,
                "nombre": info.get("longName"),
                "sector": info.get("sector"),
                "industria": info.get("industry"),
                "pais": info.get("country"),
                "moneda": info.get("financialCurrency", "USD")
            }
        except Exception as e:
            print(f"Advertencia: No se pudo obtener la info de yfinance ({e}). Usando valores por defecto.")
            key_info = {
                "ticker": ticker_symbol,
                "nombre": "MercadoLibre, Inc." if ticker_symbol == "MELI" else ticker_symbol,
                "sector": "Consumer Cyclical" if ticker_symbol == "MELI" else "Unknown",
                "industria": "Internet Retail" if ticker_symbol == "MELI" else "Unknown",
                "pais": "Argentina" if ticker_symbol == "MELI" else "Unknown",
                "moneda": "USD"
            }

        # 2. Descarga de Estados Financieros
        print("Descargando estados de resultados (Financials)...")
        financials_annual = clean_dataframe(ticker.financials)
        financials_quarterly = clean_dataframe(ticker.quarterly_financials)
        
        print("Descargando balance general (Balance Sheet)...")
        balance_annual = clean_dataframe(ticker.balance_sheet)
        balance_quarterly = clean_dataframe(ticker.quarterly_balance_sheet)
        
        print("Descargando flujos de caja (Cash Flow)...")
        cashflow_annual = clean_dataframe(ticker.cashflow)
        cashflow_quarterly = clean_dataframe(ticker.quarterly_cashflow)
        
        # Estructurar el archivo crudo para la capa Bronce
        raw_data = {
            "ticker": ticker_symbol,
            "extracted_at": datetime.now(timezone.utc).isoformat(),
            "info": key_info,
            "financials_annual": financials_annual,
            "financials_quarterly": financials_quarterly,
            "balance_sheet_annual": balance_annual,
            "balance_sheet_quarterly": balance_quarterly,
            "cashflow_annual": cashflow_annual,
            "cashflow_quarterly": cashflow_quarterly
        }
        
        # Guardar en data/bronze/
        file_path = BRONZE_DIR / f"{ticker_symbol}_raw.json"
        with open(file_path, "w", encoding="utf-8") as f:
            json.dump(raw_data, f, indent=4, ensure_ascii=False)
            
        print(f"Extracción exitosa. Datos guardados en: {file_path}")
        return file_path
        
    except Exception as e:
        print(f"Error crítico durante la extracción de {ticker_symbol}: {e}")
        raise e

if __name__ == "__main__":
    extract_financial_data("MELI")
