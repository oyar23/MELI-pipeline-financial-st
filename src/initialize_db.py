from sqlalchemy import Column, Integer, String, Date, Numeric, DateTime, ForeignKey, UniqueConstraint, func
from sqlalchemy.orm import declarative_base, relationship
from config import get_engine

Base = declarative_base()

class Empresa(Base):
    __tablename__ = 'dim_empresas'
    
    empresa_key = Column(Integer, primary_key=True, autoincrement=True)
    ticker = Column(String(10), nullable=False, unique=True)
    nombre = Column(String(100), nullable=False)
    sector = Column(String(100))
    industria = Column(String(100))
    pais = Column(String(50))
    
    financials = relationship("FactFinancial", back_populates="empresa")

class Metrica(Base):
    __tablename__ = 'dim_metricas'
    
    metrica_key = Column(Integer, primary_key=True, autoincrement=True)
    codigo_metrica = Column(String(100), nullable=False, unique=True)
    nombre_metrica = Column(String(150), nullable=False)
    categoria = Column(String(50))
    
    financials = relationship("FactFinancial", back_populates="metrica")

class Calendario(Base):
    __tablename__ = 'dim_calendario'
    
    fecha_key = Column(Integer, primary_key=True) # Formato YYYYMMDD
    fecha = Column(Date, nullable=False, unique=True)
    anio = Column(Integer, nullable=False)
    trimestre = Column(Integer, nullable=False)
    mes = Column(Integer, nullable=False)
    periodo = Column(String(10), nullable=False)  # Ej: '2023-Q4' o '2023-FY'
    
    financials = relationship("FactFinancial", back_populates="calendario")

class FactFinancial(Base):
    __tablename__ = 'fact_financials'
    
    hecho_key = Column(Integer, primary_key=True, autoincrement=True)
    empresa_key = Column(Integer, ForeignKey('dim_empresas.empresa_key'), nullable=False)
    metrica_key = Column(Integer, ForeignKey('dim_metricas.metrica_key'), nullable=False)
    fecha_key = Column(Integer, ForeignKey('dim_calendario.fecha_key'), nullable=False)
    periodo_tipo = Column(String(15), nullable=False) # 'Annual' o 'Quarterly'
    valor = Column(Numeric(23, 4))
    moneda = Column(String(10), nullable=False, default='USD')
    fecha_carga = Column(DateTime, server_default=func.now())
    
    # Relaciones
    empresa = relationship("Empresa", back_populates="financials")
    metrica = relationship("Metrica", back_populates="financials")
    calendario = relationship("Calendario", back_populates="financials")
    
    # Restricción única para control de duplicados (Upsert)
    __table_args__ = (
        UniqueConstraint('empresa_key', 'metrica_key', 'fecha_key', 'periodo_tipo', name='uq_fact_financial'),
    )

def init_db():
    print("Inicializando base de datos...")
    engine = get_engine()
    Base.metadata.create_all(engine)
    print("Tablas del esquema estrella creadas con éxito.")

if __name__ == "__main__":
    init_db()
