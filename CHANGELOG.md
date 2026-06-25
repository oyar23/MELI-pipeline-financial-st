# Changelog - Pipeline ETL Financiero

## [Fase 3: Chequeo (QA y Validación)] - 2026-06-25

### Añadido
- Suite de pruebas de calidad automatizadas en [test_etl.py](file:///c:/Users/lauti/Documents/Proyectos/finanzas/tests/test_etl.py).

### Resoluciones y Diseño
- Se resolvieron problemas de codificación Unicode en sistemas Windows al reportar el éxito de las pruebas (cambio de emoji checkmark a prefijo plano `[OK]`).
- Se corrigió el nombre de búsqueda de la métrica `"Total Revenue"` (de `TotalRevenue` a la clave con espacio que devuelve `yfinance`) para asegurar el éxito del test de concordancia financiera.
- Se validó que el pipeline cumple con las siguientes métricas de calidad de datos:
  - **Ausencia de duplicados**: 0 registros duplicados.
  - **Integridad referencial**: Todos los registros de la tabla de hechos (1666/1666) se enlazan correctamente con sus respectivas dimensiones.
  - **Ausencia de nulos**: Ninguna clave primaria o foránea posee valores nulos.
  - **Concordancia Financiera**: Se comprobó que el valor de `"Total Revenue"` anual para `2025-12-31` (`28,893,000,000.00 USD`) es idéntico e íntegro a través de las 3 capas: Bronce (JSON crudo), Plata (CSV plano) y Oro (Data Warehouse SQL).

## [Fase 2: Ejecución (Scripts ETL)] - 2026-06-25


### Añadido
- Script de extracción [extract.py](file:///c:/Users/lauti/Documents/Proyectos/finanzas/src/extract.py) para descargar estados financieros de `yfinance` en formato JSON en la capa Bronce (soporta metadatos mínimos si falla `info`).
- Script de transformación [transform.py](file:///c:/Users/lauti/Documents/Proyectos/finanzas/src/transform.py) que realiza el "unpivot" (transposición) de los datos y los limpia (eliminación de nulos y duplicados) en formato CSV en la capa Plata.
- Script de carga [load.py](file:///c:/Users/lauti/Documents/Proyectos/finanzas/src/load.py) para la inserción y actualización incremental (UPSERT) transaccional en la base de datos de la capa Oro.

### Resoluciones y Diseño
- Se solucionaron las advertencias de deprecación relativas a `datetime.utcnow()` y pandas `.stack()`.
- Se validó el proceso de UPSERT incremental: la primera ejecución cargó 1666 registros nuevos en hechos y la segunda ejecución actualizó los mismos 1666 registros de forma exitosa sin duplicar claves.

## [Fase 1: Configuración y Diseño (Setup)] - 2026-06-25


### Añadido
- Estructura del proyecto con las carpetas `/data/bronze`, `/data/silver`, `/data/gold`, `/src`, `/sql` y `/tests`.
- Archivos `.env.example` y `.env` con la configuración dinámica de base de datos para SQLite y PostgreSQL.
- Dependencias base en `requirements.txt` (pandas, yfinance, python-dotenv, sqlalchemy, psycopg2-binary).
- Archivo DDL `sql/schema.sql` con el diseño lógico y de restricciones del esquema estrella.
- Script de configuración y control de rutas `src/config.py`.
- Script de inicialización de la base de datos `src/initialize_db.py` mapeando el esquema estrella mediante SQLAlchemy ORM (probado y validado en SQLite local).

### Resoluciones y Diseño
- Se configuró SQLAlchemy en `src/config.py` y `src/initialize_db.py` para asegurar que el pipeline sea agnóstico del motor de base de datos, pudiendo conmutar de SQLite a PostgreSQL modificando únicamente la variable `DB_ENGINE` en el archivo `.env`.
