import pandas as pd
import os
from openpyxl import Workbook
from openpyxl.styles import Font, Alignment, Border, Side, PatternFill
from openpyxl.utils import get_column_letter

# gera o relatório excel do SPED
def generate_fiscal_report(df: pd.DataFrame, output_path: str):
    if df is None or df.empty:
        return False

    wb = Workbook()
    ws = wb.active
    ws.title = "Consolidação CST_CFOP"

    # estilos padronizados (cores e bordas)
    header_fill = PatternFill(start_color="1F4E78", end_color="1F4E78", fill_type="solid")
    sub_header_fill = PatternFill(start_color="2F75B5", end_color="2F75B5", fill_type="solid")
    white_font = Font(color="FFFFFF", bold=True, size=11)
    thin_border = Border(left=Side(style='thin'), right=Side(style='thin'), 
                         top=Side(style='thin'), bottom=Side(style='thin'))

    # título geral na primeira linha
    ws.merge_cells('A1:O1')
    main_cell = ws['A1']
    main_cell.value = "REGISTROS FISCAIS - CONSOLIDAÇÃO (A, C, D)"
    main_cell.font = Font(bold=True, size=14, color="FFFFFF")
    main_cell.alignment = Alignment(horizontal='center', vertical='center')
    main_cell.fill = header_fill

    # agrupa as colunas de PIS e COFINS na linha 2
    ws.merge_cells('H2:K2')
    pis_cell = ws['H2']
    pis_cell.value = "PIS/PASEP"
    pis_cell.alignment = Alignment(horizontal='center', vertical='center')
    pis_cell.font = white_font
    pis_cell.fill = sub_header_fill
    for col in range(8, 12): ws.cell(row=2, column=col).border = thin_border 

    ws.merge_cells('L2:O2')
    cofins_cell = ws['L2']
    cofins_cell.value = "COFINS"
    cofins_cell.alignment = Alignment(horizontal='center', vertical='center')
    cofins_cell.font = white_font
    cofins_cell.fill = sub_header_fill
    for col in range(12, 16): ws.cell(row=2, column=col).border = thin_border 

    # nome das colunas
    cols = [
        "Bloco", "N° Nota", "CFOP", "Vl Contábil", "Vl ICMS", "Vl ICMS ST", "Vl IPI",
        "CST PIS", "Base PIS", "Aliq %", "Vl PIS",
        "CST COF", "Base COF", "Aliq %", "Vl COFINS"
    ]
    
    for i, col_name in enumerate(cols):
        cell = ws.cell(row=3, column=i+1, value=col_name)
        cell.font = white_font
        cell.fill = sub_header_fill
        cell.alignment = Alignment(horizontal='center', vertical='center')
        cell.border = thin_border

    # joga os dados do dataframe pra planilha
    for r_idx, row in df.iterrows():
        excel_row = r_idx + 4
        
        # depara: (coluna_excel, valor, formato_numero)
        data_map = [
            (1, row.get('Bloco', ''), None),
            (2, row.get('Num_Doc', ''), None),
            (3, row.get('CFOP', ''), None),
            (4, row.get('Valor_Item', 0.0), '#,##0.00'),
            (5, row.get('Valor_ICMS', 0.0), '#,##0.00'),
            (6, row.get('Valor_ICMS_ST', 0.0), '#,##0.00'),
            (7, row.get('Valor_IPI', 0.0), '#,##0.00'),
            (8, row.get('CST_PIS', ''), None),
            (9, row.get('Base_PIS', 0.0), '#,##0.00'),
            (10, row.get('Aliq_PIS', 0.0), '0.00'),
            (11, row.get('Valor_PIS', 0.0), '#,##0.00'),
            (12, row.get('CST_COFINS', ''), None),
            (13, row.get('Base_COFINS', 0.0), '#,##0.00'),
            (14, row.get('Aliq_COFINS', 0.0), '0.00'),
            (15, row.get('Valor_COFINS', 0.0), '#,##0.00')
        ]

        for col_idx, val, fmt in data_map:
            cell = ws.cell(row=excel_row, column=col_idx, value=val)
            cell.border = thin_border
            if fmt:
                cell.number_format = fmt
            
            # centraliza textos curtos pra dar uma organizada visual
            if col_idx in [1, 3, 8, 12]: 
                cell.alignment = Alignment(horizontal='center')

    # ajustes de usabilidade
    ws.freeze_panes = 'A4' # trava o cabeçalho
    ws.auto_filter.ref = f"A3:O{len(df) + 3}" # adiciona filtro

    # ajusta a largura das colunas dinamicamente
    for i, col in enumerate(ws.columns, 1):
        column_letter = get_column_letter(i)
        max_length = 0
        
        # acha o maior texto na coluna
        for cell in col:
            try:
                if cell.value:
                    cell_len = len(str(cell.value))
                    if cell_len > max_length:
                        max_length = cell_len
            except:
                pass
        
        # dá um respiro na largura (nem muito espremido, nem gigante)
        adjusted_width = (max_length + 2) * 1.1
        if adjusted_width < 8: adjusted_width = 8
        if adjusted_width > 50: adjusted_width = 50
        
        ws.column_dimensions[column_letter].width = adjusted_width

    wb.save(output_path)
    return True

# gerador genérico de relatórios
def generate_generic_report(data_list: list, output_path: str, titulo="Relatório Exportado"):
    if not data_list: return False

    # converte pra df pra facilitar a manipulação
    df = pd.DataFrame(data_list)
    
    wb = Workbook()
    ws = wb.active
    ws.title = "Dados"

    # padroniza o visual
    header_fill = PatternFill(start_color="1F4E78", end_color="1F4E78", fill_type="solid")
    white_font = Font(color="FFFFFF", bold=True, size=11)
    thin_border = Border(left=Side(style='thin'), right=Side(style='thin'), top=Side(style='thin'), bottom=Side(style='thin'))

    # título principal
    max_col = len(df.columns)
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=max_col)
    cell_title = ws.cell(row=1, column=1, value=titulo.upper())
    cell_title.font = Font(bold=True, size=14, color="FFFFFF")
    cell_title.alignment = Alignment(horizontal='center', vertical='center')
    cell_title.fill = header_fill

    # nome das colunas
    for col_idx, column_name in enumerate(df.columns, 1):
        cell = ws.cell(row=2, column=col_idx, value=str(column_name).upper())
        cell.font = white_font
        cell.fill = header_fill
        cell.alignment = Alignment(horizontal='center', vertical='center')
        cell.border = thin_border

    # preenche os dados
    for r_idx, row in df.iterrows():
        for c_idx, value in enumerate(row):
            cell = ws.cell(row=r_idx + 3, column=c_idx + 1, value=value)
            cell.border = thin_border
            
            # centraliza se for texto curto ou data
            if isinstance(value, str) and len(value) < 25:
                cell.alignment = Alignment(horizontal='center')

    # acabamento (filtros e painéis)
    ws.freeze_panes = 'A3'
    ws.auto_filter.ref = f"A2:{get_column_letter(max_col)}{len(df) + 2}"

    # ajuste automático de largura
    for i, col in enumerate(ws.columns, 1):
        column_letter = get_column_letter(i)
        max_length = 0
        for cell in col:
            try:
                if cell.value and len(str(cell.value)) > max_length:
                    max_length = len(str(cell.value))
            except: pass
        
        adjusted_width = (max_length + 2) * 1.2
        if adjusted_width > 60: adjusted_width = 60
        if adjusted_width < 12: adjusted_width = 12
        ws.column_dimensions[column_letter].width = adjusted_width

    wb.save(output_path)
    return True