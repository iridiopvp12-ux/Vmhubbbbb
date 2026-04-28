import os
import re
import pandas as pd
import pdfplumber
from openpyxl.styles import PatternFill, Font, Alignment
from openpyxl.utils import get_column_letter

def normalizar_nf(nf_suja):
    """
    Limpa o número da NF da folha de cálculo.
    Remove '.0', espaços, letras e zeros à esquerda.
    """
    nf_str = str(nf_suja).strip()
    if nf_str.endswith('.0'):
        nf_str = nf_str[:-2]
    nf_str = re.sub(r'\D', '', nf_str)
    return nf_str.lstrip('0')

def extrair_dados_completos_pdf(caminho_pdf):
    """
    Extração blindada focada na Chave de Acesso (44 dígitos) e ancoragem explícita.
    """
    dados_notas = {}

    try:
        with pdfplumber.open(caminho_pdf) as pdf:
            print(f"A ler o ficheiro PDF com {len(pdf.pages)} páginas...")
            
            for i, pagina in enumerate(pdf.pages):
                try:
                    texto = pagina.extract_text()
                    if not texto:
                        continue
                    
                    nf_limpa = None
                    
                    match_chave = re.search(r'(?<!\d)(?:\d[\s\.\-]*){44}(?!\d)', texto)
                    if match_chave:
                        chave = re.sub(r'\D', '', match_chave.group())
                        if len(chave) == 44:
                            nf_limpa = chave[25:34].lstrip('0')
                    
                    if not nf_limpa:
                        match_nf = re.search(r'(?:N[º°oO]?[\.\:]*|N[uú]mero|NF-e|DANFE)[\s\:]*0*([1-9][\d\.]*)', texto, re.IGNORECASE)
                        if match_nf:
                            nf_limpa = re.sub(r'\D', '', match_nf.group(1))

                    if not nf_limpa:
                        print(f"⚠️ Página {i+1}: Nenhuma Nota Fiscal encontrada. A ignorar...")
                        continue

                    def buscar_valor_fiscal(label, txt):
                        pattern = rf'{label}.{{0,150}}?(\d{{1,3}}(?:[\.,]\d{{3}})*[\.,]\d{{2}}|\d+[\.,]\d{{2}})'
                        m = re.search(pattern, txt, re.IGNORECASE | re.DOTALL)
                        if m:
                            valor_str = m.group(1)
                            inteiro = re.sub(r'\D', '', valor_str[:-3])
                            if not inteiro: inteiro = '0'
                            decimal = valor_str[-2:]
                            return float(f"{inteiro}.{decimal}")
                        return 0.0

                    v_total  = buscar_valor_fiscal(r'VALOR TOTAL DA NOTA|Valor Total(?:[:\s]*R\$)?', texto)
                    v_icms   = buscar_valor_fiscal(r'VALOR DO I[C|E]MS', texto)
                    v_ipi    = buscar_valor_fiscal(r'VALOR(?: DO)? IPI', texto)
                    v_pis    = buscar_valor_fiscal(r'VALOR DO PIS', texto)
                    v_cofins = buscar_valor_fiscal(r'VALOR DO COFINS', texto)

                    print(f"✅ Página {i+1}: NF {nf_limpa} extraída com Sucesso (Total: R$ {v_total})")

                    if nf_limpa not in dados_notas or v_total > dados_notas[nf_limpa]['total']:
                        dados_notas[nf_limpa] = {
                            'total': v_total, 'icms': v_icms, 'ipi': v_ipi,
                            'pis': v_pis, 'cofins': v_cofins
                        }
                        
                except Exception as e_pag:
                    print(f"❌ Erro técnico ao processar a página {i+1}: {e_pag}")
                    continue

    except Exception as e:
        print(f"Erro fatal ao abrir o ficheiro PDF: {e}")

    return dados_notas

