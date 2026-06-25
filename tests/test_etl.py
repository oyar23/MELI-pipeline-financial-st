import json
import unittest
import pandas as pd
from sqlalchemy import create_engine, func
from sqlalchemy.orm import sessionmaker
import sys
import os

# Permitir importar desde la carpeta src
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '../src')))

from config import get_engine, BRONZE_DIR, SILVER_DIR
from initialize_db import Empresa, Metrica, Calendario, FactFinancial

class TestETLPipeline(unittest.TestCase):
    
    @classmethod
    def setUpClass(cls):
        cls.engine = get_engine()
        cls.Session = sessionmaker(bind=cls.engine)
        cls.ticker = "MELI"
        
        # Cargar datos de la Capa Bronce (Raw) y Plata (Silver) para comparación
        cls.raw_file = BRONZE_DIR / f"{cls.ticker}_raw.json"
        cls.silver_file = SILVER_DIR / f"{cls.ticker}_clean.csv"
        
        with open(cls.raw_file, "r", encoding="utf-8") as f:
            cls.raw_data = json.load(f)
            
        cls.df_silver = pd.read_csv(cls.silver_file)

    def test_no_duplicates_in_database(self):
        """Verifica que no haya registros duplicados en la tabla de hechos en la capa Oro."""
        session = self.Session()
        try:
            # Agrupar por la clave única y contar
            subquery = session.query(
                FactFinancial.empresa_key,
                FactFinancial.metrica_key,
                FactFinancial.fecha_key,
                FactFinancial.periodo_tipo,
                func.count(FactFinancial.hecho_key).label('count')
            ).group_by(
                FactFinancial.empresa_key,
                FactFinancial.metrica_key,
                FactFinancial.fecha_key,
                FactFinancial.periodo_tipo
            ).subquery()
            
            # Buscar si algún grupo tiene una cantidad mayor a 1
            duplicates = session.query(subquery).filter(subquery.c.count > 1).all()
            
            self.assertEqual(len(duplicates), 0, f"Se encontraron duplicados en la base de datos: {duplicates}")
            print("[OK] QA: No se encontraron duplicados en la base de datos.")
        finally:
            session.close()

    def test_foreign_key_integrity(self):
        """Verifica que no haya claves foráneas huérfanas en la tabla de hechos."""
        session = self.Session()
        try:
            # Obtener cantidad total de registros en fact_financials
            total_facts = session.query(FactFinancial).count()
            
            # Unir hechos con dimensiones y contar
            valid_joins = session.query(FactFinancial)\
                .join(Empresa, FactFinancial.empresa_key == Empresa.empresa_key)\
                .join(Metrica, FactFinancial.metrica_key == Metrica.metrica_key)\
                .join(Calendario, FactFinancial.fecha_key == Calendario.fecha_key)\
                .count()
                
            self.assertEqual(total_facts, valid_joins, 
                             f"Integridad referencial rota: {total_facts - valid_joins} hechos huérfanos.")
            print(f"[OK] QA: Integridad referencial verificada. Total de registros unidos: {valid_joins}/{total_facts}")
        finally:
            session.close()

    def test_no_nulls_in_key_fields(self):
        """Asegura que no haya campos llave nulos en la tabla de hechos."""
        session = self.Session()
        try:
            null_keys = session.query(FactFinancial).filter(
                (FactFinancial.empresa_key == None) |
                (FactFinancial.metrica_key == None) |
                (FactFinancial.fecha_key == None) |
                (FactFinancial.periodo_tipo == None)
            ).count()
            
            self.assertEqual(null_keys, 0, f"Se encontraron {null_keys} registros con claves nulas in fact_financials.")
            print("[OK] QA: Ningún registro en hechos contiene claves nulas.")
        finally:
            session.close()

    def test_financial_metric_consistency(self):
        """
        Valida que los valores de métricas críticas (como Total Revenue) 
        coincidan exactamente entre el archivo crudo y el DW (Oro).
        """
        session = self.Session()
        try:
            # 1. Obtener una métrica y fecha que sepamos que existe en los datos anuales de MELI.
            # Tomamos Total Revenue del año más reciente disponible en el JSON.
            financials_annual = self.raw_data.get("financials_annual", {})
            
            # Buscar una fecha y un valor válido de Total Revenue
            target_date = None
            target_value_raw = None
            
            for date_str, metrics in financials_annual.items():
                if "Total Revenue" in metrics and metrics["Total Revenue"] is not None:
                    target_date = date_str
                    target_value_raw = float(metrics["Total Revenue"])
                    break
            
            if target_date is None:
                self.skipTest("No se encontró 'Total Revenue' anual en el archivo crudo para realizar la prueba.")
                
            print(f"Comparando 'Total Revenue' Anual del {target_date}...")
            
            # 2. Consultar el valor en la base de datos Oro
            date_key = int(target_date.replace('-', ''))
            
            db_record = session.query(FactFinancial.valor)\
                .join(Empresa, FactFinancial.empresa_key == Empresa.empresa_key)\
                .join(Metrica, FactFinancial.metrica_key == Metrica.metrica_key)\
                .join(Calendario, FactFinancial.fecha_key == Calendario.fecha_key)\
                .filter(
                    Empresa.ticker == self.ticker,
                    Metrica.codigo_metrica == "Total Revenue",
                    Calendario.fecha_key == date_key,
                    FactFinancial.periodo_tipo == "Annual"
                ).first()
                
            self.assertIsNotNone(db_record, f"No se encontró el registro para Total Revenue {target_date} en la DB.")
            db_value = float(db_record[0])
            
            # 3. Comparar el valor crudo con el de la DB
            self.assertAlmostEqual(target_value_raw, db_value, places=2,
                                   msg=f"Discrepancia en métrica: Crudo ({target_value_raw}) vs DB ({db_value})")
            
            # 4. Comparar también con el de la capa Plata (Silver)
            silver_record = self.df_silver[
                (self.df_silver['ticker'] == self.ticker) &
                (self.df_silver['codigo_metrica'] == 'Total Revenue') &
                (self.df_silver['fecha'] == target_date) &
                (self.df_silver['periodo_tipo'] == 'Annual')
            ]
            
            self.assertFalse(silver_record.empty, f"No se encontró el registro en la capa Plata.")
            silver_value = float(silver_record.iloc[0]['valor'])
            
            self.assertAlmostEqual(target_value_raw, silver_value, places=2,
                                   msg=f"Discrepancia en capa Plata: Crudo ({target_value_raw}) vs Plata ({silver_value})")
            
            print(f"[OK] QA: Coincidencia de valores exitosa para Total Revenue ({target_date}):")
            print(f"   - Valor Crudo (Bronce):  {target_value_raw:,.2f}")
            print(f"   - Valor Limpio (Plata):  {silver_value:,.2f}")
            print(f"   - Valor Cargado (Oro):   {db_value:,.2f}")
            
        finally:
            session.close()

if __name__ == "__main__":
    unittest.main()
