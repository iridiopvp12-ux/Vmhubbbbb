import pandas as pd
from typing import Any
import re
from .anomaly_detector import AnomalyDetector
from .tax_rules_engine import TaxRulesEngine
from .semantic_ncm_engine import SemanticNCMEngine

class DeepAnalyzerPipeline:
    """
    Coordena as análises Estatísticas, de Regras e Semânticas.
    Substitui o antigo `_gerar_insights_ia` monolítico.
    """
    def __init__(self, api_key: str = None):
        self.anomaly_detector = AnomalyDetector()
        self.tax_engine = TaxRulesEngine()
        self.semantic_engine = SemanticNCMEngine(api_key=api_key)

    def analisar(self, df_conciliacao: pd.DataFrame, df_itens: pd.DataFrame, view_context: Any) -> list:
        """
        Gera os relatórios por bloco e devolve as chaves problemáticas.
        """
        if view_context:
            view_context.update_status("Iniciando Deep Analyzer Pipeline...", is_ai=True)

        todas_chaves = []
        
        col_cfop_cab = 'CFOP_SPED' if 'CFOP_SPED' in df_conciliacao.columns else 'CFOP'
        col_sit_geral = 'COD_SIT_SPED' if 'COD_SIT_SPED' in df_conciliacao.columns else 'SIT'
        
        mask_ent_cab = pd.Series([False]*len(df_conciliacao))
        mask_sai_cab = pd.Series([False]*len(df_conciliacao))
        
        if col_cfop_cab in df_conciliacao.columns:
            mask_ent_cab = df_conciliacao[col_cfop_cab].astype(str).str.strip().str.startswith(('1','2','3'))
            mask_sai_cab = df_conciliacao[col_cfop_cab].astype(str).str.strip().str.startswith(('5','6','7'))
            if col_sit_geral in df_conciliacao.columns:
                mask_canc_geral = df_conciliacao[col_sit_geral].astype(str).str.strip().str.zfill(2).isin(['02', '03', '04', '05'])
                mask_sai_cab = mask_sai_cab | mask_canc_geral

        col_cfop_it = 'CFOP_SPED_ITEM' if 'CFOP_SPED_ITEM' in df_itens.columns else 'CFOP'
        mask_ent_it = pd.Series([False]*len(df_itens))
        mask_sai_it = pd.Series([False]*len(df_itens))
        
        if col_cfop_it in df_itens.columns:
            mask_ent_it = df_itens[col_cfop_it].astype(str).str.strip().str.startswith(('1','2','3'))
            mask_sai_it = df_itens[col_cfop_it].astype(str).str.strip().str.startswith(('5','6','7'))

        
        chaves_ent = self._auditar_bloco("ENTRADAS", df_conciliacao[mask_ent_cab], df_itens[mask_ent_it], view_context)
        chaves_sai = self._auditar_bloco("SAÍDAS", df_conciliacao[mask_sai_cab], df_itens[mask_sai_it], view_context)

        todas_chaves = list(set(chaves_ent + chaves_sai))
        return todas_chaves

    def _auditar_bloco(self, nome_bloco: str, df_cab: pd.DataFrame, df_it: pd.DataFrame, view_context: Any) -> list:
        if df_cab.empty:
            if view_context: view_context.update_status(f"Nenhum dado encontrado para o bloco de {nome_bloco}.", is_ai=True)
            return []

        if view_context: view_context.update_status(f"Rodando Motor de Anomalias e Tax Rules em {nome_bloco}...", is_ai=True)
        
        # 1. Anomalias Estatísticas e Financeiras
        erros_estatisticos = self.anomaly_detector.run_all(df_cab, df_it)
        
        # 2. Motor de Regras Fiscais Clássicas
        erros_fiscais = self.tax_engine.run_all(df_it, nome_bloco)
        
        # 3. Análise Semântica NCM x Produto (Pipeline IA)
        erros_semanticos = self.semantic_engine.check_semantics(df_it)

        todos_erros = erros_estatisticos + erros_fiscais + erros_semanticos

        # Formatação
        if view_context: view_context.update_status(f"Formatando Insights para {nome_bloco}...", is_ai=True)
        texto_final = self.semantic_engine.format_errors(todos_erros, nome_bloco)

        if view_context:
            view_context.update_status(f"--- RELATÓRIO DE {nome_bloco} ---", is_ai=True)
            for linha in texto_final.split('\n'):
                if linha.strip(): view_context.update_status(linha.strip(), is_ai=True)
            view_context.update_status("-----------------------------", is_ai=True)

        return list(set(re.findall(r'\d{44}', texto_final)))
