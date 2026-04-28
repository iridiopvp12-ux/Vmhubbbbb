import pandas as pd
import os

def process_sped_file(filepath):
    """
    Lê um arquivo SPED (TXT) e agrega dados por Bloco, Nota, CFOP e CST.
    Suporta Blocos C, D e A.
    NOVO: Captura as observações manuais (0460 e C110) para a IA auditar intenções (ex: Uso e Consumo).
    Retorna um DataFrame pronto para o relatório.
    """
    
    data_map = {}
    
    # --- NOVOS DICIONÁRIOS PARA A IA ---
    obs_dict = {}  # Guarda a tabela de observações (Registro 0460)
    doc_obs = {}   # Guarda os textos atrelados a cada número de nota (Registro C110)
        
    current_num_doc = "-"

    try:
        with open(filepath, 'r', encoding='latin-1') as f:
            for line in f:
                if not line.startswith('|'):
                    continue

                parts = line.split('|')
                if len(parts) < 2:
                    continue

                reg_type = parts[1]

                # ==========================================================
                # NOVO: CAPTURA DO DICIONÁRIO DE OBSERVAÇÕES (0460)
                # ==========================================================
                if reg_type == '0460':
                    if len(parts) > 3:
                        cod_obs = parts[2].strip()
                        txt_obs = parts[3].strip()
                        obs_dict[cod_obs] = txt_obs
                    continue

                # ==========================================================
                # CABEÇALHOS DE NOTA (Atualiza o número do documento atual)
                # ==========================================================
                if reg_type in ('C100', 'A100', 'D100', 'D500'):
                    if len(parts) > 8:
                        current_num_doc = parts[8].strip()
                    else:
                        current_num_doc = "-"

                # ==========================================================
                # NOVO: CAPTURA DA OBSERVAÇÃO NA NOTA (C110)
                # ==========================================================
                elif reg_type == 'C110':
                    if len(parts) > 3 and current_num_doc != "-":
                        cod_obs_c110 = parts[2].strip()
                        txt_compl_c110 = parts[3].strip()
                        
                        # Junta o texto padrão do 0460 com o complemento digitado no C110
                        texto_base = obs_dict.get(cod_obs_c110, "")
                        texto_final = f"{texto_base} {txt_compl_c110}".strip()
                        
                        if texto_final:
                            if current_num_doc not in doc_obs:
                                doc_obs[current_num_doc] = set() # Set para evitar textos duplicados na mesma nota
                            doc_obs[current_num_doc].add(texto_final)

                # ==========================================================
                # BLOCO C: C170 (Itens de Documento)
                # ==========================================================
                elif reg_type == 'C170':
                    if len(parts) < 32: continue
                    
                    # Campos Base
                    vl_item = _to_float(parts[7])
                    cfop = parts[11]
                    vl_icms = _to_float(parts[15])
                    
                    # Captura do ICMS ST (Campo 18)
                    vl_icms_st = _to_float(parts[18])
                    
                    vl_ipi = _to_float(parts[24])

                    # PIS
                    cst_pis = parts[25]
                    vl_bc_pis = _to_float(parts[26])
                    aliq_pis = _to_float(parts[27])
                    vl_pis = _to_float(parts[30])

                    # COFINS
                    cst_cofins = parts[31]
                    vl_bc_cofins = _to_float(parts[32])
                    aliq_cofins = _to_float(parts[33])
                    vl_cofins = _to_float(parts[36])

                    _add_to_map(data_map, 'C', current_num_doc, cfop, cst_pis, aliq_pis, cst_cofins, aliq_cofins,
                                vl_item, vl_icms, vl_icms_st, vl_ipi,
                                vl_bc_pis, vl_pis, vl_bc_cofins, vl_cofins)

                # ==========================================================
                # BLOCO A: A170 (Itens de Documento - Serviços)
                # ==========================================================
                elif reg_type == 'A170':
                    if len(parts) < 15: continue

                    vl_item = _to_float(parts[5])
                    cfop = "SERV"
                    
                    vl_icms = 0.0
                    vl_icms_st = 0.0
                    vl_ipi = 0.0

                    cst_pis = parts[7]
                    vl_bc_pis = _to_float(parts[8])
                    aliq_pis = _to_float(parts[9])
                    vl_pis = _to_float(parts[10])

                    cst_cofins = parts[11]
                    vl_bc_cofins = _to_float(parts[12])
                    aliq_cofins = _to_float(parts[13])
                    vl_cofins = _to_float(parts[14])

                    _add_to_map(data_map, 'A', current_num_doc, cfop, cst_pis, aliq_pis, cst_cofins, aliq_cofins,
                                vl_item, vl_icms, vl_icms_st, vl_ipi,
                                vl_bc_pis, vl_pis, vl_bc_cofins, vl_cofins)

                # ==========================================================
                # BLOCO D
                # ==========================================================
                elif reg_type in ('D101', 'D501'):
                    if len(parts) < 8: continue
                    
                    vl_item = _to_float(parts[3])
                    cfop = "TRANSP" if reg_type == 'D101' else "TELECOM"
                    
                    cst_pis = parts[4]
                    vl_bc_pis = _to_float(parts[5])
                    aliq_pis = _to_float(parts[6])
                    vl_pis = _to_float(parts[7])
                    
                    _add_to_map(data_map, 'D', current_num_doc, cfop, cst_pis, aliq_pis, None, 0.0,
                                vl_item, 0.0, 0.0, 0.0,
                                vl_bc_pis, vl_pis, 0.0, 0.0)

                elif reg_type in ('D105', 'D505'):
                    if len(parts) < 8: continue
                    
                    vl_item = _to_float(parts[3])
                    cfop = "TRANSP" if reg_type == 'D105' else "TELECOM"
                    
                    cst_cofins = parts[4]
                    vl_bc_cofins = _to_float(parts[5])
                    aliq_cofins = _to_float(parts[6])
                    vl_cofins = _to_float(parts[7])
                    
                    _add_to_map(data_map, 'D', current_num_doc, cfop, None, 0.0, cst_cofins, aliq_cofins,
                                vl_item, 0.0, 0.0, 0.0,
                                0.0, 0.0, vl_bc_cofins, vl_cofins)

    except Exception as e:
        print(f"Error processing file: {e}")
        return None

    # Convert to DataFrame
    rows = []
    for key, values in data_map.items():
        # Desempacota a chave
        bloco, num_doc, cfop, cst_pis, aliq_pis, cst_cofins, aliq_cofins = key
        
        # NOVO: Busca se há alguma observação atrelada a este número de nota
        obs_sped = " | ".join(doc_obs.get(num_doc, []))
        
        row = {
            'Bloco': bloco,
            'Num_Doc': num_doc,
            'CFOP': cfop,
            'Valor_Item': values['Valor_Item'],
            'Valor_ICMS': values['Valor_ICMS'],
            'Valor_ICMS_ST': values['Valor_ICMS_ST'],
            'Valor_IPI': values['Valor_IPI'],
            'CST_PIS': cst_pis if cst_pis else '-',
            'Base_PIS': values['Base_PIS'],
            'Aliq_PIS': aliq_pis,
            'Valor_PIS': values['Valor_PIS'],
            'CST_COFINS': cst_cofins if cst_cofins else '-',
            'Base_COFINS': values['Base_COFINS'],
            'Aliq_COFINS': aliq_cofins,
            'Valor_COFINS': values['Valor_COFINS'],
            'OBSERVACOES_SPED': obs_sped  # <--- NOVA COLUNA PARA A IA
        }
        rows.append(row)

    df = pd.DataFrame(rows)
    return df

