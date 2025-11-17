"""
Script de transformación Cleaned → Curated
Este script lee los datos de la zona Cleaned, crea agregaciones y tablas
optimizadas para análisis, y los guarda en la zona Curated.
"""

import pandas as pd
import numpy as np
from pathlib import Path
from datetime import datetime
import logging

# Configurar logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Directorios
CLEANED_DIR = Path("Cleaned")
CURATED_DIR = Path("Curated")
CURATED_DIR.mkdir(exist_ok=True)

def create_exportaciones_mensual(df):
    """Crea tabla agregada de exportaciones por mes"""
    logger.info("Creando tabla de exportaciones mensuales...")
    
    # Agrupar por año y mes
    df_mensual = df.groupby(['AÑO', 'MES', 'FECHA_PROCESO_DT']).agg({
        'VALOR_FOB_USD': ['sum', 'count', 'mean'],
        'VALOR_FOB_PESOS': 'sum',
        'PESO_BRUTO_KGS': 'sum',
        'PESO_NETO_KGS': 'sum',
        'NIT_EXPORTADOR': 'nunique',
        'PAIS_DESTINO_FINAL': 'nunique'
    }).reset_index()
    
    # Aplanar nombres de columnas
    df_mensual.columns = [
        'AÑO', 'MES', 'FECHA', 'VALOR_FOB_USD_TOTAL', 'NUM_EXPORTACIONES',
        'VALOR_FOB_USD_PROMEDIO', 'VALOR_FOB_PESOS_TOTAL', 'PESO_BRUTO_KGS_TOTAL',
        'PESO_NETO_KGS_TOTAL', 'NUM_EXPORTADORES_UNICOS', 'NUM_PAISES_DESTINO'
    ]
    
    # Ordenar por fecha
    df_mensual = df_mensual.sort_values('FECHA')
    
    logger.info(f"  - Registros creados: {len(df_mensual)}")
    return df_mensual

def create_top_exportadores_mes(df):
    """Crea tabla de top exportadores por mes"""
    logger.info("Creando tabla de top exportadores por mes...")
    
    # Agrupar por mes y exportador
    df_exportadores = df.groupby([
        'AÑO', 'MES', 'FECHA_PROCESO_DT',
        'NIT_EXPORTADOR', 'RAZON_SOCIAL_EXPORTADOR'
    ]).agg({
        'VALOR_FOB_USD': 'sum',
        'NUMERO_FORMULARIO': 'count'
    }).reset_index()
    
    df_exportadores.columns = [
        'AÑO', 'MES', 'FECHA', 'NIT_EXPORTADOR', 'RAZON_SOCIAL_EXPORTADOR',
        'VALOR_FOB_USD_TOTAL', 'NUM_EXPORTACIONES'
    ]
    
    # Ordenar por fecha y valor FOB descendente
    df_exportadores = df_exportadores.sort_values(
        ['FECHA', 'VALOR_FOB_USD_TOTAL'],
        ascending=[True, False]
    )
    
    logger.info(f"  - Registros creados: {len(df_exportadores)}")
    return df_exportadores

def create_destinos_6_meses(df):
    """Crea tabla de destinos agregados por los últimos 6 meses"""
    logger.info("Creando tabla de destinos últimos 6 meses...")
    
    # Obtener últimos 6 meses disponibles
    fecha_max = df['FECHA_PROCESO_DT'].max()
    fecha_min = fecha_max - pd.DateOffset(months=6)
    
    df_6meses = df[df['FECHA_PROCESO_DT'] >= fecha_min].copy()
    
    # Agrupar por país destino
    df_destinos = df_6meses.groupby([
        'PAIS_DESTINO_FINAL',
        'COD_PAIS_DESTINO_ALF',
        'COD_PAIS_DESTINO_NUM'
    ]).agg({
        'VALOR_FOB_USD': ['sum', 'count', 'mean'],
        'VALOR_FOB_PESOS': 'sum',
        'NIT_EXPORTADOR': 'nunique',
        'FECHA_PROCESO_DT': ['min', 'max']
    }).reset_index()
    
    # Aplanar nombres de columnas
    df_destinos.columns = [
        'PAIS_DESTINO', 'COD_PAIS_ALF', 'COD_PAIS_NUM',
        'VALOR_FOB_USD_TOTAL', 'NUM_EXPORTACIONES', 'VALOR_FOB_USD_PROMEDIO',
        'VALOR_FOB_PESOS_TOTAL', 'NUM_EXPORTADORES_UNICOS',
        'FECHA_PRIMERA_EXPORTACION', 'FECHA_ULTIMA_EXPORTACION'
    ]
    
    # Ordenar por valor FOB descendente
    df_destinos = df_destinos.sort_values('VALOR_FOB_USD_TOTAL', ascending=False)
    
    logger.info(f"  - Registros creados: {len(df_destinos)}")
    logger.info(f"  - Período: {fecha_min.date()} a {fecha_max.date()}")
    
    return df_destinos

