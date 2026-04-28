# ARQUIVO: src/utils/report_conciliacao.py
import logging
import pandas as pd
from pathlib import Path
from typing import Dict

# --- IMPORTAÇÕES DO OPENPYXL ---
try:
    from openpyxl.styles import PatternFill, Font, Alignment, Border, Side
    from openpyxl.formatting.rule import CellIsRule, FormulaRule
    from openpyxl.utils import get_column_letter
    from openpyxl.worksheet.worksheet import Worksheet
except ImportError:
    raise ImportError("A biblioteca 'openpyxl' é necessária. Instale com: pip install openpyxl")

def gerar_relatorio_excel(
    caminho_saida: Path,
    df_recon_relatorio: pd.DataFrame,
    df_itens_aba: pd.DataFrame,
    df_aliquota_aba: pd.DataFrame,
    df_totalizadores_entrada: pd.DataFrame, 
    df_totalizadores_saida: pd.DataFrame,
    df_cte_bruto_aba: pd.DataFrame,
    df_divergencias_escritas: pd.DataFrame = None # NOVO PARÂMETRO
) -> None:
    """Gera o arquivo Excel final com todas as abas e formatações."""
    
    writer = None
    try:
        writer = pd.ExcelWriter(str(caminho_saida), engine='openpyxl')
    except Exception as e:
        logging.error(f"Erro ao criar ExcelWriter: {e}")
        raise

    # --- Definição dos Estilos Gerais ---
    header_fill = PatternFill(start_color='2D3E50', end_color='2D3E50', fill_type='solid')
    header_font = Font(bold=True, color='FFFFFF')
    header_align = Alignment(horizontal='center', vertical='center', wrap_text=True)
    thin_border = Border(left=Side(style='thin'), right=Side(style='thin'), top=Side(style='thin'), bottom=Side(style='thin'))

    ok_fill = PatternFill(start_color='C6EFCE', end_color='C6EFCE', fill_type='solid')
    ok_font = Font(color='006100')
    divergent_fill = PatternFill(start_color='FFC7CE', end_color='FFC7CE', fill_type='solid')
    divergent_font = Font(color='9C0006')
    revisar_fill = PatternFill(start_color='FFEB9C', end_color='FFEB9C', fill_type='solid')
    revisar_font = Font(color='9C6500')
    multiple_fill = PatternFill(start_color='FFFF00', end_color='FFFF00', fill_type='solid')
    multiple_font = Font(bold=True)
    na_font = Font(color='808080', italic=True)

    sped_only_fill = PatternFill(start_color='DDEBF7', end_color='DDEBF7', fill_type='solid')
    sped_only_font = Font(color='1F4E78', bold=True)

    format_currency = 'R$ #,##0.00'
    format_percent = '0.00%'
    format_number = '#,##0.0000'
    format_mva = '0.00'
    format_aliquota = '0.00' 

    def apply_styles_and_rules_v2(ws: Worksheet, df: pd.DataFrame, status_cols_map: Dict, cfop_cols_map: Dict, col_formats_map: Dict):
        """Aplica cabeçalho, larguras, formatos e formatação condicional."""
        if df.empty: return
        max_row = ws.max_row
        
        for cell in ws[1]: 
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = header_align
            cell.border = thin_border

        for col_name, col_idx in status_cols_map.items():
            col_letter = get_column_letter(col_idx + 1)
            cell_range = f"{col_letter}2:{col_letter}{max_row}"
            first_cell = f"{col_letter}2"

            if col_name == 'TIPO_NOTA':
                ws.conditional_formatting.add(cell_range, CellIsRule(operator='equal', formula=['"Devolução"'], stopIfTrue=True, fill=divergent_fill, font=divergent_font))
                ws.conditional_formatting.add(cell_range, CellIsRule(operator='equal', formula=['"Complementar"'], stopIfTrue=True, fill=revisar_fill, font=revisar_font))
                ws.conditional_formatting.add(cell_range, CellIsRule(operator='equal', formula=['"Ajuste"'], stopIfTrue=True, fill=revisar_fill, font=revisar_font))
                ws.conditional_formatting.add(cell_range, FormulaRule(formula=[f'ISNUMBER(SEARCH("Energia Elétrica",{first_cell}))'], stopIfTrue=True, fill=revisar_fill, font=revisar_font))
                ws.conditional_formatting.add(cell_range, FormulaRule(formula=[f'ISNUMBER(SEARCH("Comunicação",{first_cell}))'], stopIfTrue=True, fill=revisar_fill, font=revisar_font))

            ws.conditional_formatting.add(cell_range, CellIsRule(operator='equal', formula=['"DIVERGENTE"'], stopIfTrue=True, fill=divergent_fill, font=divergent_font))
            ws.conditional_formatting.add(cell_range, CellIsRule(operator='equal', formula=['"FALTA XML"'], stopIfTrue=True, fill=divergent_fill, font=divergent_font))
            ws.conditional_formatting.add(cell_range, CellIsRule(operator='equal', formula=['"FALTA NO SPED"'], stopIfTrue=True, fill=divergent_fill, font=divergent_font))
            ws.conditional_formatting.add(cell_range, CellIsRule(operator='equal', formula=['"SPED ONLY"'], stopIfTrue=True, fill=sped_only_fill, font=sped_only_font))
            ws.conditional_formatting.add(cell_range, CellIsRule(operator='equal', formula=['"INFO SPED"'], stopIfTrue=True, fill=sped_only_fill, font=sped_only_font))
            ws.conditional_formatting.add(cell_range, FormulaRule(formula=[f'ISNUMBER(SEARCH("REVISAR",{first_cell}))'], stopIfTrue=True, fill=revisar_fill, font=revisar_font))
            ws.conditional_formatting.add(cell_range, CellIsRule(operator='equal', formula=['"SEM CNPJ NO XML"'], stopIfTrue=True, fill=revisar_fill, font=revisar_font))
            ws.conditional_formatting.add(cell_range, CellIsRule(operator='equal', formula=['"OK"'], stopIfTrue=True, fill=ok_fill, font=ok_font))
            ws.conditional_formatting.add(cell_range, CellIsRule(operator='equal', formula=['"N/A"'], stopIfTrue=True, font=na_font))

        for col_name, col_idx in cfop_cols_map.items():
            col_letter = get_column_letter(col_idx + 1)
            cell_range = f"{col_letter}2:{col_letter}{max_row}"
            first_cell = f"{col_letter}2"
            ws.conditional_formatting.add(cell_range, FormulaRule(formula=[f'ISNUMBER(SEARCH("/",{first_cell}))'], stopIfTrue=True, fill=multiple_fill, font=multiple_font))
            if col_name == 'STATUS_CFOP':
                ws.conditional_formatting.add(cell_range, FormulaRule(formula=[f'ISNUMBER(SEARCH("Múltiplos",{first_cell}))'], stopIfTrue=True, fill=multiple_fill, font=multiple_font))

        for col_idx_0based, (col_name, width, num_format) in col_formats_map.items():
            col_letter = get_column_letter(col_idx_0based + 1)
            ws.column_dimensions[col_letter].width = width
            if num_format and max_row > 1:
                for row_idx in range(2, max_row + 1):
                    ws.cell(row=row_idx, column=col_idx_0based + 1).number_format = num_format
                            
        ws.freeze_panes = 'A2'
        ws.auto_filter.ref = ws.dimensions

    try:
        # =====================================================================
        # NOVA ABA COM ESTILO BONITO: Resumo_Divergencias
        # =====================================================================
        if df_divergencias_escritas is not None and not df_divergencias_escritas.empty:
            logging.info("Gerando aba 'Resumo_Divergencias'...")
            df_divergencias_escritas.to_excel(writer, sheet_name='Resumo_Divergencias', index=False)
            ws_div = writer.sheets['Resumo_Divergencias']
            
            ws_div.sheet_properties.tabColor = "C00000" # Guia vermelha

            # Cores de fundo temáticas (Tons pastel)
            fill_ausencia = PatternFill(start_color='FFEEEE', end_color='FFEEEE', fill_type='solid') # Vermelho bem clarinho
            fill_valor = PatternFill(start_color='FFFFE0', end_color='FFFFE0', fill_type='solid') # Amarelo bem clarinho
            fill_cfop = PatternFill(start_color='E6F2FF', end_color='E6F2FF', fill_type='solid') # Azul bem clarinho
            fill_default = PatternFill(start_color='F9F9F9', end_color='F9F9F9', fill_type='solid') # Cinza super claro

            # Cabeçalho Premium
            ws_div.row_dimensions[1].height = 25
            for cell in ws_div[1]: 
                cell.fill = PatternFill(start_color='8B0000', end_color='8B0000', fill_type='solid') # Vermelho Escuro
                cell.font = Font(bold=True, color='FFFFFF', size=12)
                cell.alignment = Alignment(horizontal='center', vertical='center')
                cell.border = thin_border
                
            # Larguras ajustadas
            for col_idx, col_name in enumerate(df_divergencias_escritas.columns, 1):
                col_letter = get_column_letter(col_idx)
                if col_name == 'Nota': ws_div.column_dimensions[col_letter].width = 16
                elif col_name == 'Chave': ws_div.column_dimensions[col_letter].width = 48
                elif col_name == 'CNPJ Emitente': ws_div.column_dimensions[col_letter].width = 20
                elif col_name == 'Tipo de Erro': ws_div.column_dimensions[col_letter].width = 38
                elif col_name == 'Descrição do Erro': ws_div.column_dimensions[col_letter].width = 110
                        
            # Formatação Linha a Linha
            for row_idx, row in enumerate(ws_div.iter_rows(min_row=2, max_row=ws_div.max_row, min_col=1, max_col=ws_div.max_column), start=2):
                tipo_erro = str(row[3].value) 
                linha_fill = fill_default
                if 'Ausência' in tipo_erro: linha_fill = fill_ausencia
                elif 'Divergência' in tipo_erro: linha_fill = fill_valor
                elif 'Inconsistência' in tipo_erro: linha_fill = fill_cfop
                elif 'Nenhum' in tipo_erro: linha_fill = PatternFill(start_color='E6FFE6', end_color='E6FFE6', fill_type='solid') # Verde claro

                for i, cell in enumerate(row):
                    cell.border = thin_border
                    cell.fill = linha_fill
                    
                    if i == 4: # Descrição do Erro (Alinhado à esquerda com quebra de linha)
                        cell.alignment = Alignment(horizontal='left', vertical='center', wrap_text=True)
                    elif i == 1: # Chave (Fonte de código/Consolas)
                        cell.alignment = Alignment(horizontal='center', vertical='center')
                        cell.font = Font(name='Consolas', size=10)
                    else: # O resto centralizado
                        cell.alignment = Alignment(horizontal='center', vertical='center')
                        
            ws_div.freeze_panes = 'A2'
            ws_div.auto_filter.ref = ws_div.dimensions


        # =====================================================================
        # GERAÇÃO DAS ABAS PADRÕES
        # =====================================================================
        if not df_recon_relatorio.empty:
            df_recon_relatorio.to_excel(writer, sheet_name='Conciliacao', index=False)
            ws_conciliacao = writer.sheets['Conciliacao']
            
            status_cols_conc = {}
            cfop_cols_conc = {}
            col_formats_conc = {}
            
            for col_idx, col_name in enumerate(df_recon_relatorio.columns):
                num_format_to_apply = None
                width = 18
                
                if str(col_name).startswith('STATUS_') or col_name == 'SITUACAO_NOTA':
                    status_cols_conc[col_name] = col_idx
                
                if col_name in ['CFOP_XML', 'CFOP_SPED', 'STATUS_CFOP']:
                    cfop_cols_conc[col_name] = col_idx
                
                if any(substring in str(col_name) for substring in ['VL_', 'ICMS', 'IPI', 'PIS', 'COFINS', 'FCP', 'BC_']):
                    num_format_to_apply = format_currency
                elif col_name == 'CHV_NFE': width = 48
                elif col_name == 'CEST_XML': width = 25
                elif col_name == 'TIPO_NOTA': 
                    width = 25
                    status_cols_conc[col_name] = col_idx 
                else:
                    try: max_len = max(len(str(col_name)), df_recon_relatorio[col_name].astype(str).map(len).max(), 8) + 2
                    except: max_len = len(str(col_name)) + 5
                    width = min(max_len, 60)
                
                col_formats_conc[col_idx] = (col_name, width, num_format_to_apply)
            
            apply_styles_and_rules_v2(ws_conciliacao, df_recon_relatorio, status_cols_conc, cfop_cols_conc, col_formats_conc)

        if not df_itens_aba.empty:
            df_itens_aba.to_excel(writer, sheet_name='Itens_XML', index=False)
            ws_itens = writer.sheets['Itens_XML']
            
            status_cols_itens = {}
            cfop_cols_itens = {}
            col_formats_itens = {}

            for col_idx, col_name in enumerate(df_itens_aba.columns):
                num_format_to_apply = None
                width = 18
                
                if str(col_name).startswith('STATUS_') or col_name == 'SITUACAO_NOTA':
                    status_cols_itens[col_name] = col_idx
                
                sped_item_currency_cols = ['VL_OPR_SPED_ITEM', 'VL_BC_ICMS_SPED_ITEM', 'VL_ICMS_SPED_ITEM', 'VL_BC_ICMS_ST_SPED_ITEM', 'VL_ICMS_ST_SPED_ITEM', 'VLR_IPI_SPED_ITEM']
                
                if (any(substring in str(col_name) for substring in ['VL_', '_SPED', '_CALC', '_XML', 'VLR_', 'DIF_', 'IPI_SPED (Item C170)']) or col_name in sped_item_currency_cols) \
                    and col_name not in ['CFOP_XML', 'CFOP_SPED', 'CFOP_SPED_ITEM', 'CST_ICMS_XML', 'VLR_UNIT', 'CST_ICMS_SPED_ITEM']:
                    num_format_to_apply = format_currency
                    width = 16
                elif col_name == 'pICMS_XML': 
                    num_format_to_apply = format_percent
                    width = 10
                elif col_name == 'MVA ORIGINAL': 
                    num_format_to_apply = format_mva
                    width = 12
                elif col_name == 'QTD' or col_name == 'VLR_UNIT': 
                    num_format_to_apply = format_number
                    width = 14
                elif col_name == 'CHV_NFE': width = 48
                elif col_name == 'CEST': width = 25
                elif col_name == 'TIPO_NOTA': 
                    width = 25
                    status_cols_itens[col_name] = col_idx
                elif col_name == 'TIPO_DESTINATARIO': width = 10
                else:
                    try: max_len = max(len(str(col_name)), df_itens_aba[col_name].astype(str).map(len).max(), 8) + 2
                    except: max_len = len(str(col_name)) + 5
                    width = min(max_len, 40)
                    
                col_formats_itens[col_idx] = (col_name, width, num_format_to_apply)
            
            apply_styles_and_rules_v2(ws_itens, df_itens_aba, status_cols_itens, cfop_cols_itens, col_formats_itens)

        if not df_aliquota_aba.empty:
            df_aliquota_aba.to_excel(writer, sheet_name='Aliquota_XML', index=False)
            ws_aliquota = writer.sheets['Aliquota_XML']
            
            col_formats_aliquota = {}
            for col_idx, col_name in enumerate(df_aliquota_aba.columns):
                num_format_to_apply = None
                width = 18
                if col_name == 'Aliquota ICMS (XML)': num_format_to_apply = format_percent
                elif col_name == 'MVA Original (Regra)': num_format_to_apply = format_mva; width = 15
                elif col_name in ['VLR_BC_ICMS_XML', 'VLR_ICMS', 'VLR_ICMS_ST', 'VLR_PROD', 'VLR_TOTAL_NF', 'VLR_ICMS_SOMA_SN']: num_format_to_apply = format_currency
                elif col_name == 'CEST': width = 25
                elif col_name == 'TIPO_NOTA': width = 25
                else:
                    try: max_len = max(len(str(col_name)), df_aliquota_aba[col_name].astype(str).map(len).max(), 8) + 2
                    except: max_len = len(str(col_name)) + 5
                    width = min(max_len, 40)
                col_formats_aliquota[col_idx] = (col_name, width, num_format_to_apply)
            apply_styles_and_rules_v2(ws_aliquota, df_aliquota_aba, {}, {}, col_formats_aliquota)
            
        if not df_totalizadores_entrada.empty:
            df_totalizadores_entrada.to_excel(writer, sheet_name='Totalizadores_Entrada', index=False)
            ws_totalizadores_ent = writer.sheets['Totalizadores_Entrada']
            col_formats_ent = {}
            for col_idx, col_name in enumerate(df_totalizadores_entrada.columns):
                num_format_to_apply = None
                width = 18
                if col_name in ['Total Operação', 'Base de Cálculo ICMS', 'Total ICMS', 'Base de Cálculo ICMS ST', 'Total ICMS ST', 'Total IPI']: num_format_to_apply = format_currency; width = 19
                elif col_name == 'Alíquota ICMS': num_format_to_apply = format_aliquota; width = 12
                elif col_name == 'Alíquota (SPED)': num_format_to_apply = format_aliquota; width = 15 
                elif col_name == 'CFOP (SPED)': width = 12
                elif col_name == 'CST (SPED)': width = 10
                elif col_name == 'Descricao CST': num_format_to_apply = None; width = 45
                elif col_name == 'QTD Documentos': width = 10
                col_formats_ent[col_idx] = (col_name, width, num_format_to_apply)
            apply_styles_and_rules_v2(ws_totalizadores_ent, df_totalizadores_entrada, {}, {}, col_formats_ent)

        if not df_totalizadores_saida.empty:
            df_totalizadores_saida.to_excel(writer, sheet_name='Totalizadores_Saida', index=False)
            ws_totalizadores_sai = writer.sheets['Totalizadores_Saida']
            col_formats_sai = {}
            for col_idx, col_name in enumerate(df_totalizadores_saida.columns):
                num_format_to_apply = None
                width = 18
                if col_name in ['Total Operação', 'Base de Cálculo ICMS', 'Total ICMS', 'Base de Cálculo ICMS ST', 'Total ICMS ST', 'Total IPI']: num_format_to_apply = format_currency; width = 19
                elif col_name == 'Alíquota ICMS': num_format_to_apply = format_aliquota; width = 12
                elif col_name == 'Alíquota (SPED)': num_format_to_apply = format_aliquota; width = 15
                elif col_name == 'CFOP (SPED)': width = 12
                elif col_name == 'CST (SPED)': width = 10
                elif col_name == 'Descricao CST': num_format_to_apply = None; width = 45
                elif col_name == 'QTD Documentos': width = 10
                col_formats_sai[col_idx] = (col_name, width, num_format_to_apply)
            apply_styles_and_rules_v2(ws_totalizadores_sai, df_totalizadores_saida, {}, {}, col_formats_sai)
            
        if not df_cte_bruto_aba.empty:
            df_cte_bruto_aba.to_excel(writer, sheet_name='Dados_CTe_SPED', index=False)
            ws_cte = writer.sheets['Dados_CTe_SPED']
            status_cols_cte = {}
            cfop_cols_cte = {}
            col_formats_cte = {}
            for col_idx, col_name in enumerate(df_cte_bruto_aba.columns):
                num_format_to_apply = None
                width = 18
                if str(col_name).startswith('STATUS_') or col_name == 'SITUACAO_CTE': status_cols_cte[col_name] = col_idx; width = 15
                elif col_name in ['VL_OPR_SPED_D190', 'VL_BC_ICMS_SPED_D190', 'VL_ICMS_SPED_D190', 'VL_OPR_XML', 'VL_BC_ICMS_XML', 'VL_ICMS_XML']: num_format_to_apply = format_currency; width = 19
                elif col_name == 'ALIQ_ICMS_SPED_D190': num_format_to_apply = format_aliquota; width = 12
                elif col_name == 'CHV_CTE': width = 48
                elif col_name in ['CST_ICMS_SPED_D190', 'CFOP_SPED_D190', 'CFOP_XML', 'CST_XML']:
                    width = 10
                    if str(col_name).startswith('CFOP_'): cfop_cols_cte[col_name] = col_idx
                else: width = 15 
                col_formats_cte[col_idx] = (col_name, width, num_format_to_apply)
            apply_styles_and_rules_v2(ws_cte, df_cte_bruto_aba, status_cols_cte, cfop_cols_cte, col_formats_cte)

        if hasattr(writer, 'close'): writer.close()
        elif hasattr(writer, 'save'): writer.save()

    except Exception as e:
        logging.exception("Ocorreu uma falha crítica na geração do relatório Excel.")
        try:
            if writer is not None:
                if hasattr(writer, 'close'): writer.close()
                elif hasattr(writer, 'save'): writer.save()
        except Exception as close_e:
            logging.error(f"Erro ao tentar fechar o ExcelWriter após falha: {close_e}")
        raise