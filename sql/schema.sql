-- DDL para el Esquema Estrella (PostgreSQL)

-- 1. Dimensión Empresas
CREATE TABLE IF NOT EXISTS dim_empresas (
    empresa_key SERIAL PRIMARY KEY,
    ticker VARCHAR(10) NOT NULL UNIQUE,
    nombre VARCHAR(100) NOT NULL,
    sector VARCHAR(100),
    industria VARCHAR(100),
    pais VARCHAR(50)
);

-- 2. Dimensión Métricas Financieras
CREATE TABLE IF NOT EXISTS dim_metricas (
    metrica_key SERIAL PRIMARY KEY,
    codigo_metrica VARCHAR(100) NOT NULL UNIQUE, -- ej. 'TotalRevenue', 'NetIncome'
    nombre_metrica VARCHAR(150) NOT NULL,        -- Nombre descriptivo
    categoria VARCHAR(50)                        -- 'Income Statement', 'Balance Sheet', 'Cash Flow'
);

-- 3. Dimensión Calendario
CREATE TABLE IF NOT EXISTS dim_calendario (
    fecha_key INT PRIMARY KEY,                  -- YYYYMMDD
    fecha DATE NOT NULL UNIQUE,
    anio INT NOT NULL,
    trimestre INT NOT NULL,
    mes INT NOT NULL,
    periodo VARCHAR(10) NOT NULL                 -- ej. '2023-Q4' o '2023-FY'
);

-- 4. Tabla de Hechos Financieros
CREATE TABLE IF NOT EXISTS fact_financials (
    hecho_key SERIAL PRIMARY KEY,
    empresa_key INT NOT NULL REFERENCES dim_empresas(empresa_key),
    metrica_key INT NOT NULL REFERENCES dim_metricas(metrica_key),
    fecha_key INT NOT NULL REFERENCES dim_calendario(fecha_key),
    periodo_tipo VARCHAR(15) NOT NULL,           -- 'Annual' o 'Quarterly'
    valor NUMERIC(23, 4),
    moneda VARCHAR(10) NOT NULL DEFAULT 'USD',
    fecha_carga TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_fact_financial UNIQUE (empresa_key, metrica_key, fecha_key, periodo_tipo)
);
