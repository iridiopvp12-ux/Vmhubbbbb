import pandas as pd
import numpy as np

class AnomalyDetector:
    def __init__(self, cols_to_check=None):
        self.cols_to_check = cols_to_check or ['VL_DOC_SPED']

    def detect_dedo_gordo(self, df_cab: pd.DataFrame) -> list:
        erros_python = []
        if 'VL_DOC_SPED' in df_cab.columns and 'CHV_NFE' in df_cab.columns:
            valores_validos = df_cab[df_cab['VL_DOC_SPED'] > 0]['VL_DOC_SPED']
            if len(valores_validos) > 10:
                q1 = valores_validos.quantile(0.25)
                q3 = valores_validos.quantile(0.75)
                iqr = q3 - q1
                limite_gordo = max(q3 + (5 * iqr), 1000.0) 
                
                mask_gordo = df_cab['VL_DOC_SPED'] > limite_gordo
                for idx, row in df_cab[mask_gordo].iterrows():
                    if len(str(row['CHV_NFE'])) == 44:
                        erros_python.append(
                            f"[ANOMALIA - ] Valor R$ {row['VL_DOC_SPED']:,.2f} é uma anomalia severa (Limite aprox: R$ {limite_gordo:,.2f}). Chave: {row['CHV_NFE']}"
                        )
        return erros_python

    def detect_descontos_abusivos(self, df_cab: pd.DataFrame) -> list:
        erros_python = []
        if 'VL_DESC_SPED' in df_cab.columns and 'VL_DOC_SPED' in df_cab.columns:
            mask_desc = (df_cab['VL_DESC_SPED'] > 100.0) & (df_cab['VL_DESC_SPED'] >= df_cab['VL_DOC_SPED'] * 0.5)
            for idx, row in df_cab[mask_desc].iterrows():
                if len(str(row['CHV_NFE'])) == 44:
                    erros_python.append(
                        f"[ANOMALIA - DESCONTO] Desconto suspeito de R$ {row['VL_DESC_SPED']:,.2f} (>= 50% do valor da nota). Chave: {row['CHV_NFE']}"
                    )
        return erros_python

    def detect_fechamento_estrutural(self, df_cab: pd.DataFrame, df_it: pd.DataFrame) -> list:
        erros_python = []
        if df_it is not None and not df_it.empty and 'CHV_NFE' in df_it.columns:
            col_vlr_item = next((c for c in df_it.columns if c in ['VL_OPR_SPED_ITEM', 'VL_ITEM']), None)
            if col_vlr_item and 'VL_DOC_SPED' in df_cab.columns:
                df_it_calc = df_it[['CHV_NFE', col_vlr_item]].copy()
                df_it_calc[col_vlr_item] = pd.to_numeric(df_it_calc[col_vlr_item].astype(str).str.replace(',', '.'), errors='coerce').fillna(0)
                df_itens_soma = df_it_calc.groupby('CHV_NFE')[col_vlr_item].sum().reset_index()
                df_itens_soma.rename(columns={col_vlr_item: 'SOMA_ITENS'}, inplace=True)
                
                df_check_soma = pd.merge(df_cab[['CHV_NFE', 'VL_DOC_SPED']], df_itens_soma, on='CHV_NFE', how='inner')
                mask_divergencia = (df_check_soma['VL_DOC_SPED'] - df_check_soma['SOMA_ITENS']).abs() > 10.0
                for idx, row in df_check_soma[mask_divergencia].iterrows():
                    if len(str(row['CHV_NFE'])) == 44:
                        erros_python.append(
                            f"[FECHAMENTO ESTRUTURAL] Valor Cabeçalho (R$ {row['VL_DOC_SPED']:,.2f}) não bate com soma dos itens (R$ {row['SOMA_ITENS']:,.2f}). Chave: {row['CHV_NFE']}"
                        )
        return erros_python

    def run_all(self, df_cab: pd.DataFrame, df_it: pd.DataFrame) -> list:
        erros = []
        erros.extend(self.detect_dedo_gordo(df_cab))
        erros.extend(self.detect_descontos_abusivos(df_cab))
        erros.extend(self.detect_fechamento_estrutural(df_cab, df_it))
        return erros
