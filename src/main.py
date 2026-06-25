import sys
from initialize_db import init_db
from extract import extract_financial_data
from transform import transform_financial_data
from load import load_data_to_gold

def run_etl_pipeline(ticker_symbol: str):
    """Orquesta las fases de extracción, transformación y carga para un ticker específico."""
    print(f"\n=========================================")
    print(f"Iniciando Pipeline ETL para: {ticker_symbol}")
    print(f"=========================================\n")
    
    # 1. Fase de Inicialización (Diseño/Setup)
    init_db()
    
    # 2. Fase de Extracción (Capa Bronce)
    print("\n--- [CAPA BRONCE] Extrayendo datos crudos ---")
    extract_financial_data(ticker_symbol)
    
    # 3. Fase de Transformación (Capa Plata)
    print("\n--- [CAPA PLATA] Limpiando y transformando datos ---")
    transform_financial_data(ticker_symbol)
    
    # 4. Fase de Carga (Capa Oro)
    print("\n--- [CAPA ORO] Cargando datos al Data Warehouse ---")
    load_data_to_gold(ticker_symbol)
    
    print(f"\n[OK] Pipeline ETL finalizado con éxito para {ticker_symbol}!")
    print(f"=========================================\n")

if __name__ == "__main__":
    # Obtener el ticker desde la línea de comandos o usar MELI por defecto
    ticker = sys.argv[1].upper() if len(sys.argv) > 1 else "MELI"
    run_etl_pipeline(ticker)