def create_exportaciones_detalle(df):
    """Crea tabla detallada optimizada para análisis"""
    logger.info("Creando tabla detallada de exportaciones...")
    
    # Seleccionar columnas relevantes para análisis
    columns_of_interest = [
        'FECHA_PROCESO_DT', 'AÑO', 'MES',
        'FECHA_DECLARACION_DT',
        'NIT_EXPORTADOR', 'RAZON_SOCIAL_EXPORTADOR',
        'PAIS_DESTINO_FINAL', 'COD_PAIS_DESTINO_ALF',
        'REGION_PROCEDENCIA', 'COD_DPTO_EXPORTADOR',
        'MODO_TRANSPORTE', 'MODALIDAD_EXPORTACION',
        'VALOR_FOB_USD', 'VALOR_FOB_PESOS',
        'PESO_BRUTO_KGS', 'PESO_NETO_KGS',
        'CANTIDAD_UNIDADES_FISICAS',
        'SUBPARTIDA', 'UNIDAD_FISICA',
        'NUMERO_FORMULARIO', 'FECHA_DECLARACION_EXPORTACION'
    ]
    
    # Filtrar columnas que existen
    available_columns = [col for col in columns_of_interest if col in df.columns]
    df_detalle = df[available_columns].copy()
    
    logger.info(f"  - Registros: {len(df_detalle)}")
    logger.info(f"  - Columnas: {len(df_detalle.columns)}")
    
    return df_detalle

def create_resumen_sectorial(df):
    """Crea tabla agregada por subpartida (sector/producto)"""
    logger.info("Creando tabla resumen por subpartida (sector)...")
    
    # Agrupar por subpartida y mes
    df_sector = df.groupby([
        'AÑO', 'MES', 'FECHA_PROCESO_DT', 'SUBPARTIDA'
    ]).agg({
        'VALOR_FOB_USD': ['sum', 'count'],
        'VALOR_FOB_PESOS': 'sum',
        'PESO_NETO_KGS': 'sum',
        'NIT_EXPORTADOR': 'nunique',
        'PAIS_DESTINO_FINAL': 'nunique'
    }).reset_index()
    
    df_sector.columns = [
        'AÑO', 'MES', 'FECHA', 'SUBPARTIDA',
        'VALOR_FOB_USD_TOTAL', 'NUM_EXPORTACIONES',
        'VALOR_FOB_PESOS_TOTAL', 'PESO_NETO_KGS_TOTAL',
        'NUM_EXPORTADORES', 'NUM_PAISES_DESTINO'
    ]
    
    # Ordenar
    df_sector = df_sector.sort_values(['FECHA', 'VALOR_FOB_USD_TOTAL'], ascending=[True, False])
    
    logger.info(f"  - Registros creados: {len(df_sector)}")
    return df_sector

def main():
    """Función principal"""
    logger.info("=" * 60)
    logger.info("PROCESO DE TRANSFORMACIÓN: Cleaned → Curated")
    logger.info("=" * 60)
    
    # Leer datos de la zona Cleaned
    input_file = CLEANED_DIR / "exportaciones_cleaned.parquet"
    
    if not input_file.exists():
        logger.error(f"Archivo no encontrado: {input_file}")
        logger.error("Ejecute primero el script 01_raw_to_cleaned.py")
        return
    
    logger.info(f"Leyendo datos de: {input_file}")
    df = pd.read_parquet(input_file)
    logger.info(f"Registros leídos: {len(df):,}")
    
    # Crear tablas agregadas
    logger.info("\nCreando tablas para análisis...")
    
    df_mensual = create_exportaciones_mensual(df)
    df_exportadores = create_top_exportadores_mes(df)
    df_destinos = create_destinos_6_meses(df)
    df_detalle = create_exportaciones_detalle(df)
    df_sector = create_resumen_sectorial(df)
    
    # Guardar tablas en formato Parquet
    logger.info("\nGuardando tablas en zona Curated...")
    
    df_mensual.to_parquet(CURATED_DIR / "exportaciones_mensual.parquet", index=False)
    logger.info(f"  ✅ exportaciones_mensual.parquet ({len(df_mensual):,} registros)")
    
    df_exportadores.to_parquet(CURATED_DIR / "top_exportadores_mes.parquet", index=False)
    logger.info(f"  ✅ top_exportadores_mes.parquet ({len(df_exportadores):,} registros)")
    
    df_destinos.to_parquet(CURATED_DIR / "destinos_6_meses.parquet", index=False)
    logger.info(f"  ✅ destinos_6_meses.parquet ({len(df_destinos):,} registros)")
    
    df_detalle.to_parquet(CURATED_DIR / "exportaciones_detalle.parquet", index=False)
    logger.info(f"  ✅ exportaciones_detalle.parquet ({len(df_detalle):,} registros)")
    
    df_sector.to_parquet(CURATED_DIR / "resumen_sectorial.parquet", index=False)
    logger.info(f"  ✅ resumen_sectorial.parquet ({len(df_sector):,} registros)")
    
    # Guardar metadatos
    metadata = {
        'fecha_procesamiento': datetime.now().isoformat(),
        'tablas_creadas': [
            'exportaciones_mensual.parquet',
            'top_exportadores_mes.parquet',
            'destinos_6_meses.parquet',
            'exportaciones_detalle.parquet',
            'resumen_sectorial.parquet'
        ],
        'resumen': {
            'exportaciones_mensual': len(df_mensual),
            'top_exportadores_mes': len(df_exportadores),
            'destinos_6_meses': len(df_destinos),
            'exportaciones_detalle': len(df_detalle),
            'resumen_sectorial': len(df_sector)
        }
    }
    
    import json
    with open(CURATED_DIR / "metadata.json", 'w', encoding='utf-8') as f:
        json.dump(metadata, f, indent=2, ensure_ascii=False)
    
    logger.info("\n" + "=" * 60)
    logger.info("PROCESO COMPLETADO")
    logger.info("=" * 60)

if __name__ == "__main__":
    main()