def auditar_notas(caminho_planilha, caminho_pdf_unico, caminho_saida="Relatorio_Auditoria_Fiscal_Completo.xlsx"):
    resultados = []

    try:
        df_bruto = pd.read_excel(caminho_planilha, header=None)
    except Exception as e:
        return f"Erro ao ler a folha de cálculo: {e}"

    dados_pdf = extrair_dados_completos_pdf(caminho_pdf_unico)
    if not dados_pdf:
        return "Erro: O script não conseguiu identificar nenhuma nota válida no PDF."

    def limpar_valor(val):
        val_str = str(val).strip().upper()
        if pd.isna(val) or val_str in ['NAN', 'NULL', 'NONE', '']:
            return 0.0
            
        val_str = re.sub(r'[R\$\s]', '', val_str) 
        
        if ',' in val_str and '.' in val_str:
            val_str = val_str.replace('.', '').replace(',', '.')
        elif ',' in val_str:
            val_str = val_str.replace(',', '.')
            
        try:
            return float(val_str)
        except ValueError:
            return 0.0

    linhas_sistema = []
    linhas_analisadas = 0
    
    for _, row in df_bruto.iterrows():
        valor_coluna_f = row.get(5, '')
        nf_raw = normalizar_nf(valor_coluna_f)
        
        if not nf_raw or not nf_raw.isdigit():
            continue

        linhas_analisadas += 1
        
        ctb        = str(row.get(9, '')).strip()
        cfop       = str(row.get(11, '')).strip()
        cst        = str(row.get(12, '')).strip()
        
        v_contabil = limpar_valor(row.get(13, 0.0))
        bc_icms    = limpar_valor(row.get(14, 0.0))
        icms       = limpar_valor(row.get(15, 0.0))
        ipi        = limpar_valor(row.get(17, 0.0))
        bc_pis     = limpar_valor(row.get(18, 0.0))
        pis        = limpar_valor(row.get(19, 0.0))
        bc_cofins  = limpar_valor(row.get(20, 0.0))
        cofins     = limpar_valor(row.get(22, 0.0))

        linhas_sistema.append({
            'nf': nf_raw, 'ctb': ctb, 'cfop': cfop, 'cst': cst,
            'v_contabil': v_contabil, 'bc_icms': bc_icms, 'icms': icms,
            'ipi': ipi, 'bc_pis': bc_pis, 'pis': pis,
            'bc_cofins': bc_cofins, 'cofins': cofins
        })

    if not linhas_sistema:
        return "Erro: O script executou, mas não encontrou NENHUMA linha na folha de cálculo."

    df_sistema = pd.DataFrame(linhas_sistema)

    
    agg_funcs = {
        'ctb': 'first', 'v_contabil': 'sum', 'bc_icms': 'sum', 'icms': 'sum',
        'ipi': 'sum', 'bc_pis': 'sum', 'pis': 'sum', 'bc_cofins': 'sum', 'cofins': 'sum'
    }
    df_grouped = df_sistema.groupby(['nf', 'cfop', 'cst'], as_index=False).agg(agg_funcs)

    
    df_nf_totals = df_grouped.groupby('nf')[['v_contabil', 'icms', 'ipi', 'pis', 'cofins']].sum()
    df_nf_counts = df_grouped['nf'].value_counts()
    multiplos_nfs = df_nf_counts[df_nf_counts > 1].index.tolist()

    nfs_impressas = set() 

    for _, row in df_grouped.iterrows():
        nf_raw = row['nf']
        cfop = row['cfop']
        cst = row['cst']
        ctb = row['ctb']

        v_contabil = row['v_contabil']
        bc_icms = row['bc_icms']
        icms = row['icms']
        ipi = row['ipi']
        bc_pis = row['bc_pis']
        pis = row['pis']
        bc_cofins = row['bc_cofins']
        cofins = row['cofins']
        
        is_multiple = nf_raw in multiplos_nfs
        qtd_linhas = df_nf_counts.get(nf_raw, 1)

        calc_m_bc_pis_cofins = v_contabil - icms - ipi - bc_pis
        calc_n_dif_pis_cofins = bc_pis - bc_cofins
        calc_o_pis = (bc_pis * 0.0165) - pis
        calc_p_cofins = (bc_cofins * 0.076) - cofins

        pdf = dados_pdf.get(nf_raw, {'total':0, 'icms':0, 'ipi':0, 'pis':0, 'cofins':0})
        
        # O cruzamento com PDF usa a soma global da Nota no Sistema
        nf_total_contabil = df_nf_totals.loc[nf_raw, 'v_contabil']
        nf_total_icms = df_nf_totals.loc[nf_raw, 'icms']
        nf_total_ipi = df_nf_totals.loc[nf_raw, 'ipi']
        nf_total_pis = df_nf_totals.loc[nf_raw, 'pis']
        nf_total_cofins = df_nf_totals.loc[nf_raw, 'cofins']

        def get_status_msg(diff):
            return "✅ OK" if diff <= 0.05 else "❌ Div"

        if nf_raw in dados_pdf:
            dif_total  = abs(pdf['total'] - nf_total_contabil)
            dif_icms   = abs(pdf['icms'] - nf_total_icms)
            dif_ipi    = abs(pdf['ipi'] - nf_total_ipi)
            dif_pis    = abs(pdf['pis'] - nf_total_pis)
            dif_cofins = abs(pdf['cofins'] - nf_total_cofins)

            st_total = get_status_msg(dif_total)
            st_icms = get_status_msg(dif_icms)
            st_ipi = get_status_msg(dif_ipi)
            st_pis = get_status_msg(dif_pis)
            st_cofins = get_status_msg(dif_cofins)
            
            geral_ok = (dif_total <= 0.05 and dif_icms <= 0.05 and dif_ipi <= 0.05 and dif_pis <= 0.05 and dif_cofins <= 0.05)
            status_geral = "✅ OK" if geral_ok else "❌ Divergente"
            
            # --- Lógica de Exibição Visual Inteligente ---
            if is_multiple:
                if nf_raw not in nfs_impressas:
                    obs = f"✅ OK (Soma de {qtd_linhas} CFOPs bate c/ PDF)" if geral_ok else f"❌ Div (Soma de {qtd_linhas} CFOPs não bate)"
                    pdf_out_nf = nf_raw
                    pdf_out_tot = pdf['total']
                    pdf_out_icms = pdf['icms']
                    pdf_out_ipi = pdf['ipi']
                    pdf_out_pis = pdf['pis']
                    pdf_out_cofins = pdf['cofins']
                    nfs_impressas.add(nf_raw)
                else:
                    obs = "↪️ Pertence à NF acima"
                    st_total = st_icms = st_ipi = st_pis = st_cofins = "-"
                    pdf_out_nf = pdf_out_tot = pdf_out_icms = pdf_out_ipi = pdf_out_pis = pdf_out_cofins = "-"
            else:
                obs = "Valores alinhados." if geral_ok else "Verificar colunas com '❌ Div'."
                pdf_out_nf = nf_raw
                pdf_out_tot = pdf['total']
                pdf_out_icms = pdf['icms']
                pdf_out_ipi = pdf['ipi']
                pdf_out_pis = pdf['pis']
                pdf_out_cofins = pdf['cofins']
        else:
            st_total = st_icms = st_ipi = st_pis = st_cofins = "⚠️ N/A"
            status_geral = "⚠️ Sem PDF"
            obs = "Nota Fiscal não localizada no PDF."
            prioridade = 3
            pdf_out_nf = pdf_out_tot = pdf_out_icms = pdf_out_ipi = pdf_out_pis = pdf_out_cofins = "-"
            
        prioridade = 1 if status_geral == "✅ OK" else (2 if status_geral == "❌ Divergente" else 3)

        resultados.append({
            'Prioridade_Sort': prioridade,
            'Nota Fiscal': nf_raw,
            'CTB': ctb,
            'CFOP': cfop,
            'CST': cst,
            'Valor Contábil': v_contabil,
            'BC ICMS': bc_icms,
            'ICMS': icms,
            'IPI': ipi,
            'BC PIS': bc_pis,
            'PIS': pis,
            'BC COFINS': bc_cofins,
            'COFINS': cofins,
            'BC PIS E COFINS': calc_m_bc_pis_cofins,
            'DIF PIS E COFINS': calc_n_dif_pis_cofins,
            'PIS ': calc_o_pis,       
            'COFINS ': calc_p_cofins, 
            ' ': '',
            '  ': '',
            'NF (PDF)': pdf_out_nf,
            'Total (PDF)': pdf_out_tot,
            'ICMS (PDF)': pdf_out_icms,
            'IPI (PDF)': pdf_out_ipi,
            'PIS (PDF)': pdf_out_pis,
            'COFINS (PDF)': pdf_out_cofins,
            'Status Total': st_total,
            'Status ICMS': st_icms,
            'Status IPI': st_ipi,
            'Status PIS': st_pis,
            'Status COFINS': st_cofins,
            'Status Geral': status_geral,
            'Observações': obs
        })

    df_final = pd.DataFrame(resultados)
    df_final = df_final.sort_values(by=['Prioridade_Sort', 'Nota Fiscal'])
    df_final = df_final.drop(columns=['Prioridade_Sort'])

    try:
        with pd.ExcelWriter(caminho_saida, engine='openpyxl') as writer:
            df_final.to_excel(writer, index=False, sheet_name='Auditoria Fiscal')
            ws = writer.sheets['Auditoria Fiscal']
            
            azul_vmhub = PatternFill(start_color="326b9b", end_color="326b9b", fill_type="solid")
            verde_ok = PatternFill(start_color="C6EFCE", end_color="C6EFCE", fill_type="solid")
            vermelho_divergente = PatternFill(start_color="FFC7CE", end_color="FFC7CE", fill_type="solid")
            amarelo_alerta = PatternFill(start_color="FFF2CC", end_color="FFF2CC", fill_type="solid")
            cinza_separador = PatternFill(start_color="E7E6E6", end_color="E7E6E6", fill_type="solid")
            amarelo_nf_multipla = PatternFill(start_color="FFD966", end_color="FFD966", fill_type="solid")

            for cell in ws[1]:
                cell.font = Font(color="FFFFFF", bold=True)
                cell.fill = azul_vmhub
                cell.alignment = Alignment(horizontal="center")

            for row in ws.iter_rows(min_row=2):
                nf_cell = row[0]
                
                # Pintar a célula do número da Nota Fiscal a amarelo se a NF tiver múltiplos CFOPs
                if str(nf_cell.value) in multiplos_nfs:
                    nf_cell.fill = amarelo_nf_multipla

                for cell in row:
                    val_str = str(cell.value)
                    
                    if "✅" in val_str:
                        cell.fill = verde_ok
                    elif "❌" in val_str:
                        cell.fill = vermelho_divergente
                    elif "⚠️" in val_str:
                        cell.fill = amarelo_alerta
                        
                    if cell.column == 18 or cell.column == 19:
                        cell.fill = cinza_separador

                    # Formatar as colunas como valor se forem números (ignorando os traços "-")
                    if type(cell.value) in [int, float] and cell.column >= 5:
                        cell.number_format = '"R$ "#,##0.00_-'

            for col in ws.columns:
                ws.column_dimensions[col[0].column_letter].width = 15

            ws.auto_filter.ref = ws.dimensions

        return f"Auditoria VmHub concluída com sucesso!\nO ficheiro final foi gerado: {os.path.basename(caminho_saida)}"
    except Exception as e:
        return f"Erro ao gravar o ficheiro Excel: {e}"

if __name__ == "__main__":
    pass