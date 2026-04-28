import logging
import pandas as pd
from pathlib import Path
from typing import Optional, Any, List
import numpy as np
import time
import os
import re
import threading

# Importação do Gemini (ATUALIZADA PARA O NOVO SDK)
try:
    from google import genai
    from src.config import GEMINI_API_KEY
except ImportError:
    genai = None
    GEMINI_API_KEY = None

try:
    from .xml_parser import processar_pasta_xml
    from .sped_conciliacao import extrair_dados_sped
    from .rules_parser import ler_regras_acumuladores
    from .core_logic import (
        get_acumulador, check_cfop_status, calcular_status_geral, 
        _calcular_totalizadores_cfop_cst, _executar_analise_detalhada_interna
    )
    from .invest_logic import executar_apuracao_invest
    from .report_conciliacao import gerar_relatorio_excel
    from .apuracao_logic import preencher_template_apuracao
    from .apuracao_moveleiro import preencher_template_moveleiro
    from .apuracao_ecommerce import preencher_template_ecommerce
    from .template_generator import gerar_template_de_regras

except ImportError as e:
    logging.critical(f"Erro crítico de importação no fiscal_logic.py: {e}")
    pass


class FiscalLogic:
    def processar_analise(self, 
                          setor: str,
                          pasta_xml: str, 
                          arquivo_sped: str, 
                          arquivo_regras: Optional[str] = None,
                          arquivo_regras_ncm: Optional[str] = None,
                          arquivo_template: Optional[str] = None,
                          contexto_ia: str = "",
                          colunas_report: dict = None,
                          view_context: Any = None,
                          regra_cozivip: bool = False) -> str:
        
        logging.info(f"Iniciando Análise Completa. Setor: {setor} | Regra Cozivip: {regra_cozivip}")
        tolerancia_valor = 0.05 
        
        path_xml = Path(pasta_xml) if pasta_xml else None
        path_sped = Path(arquivo_sped) if arquivo_sped else None
        path_regras = Path(arquivo_regras) if arquivo_regras else None
        path_regras_ncm = Path(arquivo_regras_ncm) if arquivo_regras_ncm else None
        path_template = Path(arquivo_template) if arquivo_template else None

        is_sped_only = not path_xml or not path_xml.exists()

        if setor == "Invest":
            if is_sped_only:
                return "Erro: Pasta XML é obrigatória para Invest."
            path_csv = path_regras_ncm if path_regras_ncm else path_regras
            return executar_apuracao_invest(
                pasta_xml=path_xml, 
                view_context=view_context,
                caminho_sete=str(path_template) if path_template else None,
                caminho_ncm_csv=str(path_csv) if path_csv else None
            )

        if not path_sped or not path_sped.exists(): 
            return "Erro: Arquivo SPED não encontrado."

        if is_sped_only:
            if view_context: view_context.update_status("Modo Apenas SPED ativado. Pulando extração de XMLs...")
            df_xml_totais, df_xml_itens, df_xml_cte_totais = pd.DataFrame(), pd.DataFrame(), pd.DataFrame()
        else:
            if view_context: view_context.update_status("Lendo XMLs (NF-e/CT-e)...")
            df_xml_totais, df_xml_itens, df_xml_cte_totais = processar_pasta_xml(path_xml, view_context)
        
        if view_context: view_context.update_status("Lendo SPED Fiscal...")
        try:
            df_sped, df_sped_itens, df_sped_analitico_combinado, df_sped_cte_d190, df_chaves_difal = extrair_dados_sped(path_sped)
        except Exception as e:
            return f"Erro ao ler SPED: {e}"

        if path_regras_ncm and not df_xml_itens.empty:
            if view_context: view_context.update_status("Aplicando regras detalhadas (NCM)...")
            try:
                df_xml_itens = _executar_analise_detalhada_interna(df_xml_itens, path_regras_ncm)
            except Exception as e:
                logging.error(f"Erro nas regras NCM: {e}")

        if view_context: view_context.update_status("Cruzando XML x SPED e validando regras matemáticas...")
        
        if path_regras and path_regras.exists():
            df_regras = ler_regras_acumuladores(path_regras)
            regras_map = df_regras.set_index(['CNPJ_CPF', 'CFOP'])['ACUMULADOR'].to_dict()
        else:
            regras_map = {}

        if is_sped_only:
            df_recon = df_sped.copy()
            df_recon['SITUACAO_NOTA'] = 'SPED ONLY'
            df_recon['STATUS_GERAL'] = 'INFO SPED'
            df_recon['STATUS_CFOP'] = 'N/A'
            df_recon['VL_DOC_XML'] = 0.0
            
            if not df_sped_analitico_combinado.empty:
                df_itens_final = df_sped_analitico_combinado.copy()
            elif not df_sped_itens.empty:
                df_itens_final = df_sped_itens.copy()
            else:
                df_itens_final = pd.DataFrame()
                
            if df_sped_cte_d190 is not None and not df_sped_cte_d190.empty:
                df_cte_final = df_sped_cte_d190.copy()
            else:
                df_cte_final = pd.DataFrame()
                
            df_recon_relatorio = df_recon
            
        else:
            if df_xml_totais.empty: 
                return "Erro: Nenhum XML de NF-e válido encontrado na pasta."
            
            df_recon = pd.merge(df_xml_totais, df_sped, on='CHV_NFE', how='outer', indicator=True) 

            df_recon['SITUACAO_NOTA'] = np.select(
                [df_recon['_merge'] == 'left_only', df_recon['_merge'] == 'right_only'],
                ['FALTA NO SPED', 'FALTA XML'],
                default='OK'
            )
            df_recon.drop(columns=['_merge'], inplace=True)
            
            numeric_cols = ['VL_DOC_XML', 'VL_DOC_SPED', 'ICMS_XML', 'ICMS_SPED', 'ICMS_ST_XML', 'ICMS_ST_SPED', 'FCP_ST_XML', 'FCP_ST_SPED', 'ICMS_SN_XML', 'ICMS_SN_SPED', 'ICMS_MONO_XML', 'ICMS_MONO_SPED', 'IPI_XML', 'IPI_SPED', 'IPI_DEVOL_XML', 'IPI_DEVOL_SPED', 'PIS_SPED', 'COFINS_SPED', 'VL_DESC_SPED', 'VL_FRETE_SPED']
            string_cols = [ 'CHV_NFE', 'NUM_NF', 'CNPJ_EMITENTE', 'CFOP_XML', 'CFOP_SPED', 'CEST_XML', 'TIPO_NOTA', 'TIPO_NOTA_SPED' ] 
            
            for col in numeric_cols:
                if col not in df_recon.columns: df_recon[col] = 0.0
            for col in string_cols:
                if col not in df_recon.columns: df_recon[col] = ''
                
            df_recon[numeric_cols] = df_recon[numeric_cols].fillna(0).round(2)
            df_recon[string_cols] = df_recon[string_cols].fillna('')
            
            df_recon['TIPO_NOTA'] = np.where(
                (df_recon['TIPO_NOTA'] == '') & (df_recon['TIPO_NOTA_SPED'] != ''),
                df_recon['TIPO_NOTA_SPED'],
                df_recon['TIPO_NOTA']
            )
            
            df_recon['TIPO_NOTA'] = np.where(
                (df_recon['TIPO_NOTA_SPED'].str.contains('Cancelada', case=False, na=False)) | 
                (df_recon['TIPO_NOTA'].str.contains('Cancelada', case=False, na=False)),
                'Cancelada',
                df_recon['TIPO_NOTA']
            )
            
            df_recon.loc[(df_recon['SITUACAO_NOTA'] == 'OK') & (df_recon['CNPJ_EMITENTE'] == ''), 'SITUACAO_NOTA'] = 'SEM CNPJ NO XML'
            
            df_recon['ACUMULADOR'] = df_recon.apply(get_acumulador, axis=1, regras_map=regras_map)
            
            df_recon['ICMS_TOTAL_XML'] = (df_recon['ICMS_XML'] + df_recon['ICMS_SN_XML']).round(2)
            df_recon['IPI_TOTAL_XML'] = (df_recon['IPI_XML'] + df_recon['IPI_DEVOL_XML']).round(2)
            
            condicao_devolucao_ipi = (
                (df_recon['IPI_XML'] == 0) & 
                (df_recon['IPI_DEVOL_XML'] > 0) & 
                (df_recon['IPI_TOTAL_XML'] == df_recon['IPI_DEVOL_XML']) 
            )
            df_recon['IPI_SPED'] = np.where(
                condicao_devolucao_ipi,
                df_recon['IPI_TOTAL_XML'], 
                df_recon['IPI_SPED'] 
            )
            
            df_recon['STATUS_CFOP'] = df_recon.apply(lambda row: check_cfop_status(row, regra_cozivip), axis=1)
            
            impostos_a_verificar = ['ICMS', 'ICMS_ST', 'IPI', 'FCP_ST', 'ICMS_MONO']
            for imposto in impostos_a_verificar:
                sped_col, status_col = f'{imposto}_SPED', f'STATUS_{imposto}'; xml_col = f'{imposto}_XML'; xml_total_col = f'{imposto}_TOTAL_XML' if imposto in ['ICMS', 'IPI'] else xml_col
                if sped_col not in df_recon.columns: df_recon[sped_col] = 0.0
                if xml_total_col not in df_recon.columns: df_recon[xml_total_col] = df_recon[xml_col] if xml_col in df_recon.columns else 0.0
                cond_valores_iguais = (df_recon[xml_total_col] - df_recon[sped_col]).abs() <= tolerancia_valor
                df_recon[status_col] = np.where(cond_valores_iguais, 'OK', 'DIVERGENTE')
                
            cond_valor_divergente = (df_recon['VL_DOC_XML'] - df_recon['VL_DOC_SPED']).abs() > tolerancia_valor
            df_recon['STATUS_VALOR'] = np.where(cond_valor_divergente & (df_recon['SITUACAO_NOTA'] == 'OK'), 'DIVERGENTE', 'OK')
            
            if not df_xml_itens.empty and 'BC_PIS_COFINS_CALC' in df_xml_itens.columns:
                df_itens_sum_bc = df_xml_itens.groupby('CHV_NFE')['BC_PIS_COFINS_CALC'].sum().round(2).reset_index()
                df_recon = pd.merge(df_recon, df_itens_sum_bc, on='CHV_NFE', how='left')
                df_recon['BC_PIS_COFINS_CALC'] = df_recon['BC_PIS_COFINS_CALC'].fillna(0)
            else:
                df_recon['BC_PIS_COFINS_CALC'] = 0.0
            
            df_recon['BC_PIS_COFINS_CALC'] = df_recon['BC_PIS_COFINS_CALC'].apply(lambda x: max(x, 0))
            df_recon['PIS_CALC'] = (df_recon['BC_PIS_COFINS_CALC'] * 0.0165).round(2)
            df_recon['COFINS_CALC'] = (df_recon['BC_PIS_COFINS_CALC'] * 0.0760).round(2)
            
            df_recon['STATUS_PIS'] = np.where((df_recon['PIS_CALC'] - df_recon['PIS_SPED']).abs() <= tolerancia_valor, 'OK', 'DIVERGENTE')
            df_recon['STATUS_COFINS'] = np.where((df_recon['COFINS_CALC'] - df_recon['COFINS_SPED']).abs() <= tolerancia_valor, 'OK', 'DIVERGENTE')
            
            cond_energia_com = df_recon['TIPO_NOTA_SPED'].str.contains("Energia|Comunicação")
            df_recon.loc[cond_energia_com, ['STATUS_PIS', 'STATUS_COFINS']] = 'N/A'
            
            status_cols_to_na = [col for col in df_recon.columns if col.startswith('STATUS_')]
            df_recon.loc[df_recon['SITUACAO_NOTA'] != 'OK', status_cols_to_na] = 'N/A'
            
            df_recon['STATUS_GERAL'] = df_recon.apply(calcular_status_geral, axis=1)

            cond_cancelada = df_recon['TIPO_NOTA'] == 'Cancelada'
            
            df_recon.loc[cond_cancelada, 'STATUS_VALOR'] = 'N/A'
            df_recon.loc[cond_cancelada, 'STATUS_ICMS'] = 'N/A'
            df_recon.loc[cond_cancelada, 'STATUS_ICMS_ST'] = 'N/A'
            df_recon.loc[cond_cancelada, 'STATUS_FCP_ST'] = 'N/A'
            df_recon.loc[cond_cancelada, 'STATUS_IPI'] = 'N/A'
            df_recon.loc[cond_cancelada, 'STATUS_ICMS_MONO'] = 'N/A'
            df_recon.loc[cond_cancelada, 'STATUS_PIS'] = 'N/A'
            df_recon.loc[cond_cancelada, 'STATUS_COFINS'] = 'N/A'
            df_recon.loc[cond_cancelada, 'STATUS_GERAL'] = 'CANCELADA'

            colunas_relatorio_completas = [
                'STATUS_GERAL', 'SITUACAO_NOTA', 'CHV_NFE', 'NUM_NF', 'CNPJ_EMITENTE', 'ACUMULADOR', 
                'TIPO_NOTA', 'STATUS_VALOR', 'VL_DOC_XML', 'VL_DOC_SPED', 
                'STATUS_CFOP', 'CFOP_XML', 'CFOP_SPED', 'CEST_XML',
                'STATUS_ICMS', 'ICMS_TOTAL_XML', 'ICMS_SPED', 
                'STATUS_ICMS_ST', 'ICMS_ST_XML', 'ICMS_ST_SPED', 
                'STATUS_FCP_ST', 'FCP_ST_XML', 'FCP_ST_SPED', 
                'STATUS_IPI', 'IPI_TOTAL_XML', 'IPI_SPED', 
                'STATUS_ICMS_MONO', 'ICMS_MONO_XML', 'ICMS_MONO_SPED', 
                'BC_PIS_COFINS_CALC', 'STATUS_PIS', 'PIS_CALC', 'PIS_SPED', 
                'STATUS_COFINS', 'COFINS_CALC', 'COFINS_SPED',
            ]
            
            df_recon_relatorio = df_recon[[col for col in colunas_relatorio_completas if col in df_recon.columns]].copy()
            df_itens_final = df_xml_itens.copy()
            df_cte_final = df_xml_cte_totais.copy()

            if not df_itens_final.empty and not df_recon.empty:
                map_cfop_sped = df_recon.drop_duplicates(subset=['CHV_NFE']).set_index('CHV_NFE')['CFOP_SPED'].to_dict()
                df_itens_final['CFOP_SPED'] = df_itens_final['CHV_NFE'].map(map_cfop_sped).fillna('')
                
                cols = df_itens_final.columns.tolist()
                
                if 'NUM_NF' in cols:
                    cols.remove('NUM_NF')
                    cols.insert(1, 'NUM_NF')
                
                if 'CFOP_SPED' in cols and 'CFOP' in cols:
                    cols.remove('CFOP_SPED') 
                    idx_cfop = cols.index('CFOP') 
                    cols.insert(idx_cfop + 1, 'CFOP_SPED') 
                    
                df_itens_final = df_itens_final[cols]

        df_ent, df_sai = pd.DataFrame(), pd.DataFrame()
        if not df_sped_analitico_combinado.empty:
            df_sped_analitico_combinado['CFOP_Clean'] = df_sped_analitico_combinado['CFOP_SPED_ITEM'].astype(str).str.strip()
            mask_ent = df_sped_analitico_combinado['CFOP_Clean'].str.startswith(('1', '2', '3'))
            mask_sai = df_sped_analitico_combinado['CFOP_Clean'].str.startswith(('5', '6', '7'))
            df_ent = _calcular_totalizadores_cfop_cst(df_sped_analitico_combinado[mask_ent].copy())
            df_sai = _calcular_totalizadores_cfop_cst(df_sped_analitico_combinado[mask_sai].copy())

        if view_context and not df_recon.empty and 'OBSERVACOES_XML' in df_recon.columns:
            padrao_busca = r'(uso\s*e\s*consumo|uso\s*/\s*consumo|mat\w*\s*de\s*consumo|\bconsumo\b)'
            mask_uso_consumo = df_recon['OBSERVACOES_XML'].str.contains(padrao_busca, case=False, na=False, regex=True)
            chaves_uso_consumo = df_recon.loc[mask_uso_consumo, 'CHV_NFE'].dropna().unique().tolist()
            
            if chaves_uso_consumo and hasattr(view_context, 'registrar_chaves_ia'):
                view_context.update_status(f"Identificadas {len(chaves_uso_consumo)} notas suspeitas (uso/consumo).", is_ai=True)
                view_context.registrar_chaves_ia(chaves_uso_consumo)

        if view_context:
            instrucao_ia = contexto_ia if contexto_ia else "Formate os erros identificados de maneira profissional."
            self._gerar_insights_ia(df_recon, df_itens_final, instrucao_ia, view_context)

        linhas_divergencia = []
        
        if not is_sped_only and not df_recon.empty:
            for _, row in df_recon.iterrows():
                status_geral = row.get('STATUS_GERAL', 'OK')
                
                if status_geral in ['OK', 'INFO SPED', 'N/A', 'CANCELADA']: 
                    continue
                    
                nota = row.get('NUM_NF', '---')
                chave = row.get('CHV_NFE', '---')
                cnpj = row.get('CNPJ_EMITENTE', '---')
                
                situacao = row.get('SITUACAO_NOTA', 'OK')
                if situacao in ['FALTA XML', 'FALTA NO SPED', 'SEM CNPJ NO XML']:
                    linhas_divergencia.append({
                        'Nota': nota, 'Chave': chave, 'CNPJ Emitente': cnpj,
                        'Tipo de Erro': '🚨 Ausência de Documento', 
                        'Descrição do Erro': f"A nota acusa: {situacao}. Verifique se precisa de download."
                    })
                    continue 
                    
                erros_valores = []
                if row.get('STATUS_VALOR') == 'DIVERGENTE':
                    erros_valores.append(f"Valor Total (XML R$ {row.get('VL_DOC_XML', 0):.2f} ≠ SPED R$ {row.get('VL_DOC_SPED', 0):.2f})")
                if row.get('STATUS_ICMS') == 'DIVERGENTE':
                    erros_valores.append(f"ICMS (XML R$ {row.get('ICMS_TOTAL_XML', 0):.2f} ≠ SPED R$ {row.get('ICMS_SPED', 0):.2f})")
                if row.get('STATUS_ICMS_ST') == 'DIVERGENTE':
                    erros_valores.append(f"ICMS ST (XML R$ {row.get('ICMS_ST_XML', 0):.2f} ≠ SPED R$ {row.get('ICMS_ST_SPED', 0):.2f})")
                if row.get('STATUS_IPI') == 'DIVERGENTE':
                    erros_valores.append(f"IPI (XML R$ {row.get('IPI_TOTAL_XML', 0):.2f} ≠ SPED R$ {row.get('IPI_SPED', 0):.2f})")
                if row.get('STATUS_PIS') == 'DIVERGENTE':
                    erros_valores.append(f"PIS (Calc R$ {row.get('PIS_CALC', 0):.2f} ≠ SPED R$ {row.get('PIS_SPED', 0):.2f})")
                if row.get('STATUS_COFINS') == 'DIVERGENTE':
                    erros_valores.append(f"COFINS (Calc R$ {row.get('COFINS_CALC', 0):.2f} ≠ SPED R$ {row.get('COFINS_SPED', 0):.2f})")
                    
                if erros_valores:
                    linhas_divergencia.append({
                        'Nota': nota, 'Chave': chave, 'CNPJ Emitente': cnpj,
                        'Tipo de Erro': '💰 Divergência de Valores (R$)', 
                        'Descrição do Erro': " | ".join(erros_valores)
                    })
                    
                if str(row.get('STATUS_CFOP')) == 'DIVERGENTE' or 'Múltiplos' in str(row.get('STATUS_CFOP', '')):
                    linhas_divergencia.append({
                        'Nota': nota, 'Chave': chave, 'CNPJ Emitente': cnpj,
                        'Tipo de Erro': '🔄 Inconsistência de CFOP', 
                        'Descrição do Erro': f"XML aponta CFOP [{row.get('CFOP_XML', '')}] mas o SPED aponta [{row.get('CFOP_SPED', '')}]."
                    })

        df_divergencias_escritas = pd.DataFrame(linhas_divergencia)
        
        if df_divergencias_escritas.empty:
            df_divergencias_escritas = pd.DataFrame([{
                "Nota": "---", "Chave": "---", "CNPJ Emitente": "---", 
                "Tipo de Erro": "✅ Nenhum", 
                "Descrição do Erro": "Parabéns! Nenhuma divergência grave foi encontrada nesta análise."
            }])

        if colunas_report:
            if view_context: view_context.update_status("Aplicando filtros de visualização selecionados...")
            cols_to_drop_itens = []
            if not colunas_report.get("NCM", True): cols_to_drop_itens.append("NCM")
            if not colunas_report.get("IPI", True): cols_to_drop_itens.extend(["vIPI", "CST_IPI", "ALIQ_IPI", "VLR_IPI_SPED_ITEM", "STATUS_IPI", "IPI_TOTAL_XML", "IPI_SPED"])
            if not colunas_report.get("PIS", True): cols_to_drop_itens.extend(["CST_PIS", "VLR_PIS", "STATUS_PIS", "PIS_CALC", "PIS_SPED"])
            if not colunas_report.get("COFINS", True): cols_to_drop_itens.extend(["CST_COFINS", "VLR_COFINS", "STATUS_COFINS", "COFINS_CALC", "COFINS_SPED"])
            
            df_itens_final.drop(columns=[c for c in cols_to_drop_itens if c in df_itens_final.columns], inplace=True, errors='ignore')
            df_recon_relatorio.drop(columns=[c for c in cols_to_drop_itens if c in df_recon_relatorio.columns], inplace=True, errors='ignore')
            
            cols_to_drop_tot = []
            if not colunas_report.get("IPI", True): cols_to_drop_tot.append("Total IPI")
            if not colunas_report.get("CST", True): cols_to_drop_tot.extend(["CST (SPED)", "Descricao CST"])
            
            for df_t in [df_ent, df_sai]:
                if not df_t.empty:
                    df_t.drop(columns=[c for c in cols_to_drop_tot if c in df_t.columns], inplace=True, errors='ignore')

        if view_context: view_context.update_status("Gerando Relatório de Conciliação em Excel...")
        pasta_saida = path_xml if not is_sped_only else path_sped.parent
        nome_relatorio = pasta_saida / f"Relatorio_Conciliacao_{setor}_{time.strftime('%H%M')}.xlsx"
        
        gerar_relatorio_excel(
            caminho_saida=nome_relatorio, 
            df_recon_relatorio=df_recon_relatorio, 
            df_itens_aba=df_itens_final, 
            df_aliquota_aba=pd.DataFrame(), 
            df_totalizadores_entrada=df_ent, 
            df_totalizadores_saida=df_sai, 
            df_cte_bruto_aba=df_cte_final,
            df_divergencias_escritas=df_divergencias_escritas 
        )
        
        msg_final = f"Relatório salvo em:\n{nome_relatorio}"

        if path_template and path_template.exists():
            if view_context: view_context.update_status("Preenchendo Planilha de Apuração...")
            try:
                df_base_difal = None
                if not df_chaves_difal.empty and not df_sped_analitico_combinado.empty:
                    try:
                        df_m = pd.merge(df_sped_analitico_combinado, df_chaves_difal, on='CHV_NFE', how='inner')
                        if not df_m.empty:
                            df_base_difal = df_m.groupby('CFOP_SPED_ITEM')['VL_BC_ICMS_SPED_ITEM'].sum().reset_index()
                            df_base_difal.rename(columns={'CFOP_SPED_ITEM': 'CFOP', 'VL_BC_ICMS_SPED_ITEM': 'VALOR_BASE_DIFAL'}, inplace=True)
                    except: pass

                if setor == "Moveleiro": path_apuracao = preencher_template_moveleiro(path_template, df_ent, df_sai, df_base_difal)
                elif setor == "E-commerce": path_apuracao = preencher_template_ecommerce(path_template, df_ent, df_sai)
                else: path_apuracao = preencher_template_apuracao(path_template, df_ent, df_sai)
                msg_final += f"\n\nPlanilha de Apuração gerada em:\n{path_apuracao}"
            except Exception as e:
                msg_final += f"\n\nERRO na Apuração: {e}"

        return msg_final

   
    def _gerar_insights_ia(self, df_conciliacao: pd.DataFrame, df_itens: pd.DataFrame, contexto_ia: str, view_context: Any):
        """
        Nova função que analisa os dados utilizando o NOVO SDK do Gemini (google-genai).
        """
        if not view_context:
            return
            
        if not genai or not GEMINI_API_KEY or GEMINI_API_KEY == "COLE_SUA_CHAVE_AQUI":
            view_context.update_status("⚠️ IA Desativada: Chave Gemini não encontrada no config.py.", is_error=True, is_ai=True)
            return
            
        view_context.update_status("Iniciando motor de Inteligência Artificial para laudo narrativo...", is_ai=True)
        
        try:
            # Inicialização do novo client SDK
            client = genai.Client(api_key=GEMINI_API_KEY)
            
            # --- Preparar resumo inteligente para economizar tokens ---
            total_notas = len(df_conciliacao) if not df_conciliacao.empty else 0
            divergencias_texto = []
            
            if not df_conciliacao.empty:
                df_erros = df_conciliacao[df_conciliacao['STATUS_GERAL'] == 'DIVERGENTE']
                
                qtd_erros_valor = len(df_erros[df_erros['STATUS_VALOR'] == 'DIVERGENTE']) if 'STATUS_VALOR' in df_erros else 0
                if qtd_erros_valor > 0: divergencias_texto.append(f"- {qtd_erros_valor} notas com divergência no Valor Total.")
                
                qtd_faltantes = len(df_conciliacao[df_conciliacao['SITUACAO_NOTA'].isin(['FALTA XML', 'FALTA NO SPED'])])
                if qtd_faltantes > 0: divergencias_texto.append(f"- {qtd_faltantes} notas em descompasso (faltam no XML ou no SPED).")
                
                for imposto in ['ICMS', 'IPI', 'PIS', 'COFINS', 'ICMS_ST']:
                    col = f'STATUS_{imposto}'
                    if col in df_erros.columns:
                        qtd_imp = len(df_erros[df_erros[col] == 'DIVERGENTE'])
                        if qtd_imp > 0: divergencias_texto.append(f"- {qtd_imp} notas com impostos divergentes na base de {imposto}.")
                        
            resumo = "\n".join(divergencias_texto) if divergencias_texto else "A escrituração aparenta estar perfeita, sem divergências contábeis graves."
            
            prompt_ia = f"""
            Você é um Consultor Fiscal Sênior analisando um cruzamento entre XMLs e a escrituração do SPED.
            
            DADOS DO LOTE:
            - Volume analisado: {total_notas} notas.
            - Principais ofensores detectados automaticamente pelo sistema:
            {resumo}
            
            DIRETRIZ DA EQUIPE / INSTRUÇÃO EXTRA:
            "{contexto_ia}"
            
            TAREFA: Escreva um breve laudo diagnóstico de no máximo 4 parágrafos pequenos. 
            Não crie tabelas. Seja extremamente profissional e direto. 
            Alerte sobre as possíveis multas se esses ofensores específicos forem enviados à Receita assim, 
            e diga o que a equipe contábil deve priorizar revisar agora.
            """
            
            view_context.update_status("IA processando laudo fiscal. Aguarde...", is_ai=True)
            
            # Chamada atualizada de geração de conteúdo
            resposta = client.models.generate_content(
                model='gemini-1.5-flash',
                contents=prompt_ia
            )
            texto_formatado = resposta.text.strip()
            
            view_context.update_status("💡 [LAUDO DA INTELIGÊNCIA ARTIFICIAL]:", is_ai=True)
            
            for linha in texto_formatado.split('\n'):
                if linha.strip():
                    view_context.update_status(linha, is_ai=True)
                    
        except Exception as e:
            view_context.update_status(f"Erro ao processar insights via IA: {str(e)}", is_error=True, is_ai=True)

    def gerar_template_regras(self, json_path, out_path):
        try:
            gerar_template_de_regras(json_path, out_path)
            return f"Gerado: {out_path}"
        except Exception as e:
            return f"Erro ao gerar template: {e}"