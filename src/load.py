import json
import re
import pandas as pd
from datetime import datetime
from sqlalchemy.orm import sessionmaker
from sqlalchemy import select
from config import get_engine, BRONZE_DIR, SILVER_DIR
from initialize_db import Empresa, Metrica, Calendario, FactFinancial

def camel_to_title(text):
    """Convierte un string en CamelCase a Title Case amigable (ej: TotalRevenue -> Total Revenue)."""
    if not text:
        return text
    # Insertar espacio antes de las mayúsculas (excepto la primera)
    s1 = re.sub('(.)([A-Z][a-z]+)', r'\1 \2', text)
    return re.sub('([a-z0-9])([A-Z])', r'\1 \2', s1).strip()

def load_data_to_gold(ticker_symbol: str):
    """
    Lee los datos transformados en la capa Plata e inserta/actualiza
    las dimensiones y la tabla de hechos en el Data Warehouse (capa Oro).
    """
    silver_file = SILVER_DIR / f"{ticker_symbol}_clean.csv"
    raw_file = BRONZE_DIR / f"{ticker_symbol}_raw.json"
    
    print(f"Iniciando carga a Capa Oro para: {ticker_symbol}...")
    
    if not silver_file.exists():
        raise FileNotFoundError(f"No se encontró el archivo limpio en la capa Plata: {silver_file}")
    if not raw_file.exists():
        raise FileNotFoundError(f"No se encontró el archivo crudo en la capa Bronce: {raw_file}")
        
    # 1. Leer los archivos
    df = pd.read_csv(silver_file)
    with open(raw_file, "r", encoding="utf-8") as f:
        raw_data = json.load(f)
    info = raw_data.get("info", {})
    
    # Inicializar la sesión de SQLAlchemy
    engine = get_engine()
    Session = sessionmaker(bind=engine)
    session = Session()
    
    try:
        # --- 2. Cargar/Actualizar dim_empresas ---
        print("Cargando dimensión Empresas...")
        ticker = info.get("ticker", ticker_symbol)
        empresa = session.query(Empresa).filter_by(ticker=ticker).first()
        
        if not empresa:
            empresa = Empresa(
                ticker=ticker,
                nombre=info.get("nombre", ticker_symbol),
                sector=info.get("sector"),
                industria=info.get("industria"),
                pais=info.get("pais")
            )
            session.add(empresa)
            session.flush() # Para obtener el empresa_key autoincremental
        else:
            empresa.nombre = info.get("nombre", empresa.nombre)
            empresa.sector = info.get("sector", empresa.sector)
            empresa.industria = info.get("industria", empresa.industria)
            empresa.pais = info.get("pais", empresa.pais)
        
        # --- 3. Cargar/Actualizar dim_metricas ---
        print("Cargando dimensión Métricas...")
        metricas_unicas = df[['codigo_metrica', 'categoria']].drop_duplicates()
        metricas_dict = {}
        
        for _, row in metricas_unicas.iterrows():
            cod = row['codigo_metrica']
            cat = row['categoria']
            
            metrica = session.query(Metrica).filter_by(codigo_metrica=cod).first()
            if not metrica:
                metrica = Metrica(
                    codigo_metrica=cod,
                    nombre_metrica=camel_to_title(cod),
                    categoria=cat
                )
                session.add(metrica)
            else:
                metrica.categoria = cat # Actualizar categoría si varió
            
            session.flush()
            metricas_dict[cod] = metrica
            
        # --- 4. Cargar/Actualizar dim_calendario ---
        print("Cargando dimensión Calendario...")
        fechas_unicas = df['fecha'].unique()
        calendarios_dict = {}
        
        for f_str in fechas_unicas:
            dt = datetime.strptime(f_str, '%Y-%m-%d').date()
            f_key = int(dt.strftime('%Y%m%d'))
            
            # Calcular trimestre
            trimestre = (dt.month - 1) // 3 + 1
            
            # Formatear período representativo
            # Nota: Esto es una aproximación. Para reportes anuales (FY) y trimestres (Q)
            # En la tabla de hechos se diferencia por periodo_tipo.
            periodo_desc = f"{dt.year}-Q{trimestre}"
            
            calendario = session.query(Calendario).filter_by(fecha_key=f_key).first()
            if not calendario:
                calendario = Calendario(
                    fecha_key=f_key,
                    fecha=dt,
                    anio=dt.year,
                    trimestre=trimestre,
                    mes=dt.month,
                    periodo=periodo_desc
                )
                session.add(calendario)
            
            session.flush()
            calendarios_dict[f_str] = calendario

        # --- 5. Cargar/Actualizar fact_financials (Tabla de Hechos) ---
        print("Cargando tabla de hechos Financials (UPSERT incremental)...")
        empresa_key = empresa.empresa_key
        registros_nuevos = 0
        registros_actualizados = 0
        
        for _, row in df.iterrows():
            cod_metrica = row['codigo_metrica']
            f_str = row['fecha']
            periodo_t = row['periodo_tipo']
            valor = row['valor']
            moneda = row['moneda']
            
            metrica_key = metricas_dict[cod_metrica].metrica_key
            fecha_key = calendarios_dict[f_str].fecha_key
            
            # Buscar si el registro ya existe (basado en la restricción única)
            fact = session.query(FactFinancial).filter_by(
                empresa_key=empresa_key,
                metrica_key=metrica_key,
                fecha_key=fecha_key,
                periodo_tipo=periodo_t
            ).first()
            
            if not fact:
                fact = FactFinancial(
                    empresa_key=empresa_key,
                    metrica_key=metrica_key,
                    fecha_key=fecha_key,
                    periodo_tipo=periodo_t,
                    valor=valor,
                    moneda=moneda
                )
                session.add(fact)
                registros_nuevos += 1
            else:
                fact.valor = valor
                fact.moneda = moneda
                fact.fecha_carga = datetime.now() # Actualizar timestamp
                registros_actualizados += 1
                
        # Confirmar transacciones
        session.commit()
        print(f"Carga finalizada con éxito para {ticker_symbol}:")
        print(f"  - Nuevos registros en hechos: {registros_nuevos}")
        print(f"  - Registros actualizados en hechos: {registros_actualizados}")
        
    except Exception as e:
        session.rollback()
        print(f"Error crítico durante la carga en base de datos. Se realizó un rollback: {e}")
        raise e
    finally:
        session.close()

if __name__ == "__main__":
    load_data_to_gold("MELI")
