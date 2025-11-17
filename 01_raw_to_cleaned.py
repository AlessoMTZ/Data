"""
Script de transformación Raw → Cleaned
Este script lee los archivos CSV de la zona Raw, los limpia y normaliza,
y los guarda en formato Parquet en la zona Cleaned.
"""

import pandas as pd
import numpy as np
import os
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
RAW_DIR = Path("Raw")
CLEANED_DIR = Path("Cleaned")
CLEANED_DIR.mkdir(exist_ok=True)

def parse_fecha_proceso(fecha_str):
    """Convierte FECHA_PROCESO (YYYYMM) a objeto datetime"""
    if pd.isna(fecha_str) or fecha_str == '':
        return None
    try:
        fecha_str = str(int(fecha_str))
        year = int(fecha_str[:4])
        month = int(fecha_str[4:])
        return pd.Timestamp(year=year, month=month, day=1)
    except:
        return None

def parse_fecha_declaracion(fecha_str):
    """Convierte FECHA_DECLARACION_EXPORTACION (YYYYMMDD) a objeto datetime"""
    if pd.isna(fecha_str) or fecha_str == '':
        return None
    try:
        fecha_str = str(int(fecha_str))
        year = int(fecha_str[:4])
        month = int(fecha_str[4:6])
        day = int(fecha_str[6:8])
        return pd.Timestamp(year=year, month=month, day=day)
    except:
        return None

def clean_numeric_column(series, fill_na=0):
    """Limpia columnas numéricas, reemplazando comas por puntos y convirtiendo a float"""
    if series.dtype == 'object':
        series = series.astype(str).str.replace(',', '.', regex=False)
        series = series.replace('', np.nan)
        series = pd.to_numeric(series, errors='coerce')
    return series.fillna(fill_na)

def detect_encoding(file_path):
    """Detecta la codificación del archivo"""
    try:
        # Lista de codificaciones a probar en orden de preferencia
        # Latin-1 primero ya que es muy común para archivos CSV en español
        encodings_to_try = [
            'latin-1',  # ISO-8859-1, muy común para archivos en español (NUNCA FALLA)
            'windows-1252',  # Windows Latin-1
            'cp1252',  # Windows codepage 1252
            'iso-8859-1',
            'utf-8'
        ]
        
        # Intentar detectar codificación con chardet si está disponible
        try:
            import chardet
            with open(file_path, 'rb') as f:
                raw_data = f.read(10000)  # Leer primeros 10KB para detectar
                result = chardet.detect(raw_data)
                detected_encoding = result.get('encoding')
                if detected_encoding and detected_encoding not in encodings_to_try:
                    # Agregar la codificación detectada al inicio de la lista
                    encodings_to_try.insert(0, detected_encoding)
        except (ImportError, Exception):
            # chardet no disponible o falló, continuar con codificaciones predeterminadas
            pass
        
        # Probar cada codificación leyendo una muestra del archivo
        for encoding in encodings_to_try:
            try:
                with open(file_path, 'r', encoding=encoding) as f:
                    # Intentar leer las primeras líneas para verificar
                    for i in range(5):
                        line = f.readline()
                        if not line:
                            break
                # Si llegamos aquí, la codificación funcionó
                return encoding
            except (UnicodeDecodeError, LookupError, UnicodeError):
                continue
            except Exception:
                continue
        
        # Si ninguna funcionó (muy improbable), usar latin-1 como fallback (nunca falla)
        return 'latin-1'
    except Exception:
        # Si hay cualquier error, devolver latin-1 (nunca falla)
        return 'latin-1'