def _add_to_map(data_map, bloco, num_doc, cfop, cst_pis, aliq_pis, cst_cofins, aliq_cofins,
                vl_item, vl_icms, vl_icms_st, vl_ipi,
                vl_bc_pis, vl_pis, vl_bc_cofins, vl_cofins):
    
    # Adicionamos num_doc à chave única
    key = (bloco, num_doc, cfop, cst_pis, aliq_pis, cst_cofins, aliq_cofins)

    if key not in data_map:
        data_map[key] = {
            'Valor_Item': 0.0, 'Valor_ICMS': 0.0, 'Valor_ICMS_ST': 0.0, 'Valor_IPI': 0.0,
            'Base_PIS': 0.0, 'Valor_PIS': 0.0,
            'Base_COFINS': 0.0, 'Valor_COFINS': 0.0
        }

    data_map[key]['Valor_Item'] += vl_item
    data_map[key]['Valor_ICMS'] += vl_icms
    data_map[key]['Valor_ICMS_ST'] += vl_icms_st
    data_map[key]['Valor_IPI'] += vl_ipi
    data_map[key]['Base_PIS'] += vl_bc_pis
    data_map[key]['Valor_PIS'] += vl_pis
    data_map[key]['Base_COFINS'] += vl_bc_cofins
    data_map[key]['Valor_COFINS'] += vl_cofins

def _to_float(val_str):
    if not val_str:
        return 0.0
    try:
        return float(val_str.replace(',', '.'))
    except ValueError:
        return 0.0