def process_raw_file(file_path):
    """Procesa un archivo CSV de la zona Raw"""
    logger.info(f"Procesando archivo: {file_path}")
    
    try:
        # Para archivos CSV en español de la DIAN, latin-1 es casi siempre la codificación correcta
        # SIEMPRE intentar latin-1 primero ya que nunca falla y es la más común
        encodings_to_try = ['latin-1', 'windows-1252', 'cp1252', 'iso-8859-1']
        
        logger.info(f"  - Probando codificaciones en orden: {', '.join(encodings_to_try[:3])}...")
        
        df = None
        successful_encoding = None
        
        for enc in encodings_to_try:
            try:
                logger.info(f"  - Intentando leer con codificación: {enc}")
                # Parámetros base
                read_params = {
                    'filepath_or_buffer': file_path,
                    'sep': ';',
                    'encoding': enc,
                    'low_memory': False
                }
                
                # Intentar con on_bad_lines (pandas >= 1.3)
                try:
                    read_params['on_bad_lines'] = 'skip'
                    df = pd.read_csv(**read_params)
                    successful_encoding = enc
                    logger.info(f"  - ✓ Lectura exitosa con codificación: {enc}")
                    break
                except TypeError:
                    # Fallback para versiones anteriores de pandas
                    read_params.pop('on_bad_lines', None)
                    try:
                        read_params['error_bad_lines'] = False
                        read_params['warn_bad_lines'] = False
                    except:
                        pass
                    df = pd.read_csv(**read_params)
                    successful_encoding = enc
                    logger.info(f"  - ✓ Lectura exitosa con codificación: {enc}")
                    break
                except (UnicodeDecodeError, UnicodeError) as e:
                    logger.debug(f"  - Error con codificación {enc}: {str(e)[:50]}")
                    continue
                    
            except (UnicodeDecodeError, UnicodeError) as e:
                logger.debug(f"  - Error con codificación {enc}: {str(e)[:50]}")
                continue
            except Exception as e:
                logger.debug(f"  - Error inesperado con codificación {enc}: {str(e)[:50]}")
                continue
        
        if df is None:
            raise Exception(f"No se pudo leer el archivo con ninguna de las codificaciones probadas: {encodings_to_try}")
        
        logger.info(f"  - Registros leídos: {len(df):,}")
        logger.info(f"  - Columnas: {len(df.columns)}")
        
        # Limpiar nombres de columnas
        df.columns = df.columns.str.strip()
        
        # Convertir FECHA_PROCESO a datetime
        if 'FECHA_PROCESO' in df.columns:
            df['FECHA_PROCESO_DT'] = df['FECHA_PROCESO'].apply(parse_fecha_proceso)
            df['AÑO'] = df['FECHA_PROCESO_DT'].dt.year
            df['MES'] = df['FECHA_PROCESO_DT'].dt.month
        
        # Convertir FECHA_DECLARACION_EXPORTACION a datetime
        if 'FECHA_DECLARACION_EXPORTACION' in df.columns:
            df['FECHA_DECLARACION_DT'] = df['FECHA_DECLARACION_EXPORTACION'].apply(parse_fecha_declaracion)
        
        # Limpiar columnas numéricas importantes
        numeric_columns = [
            'VALOR_FOB_USD', 'VALOR_FOB_PESOS', 'PESO_BRUTO_KGS', 
            'PESO_NETO_KGS', 'CANTIDAD_UNIDADES_FISICAS',
            'VALOR_SERIE_FLETES_USD', 'VALOR_SERIE_SEGUROS_USD',
            'VLR_SERIE_OTROS_GASTOS_USD'
        ]
        
        for col in numeric_columns:
            if col in df.columns:
                df[col] = clean_numeric_column(df[col], fill_na=0)
        
        # Limpiar y normalizar texto
        text_columns = [
            'RAZON_SOCIAL_EXPORTADOR', 'PAIS_DESTINO_FINAL',
            'REGION_PROCEDENCIA', 'MODO_TRANSPORTE', 'MODALIDAD_EXPORTACION'
        ]
        
        for col in text_columns:
            if col in df.columns:
                df[col] = df[col].astype(str).str.strip().str.upper()
                df[col] = df[col].replace('NAN', '')
                df[col] = df[col].replace('', np.nan)
        
        # Agregar metadatos de procesamiento
        df['FECHA_PROCESAMIENTO'] = datetime.now()
        df['ARCHIVO_ORIGEN'] = file_path.name
        
        # Validaciones de calidad de datos
        initial_count = len(df)
        
        # Filtrar registros sin valor FOB
        df = df[df['VALOR_FOB_USD'] > 0].copy()
        filtered_count = len(df)
        logger.info(f"  - Registros después de filtrar VALOR_FOB_USD > 0: {filtered_count:,} (eliminados: {initial_count - filtered_count:,})")
        
        # Validar que haya datos
        if len(df) == 0:
            logger.warning(f"  - ⚠️ Archivo sin datos válidos después de limpieza")
            return None
        
        return df
        
    except Exception as e:
        logger.error(f"  - ❌ Error procesando {file_path}: {str(e)}")
        return None

def main():
    """Función principal"""
    logger.info("=" * 60)
    logger.info("PROCESO DE TRANSFORMACIÓN: Raw → Cleaned")
    logger.info("=" * 60)
    
    # Obtener lista de archivos CSV en Raw
    csv_files = list(RAW_DIR.glob("*.csv"))
    
    if not csv_files:
        logger.warning("No se encontraron archivos CSV en el directorio Raw")
        return
    
    logger.info(f"Archivos encontrados: {len(csv_files)}")
    
    # Procesar cada archivo
    dataframes = []
    for file_path in sorted(csv_files):
        df_cleaned = process_raw_file(file_path)
        if df_cleaned is not None:
            dataframes.append(df_cleaned)
    
    if not dataframes:
        logger.error("No se procesaron datos válidos")
        return
    
    # Concatenar todos los datos
    logger.info("\nConcatenando todos los datos procesados...")
    df_final = pd.concat(dataframes, ignore_index=True)
    logger.info(f"Total de registros consolidados: {len(df_final):,}")
    
    # Guardar en formato Parquet (más eficiente que CSV)
    output_file = CLEANED_DIR / "exportaciones_cleaned.parquet"
    df_final.to_parquet(output_file, index=False, engine='pyarrow')
    logger.info(f"\n✅ Datos guardados en: {output_file}")
    
    # Guardar también un resumen
    summary = {
        'total_registros': len(df_final),
        'fecha_procesamiento': datetime.now().isoformat(),
        'archivos_procesados': [f.name for f in csv_files],
        'columnas': list(df_final.columns),
        'rango_fechas': {
            'min': df_final['FECHA_PROCESO_DT'].min().isoformat() if 'FECHA_PROCESO_DT' in df_final.columns else None,
            'max': df_final['FECHA_PROCESO_DT'].max().isoformat() if 'FECHA_PROCESO_DT' in df_final.columns else None
        }
    }
    
    import json
    with open(CLEANED_DIR / "metadata.json", 'w', encoding='utf-8') as f:
        json.dump(summary, f, indent=2, ensure_ascii=False)
    
    logger.info("\n" + "=" * 60)
    logger.info("PROCESO COMPLETADO")
    logger.info("=" * 60)

if __name__ == "__main__":
    main()

