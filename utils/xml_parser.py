import logging
import xml.etree.ElementTree as ET
import pandas as pd
from pathlib import Path
from typing import List, Any, Dict, Optional, Tuple

# Importa as constantes da pasta local
try:
    from .constants import MAPA_FINNFE
except ImportError:
    # Fallback caso o arquivo constants.py não exista
    MAPA_FINNFE = {'1': 'Normal', '2': 'Complementar', '3': 'Ajuste', '4': 'Devolução'}

# --- CONSTANTES DE NAMESPACE ---
NS_NFE = {'nfe': 'http://www.portalfiscal.inf.br/nfe'}
NS_CTE_URI = 'http://www.portalfiscal.inf.br/cte'
NS_CTE_FIND = f"{{{NS_CTE_URI}}}" # Formato {uri}Tag para buscas diretas no ElementTree
# --- FIM DAS CONSTANTES ---


def processar_pasta_xml(pasta_xmls: Path, view_context: Any = None) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """
    Lê arquivos XML e retorna três DataFrames: (df_nfe_totais, df_nfe_itens, df_cte_totais).
    Adaptação: 'window' foi substituído por 'view_context' (Interface Flet).
    """
    logging.info('Lendo arquivos XML (NF-e e CT-e)...')
    dados_totais: List[Dict[str, Any]] = []    # Para totais de NF-e
    dados_itens: List[Dict[str, Any]] = []      # Para itens de NF-e
    dados_cte_xml: List[Dict[str, Any]] = []    # Para totais de CT-e

    # --- HELPERS DE NF-e ---
    def get_text_nfe(element: Optional[ET.Element], path: str, default: str = '') -> str:
        if element is None: return default
        node = element.find(path, NS_NFE)
        return node.text.strip() if node is not None and node.text is not None else default 

    def get_float_nfe(element: Optional[ET.Element], path: str, default: float = 0.0) -> float:
        text_val = get_text_nfe(element, path, '') 
        if not text_val: return default
        try:
            return float(text_val.replace(',', '.')) 
        except (ValueError, TypeError):
            return default

    # --- HELPERS DE CT-e ---
    def get_text_cte(element: Optional[ET.Element], tag_name: str, default: str = '') -> str:
        """Busca uma tag filha usando o namespace de CTe."""
        if element is None: return default
        node = element.find(f"{NS_CTE_FIND}{tag_name}")
        return node.text.strip() if node is not None and node.text is not None else default 
    
    def get_float_cte(element: Optional[ET.Element], tag_name: str, default: float = 0.0) -> float:
        text_val = get_text_cte(element, tag_name, '') 
        if not text_val: return default
        try: return float(text_val.replace(',', '.')) 
        except (ValueError, TypeError): return default
    # --- FIM DOS HELPERS ---

    try:
        lista_arquivos_xml = list(pasta_xmls.glob('*.xml')) + list(pasta_xmls.glob('*.XML'))
    except FileNotFoundError: raise Exception(f"A pasta de XMLs não foi encontrada: {pasta_xmls}")
    
    total_files = len(lista_arquivos_xml)
    logging.info(f"Encontrados {total_files} arquivos .xml/.XML para processar.")
    
    # Atualiza Progresso Inicial (Flet usa 0.0 a 1.0)
    if view_context and hasattr(view_context, 'progress_bar'):
        view_context.progress_bar.value = 0
        view_context.progress_bar.update()

    chaves_processadas: set[str] = set()
    arquivos_com_erro = 0

    for i, arquivo in enumerate(lista_arquivos_xml):
        try:
            tree = ET.parse(str(arquivo))
            root = tree.getroot()
            
            # Tenta encontrar tags de NF-e e CT-e
            inf_nfe = root.find('.//nfe:infNFe', NS_NFE)
            
            # --- LÓGICA DE BUSCA DO CT-e ---
            cte_element = root.find(f"{NS_CTE_FIND}CTe")
            if cte_element is None and root.tag == f"{NS_CTE_FIND}CTe":
                cte_element = root

            if cte_element is not None:
                inf_cte = cte_element.find(f"{NS_CTE_FIND}infCte")
            else:
                inf_cte = root.find(f".//{NS_CTE_FIND}infCte")
            # --- FIM DA BUSCA CT-e ---

            # ==========================================
            # NOVO: VERIFICA SE É XML DE EVENTO (CANCELAMENTO)
            # ==========================================
            tag_name = root.tag.split('}')[-1] if '}' in root.tag else root.tag
            if tag_name in ['procEventoNFe', 'evento', 'procEventoCTe']:
                tp_evento = ''
                ch_cancelada = ''
                cnpj_evento = ''
                
                # Procura as tags ignorando o namespace para não ter erro de versão
                for elem in root.iter():
                    tag_clean = elem.tag.split('}')[-1]
                    if tag_clean == 'tpEvento': tp_evento = elem.text
                    elif tag_clean in ['chNFe', 'chCTe']: ch_cancelada = elem.text
                    elif tag_clean == 'CNPJ' and not cnpj_evento: cnpj_evento = elem.text
                
                # 110111 = Evento de Cancelamento SEFAZ
                if tp_evento == '110111' and ch_cancelada and len(ch_cancelada) == 44:
                    encontrou = False
                    # Tenta atualizar se o XML normal já foi lido antes
                    for r in dados_totais:
                        if r['CHV_NFE'] == ch_cancelada:
                            r['TIPO_NOTA'] = 'Cancelada'
                            encontrou = True
                            break
                    for r in dados_cte_xml:
                        if r.get('CHV_CTE') == ch_cancelada:
                            r['TIPO_NOTA'] = 'Cancelada'
                            encontrou = True
                            break
                            
                    # Se o XML normal não existe, ele cria um registro para cruzar com o SPED
                    if not encontrou:
                        if 'CTe' in tag_name:
                            dados_cte_xml.append({
                                'CHV_CTE': ch_cancelada, 'NUM_CTE_XML': '', 'CNPJ_TRANSPORTADOR': cnpj_evento,
                                'IE_TRANSPORTADOR': '', 'UF_EMITENTE_CTE': '', 'REMETENTE_NOME': '',
                                'DESTINATARIO_NOME': '', 'TOMADOR_CNPJ': '', 'TOMADOR_NOME': '',
                                'MUN_ORIGEM': '', 'MUN_DESTINO': '', 'VL_TOTAL_CTE_XML': 0.0,
                                'VL_BC_ICMS_XML': 0.0, 'VL_ICMS_XML': 0.0, 'ALIQ_ICMS_XML': 0.0,
                                'CFOP_XML': '', 'CST_XML': '', 'ITEM_PREDOMINANTE': '',
                                'TIPO_NOTA': 'Cancelada', 'OBSERVACOES_XML': 'XML de Evento (Cancelamento)'
                            })
                        else:
                            dados_totais.append({
                                'CHV_NFE': ch_cancelada, 'NUM_NF': '', 'CNPJ_EMITENTE': cnpj_evento,
                                'CFOP_XML': '', 'CEST_XML': '', 'TIPO_NOTA': 'Cancelada',
                                'OBSERVACOES_XML': 'XML de Evento (Cancelamento)',
                                'VL_DOC_XML': 0.0, 'ICMS_XML': 0.0, 'ICMS_ST_XML': 0.0,
                                'IPI_XML': 0.0, 'IPI_DEVOL_XML': 0.0, 'FCP_ST_XML': 0.0,
                                'ICMS_SN_XML': 0.0, 'ICMS_MONO_XML': 0.0
                            })
                        chaves_processadas.add(ch_cancelada)
                continue

            if inf_nfe is not None:
                chave_nfe = inf_nfe.attrib.get('Id', '').replace('NFe', '')
                if not chave_nfe or len(chave_nfe) != 44:
                    arquivos_com_erro += 1
                    continue

                if chave_nfe in chaves_processadas:
                    if view_context and hasattr(view_context, 'progress_bar'):
                        view_context.progress_bar.value = (i + 1) / total_files
                        view_context.progress_bar.update()
                    continue
                chaves_processadas.add(chave_nfe)
                
                ide = inf_nfe.find('nfe:ide', NS_NFE)
                emit = inf_nfe.find('nfe:emit', NS_NFE)
                dest = inf_nfe.find('nfe:dest', NS_NFE)
                
                inf_adic = inf_nfe.find('nfe:infAdic', NS_NFE)
                observacoes_xml = get_text_nfe(inf_adic, 'nfe:infCpl', default='')
                inf_adic_fisco = get_text_nfe(inf_adic, 'nfe:infAdicFisco', default='')
                if inf_adic_fisco:
                    observacoes_xml = f"{observacoes_xml} | {inf_adic_fisco}".strip(" |")
                
                numero_nf = get_text_nfe(ide, 'nfe:nNF')
                fin_nfe_code = get_text_nfe(ide, 'nfe:finNFe', default='1')
                tipo_nota_texto = MAPA_FINNFE.get(fin_nfe_code, 'Desconhecido') 
                
                # IDENTIFICAR NOTA CANCELADA PELO NOME DO ARQUIVO
                nome_arquivo_min = arquivo.name.lower()
                if "(can)" in nome_arquivo_min or "cancelada" in nome_arquivo_min:
                    tipo_nota_texto = "Cancelada"
                
                # IDENTIFICAR NOTA CANCELADA PELAS TAGS DO XML
                prot_nfe = root.find('.//nfe:protNFe', NS_NFE)
                if prot_nfe is not None:
                    c_stat = get_text_nfe(prot_nfe, 'nfe:infProt/nfe:cStat')
                    if c_stat in ['101', '151', '155']:
                        tipo_nota_texto = "Cancelada"
                
                cnpj_emitente = get_text_nfe(emit, 'nfe:CNPJ', default=get_text_nfe(emit, 'nfe:CPF'))
                cnpj_dest = get_text_nfe(dest, 'nfe:CNPJ')
                cpf_dest = get_text_nfe(dest, 'nfe:CPF')
                
                tipo_dest = 'PJ' if (cnpj_dest and len(cnpj_dest) >= 14) else ('PF' if cpf_dest else 'OUTRO')
                
                icms_tot_element = root.find('.//nfe:ICMSTot', NS_NFE)
                dados_impostos: Dict[str, float] = {
                    'VL_DOC_XML': round(get_float_nfe(icms_tot_element, 'nfe:vNF'), 2),
                    'ICMS_XML': round(get_float_nfe(icms_tot_element, 'nfe:vICMS'), 2),
                    'ICMS_ST_XML': round(get_float_nfe(icms_tot_element, 'nfe:vST'), 2),
                    'IPI_XML': round(get_float_nfe(icms_tot_element, 'nfe:vIPI'), 2),
                    'IPI_DEVOL_XML': round(get_float_nfe(icms_tot_element, 'nfe:vIPIDevol'), 2),
                    'FCP_ST_XML': round(get_float_nfe(icms_tot_element, 'nfe:vFCPST'), 2),
                    'ICMS_SN_XML': 0.0, 'ICMS_MONO_XML': 0.0
                }
                    
                cfops_set: set[str] = set()
                cest_set: set[str] = set()
                icms_sn_total_itens: float = 0.0
                icms_mono_total_itens: float = 0.0
                
                itens_list = root.findall('.//nfe:det', NS_NFE)

                for item in itens_list:
                    prod = item.find('nfe:prod', NS_NFE)
                    imposto = item.find('nfe:imposto', NS_NFE)
                    if prod is None or imposto is None: continue 

                    cfop_text = get_text_nfe(prod, 'nfe:CFOP'); cfops_set.add(cfop_text)
                    cest_code = get_text_nfe(prod, 'nfe:CEST'); cest_set.add(cest_code)
                    
                    cst_icms_xml = ''; vlr_bc_icms_xml = 0.0; p_icms_xml = 0.0
                    vlr_icms_sn_item = 0.0; vlr_icms_mono_item = 0.0
                    
                    icms_element = imposto.find('nfe:ICMS', NS_NFE)
                    if icms_element is not None:
                        icms_type_tag = next(iter(icms_element), None) 
                        if icms_type_tag is not None:
                            cst_icms_xml = get_text_nfe(icms_type_tag, 'nfe:CST', default=get_text_nfe(icms_type_tag, 'nfe:CSOSN'))
                            vlr_bc_icms_xml = get_float_nfe(icms_type_tag, 'nfe:vBC') 
                            p_icms_xml_raw = get_float_nfe(icms_type_tag, 'nfe:pICMS')
                            if p_icms_xml_raw > 0: p_icms_xml = round(p_icms_xml_raw / 100.0, 4)
                            vlr_icms_sn_item = get_float_nfe(icms_type_tag, 'nfe:vCredICMSSN')
                    
                    icms_sn_total_itens += vlr_icms_sn_item
                    
                    for tag_mono in ['vICMSMono', 'vICMSMonoOp', 'vICMSMonoDifer', 'vICMSMonoRet']:
                         vlr_icms_mono_item += get_float_nfe(imposto.find(f'.//nfe:{tag_mono}', NS_NFE), '.')
                    icms_mono_total_itens += vlr_icms_mono_item
                            
                    vlr_unit_base = get_float_nfe(prod, 'nfe:vUnCom'); quantidade = get_float_nfe(prod, 'nfe:qCom')
                    vlr_frete_item = get_float_nfe(prod, 'nfe:vFrete'); vlr_seguro_item = get_float_nfe(prod, 'nfe:vSeg')
                    vlr_desconto_item = get_float_nfe(prod, 'nfe:vDesc'); vlr_outras_desp = get_float_nfe(prod, 'nfe:vOutro')
                    
                    vlr_icms_item = get_float_nfe(imposto.find('.//nfe:vICMS', NS_NFE), '.')
                    vlr_icms_st_item = get_float_nfe(imposto.find('.//nfe:vICMSST', NS_NFE), '.')
                    vlr_fcp_st_item = get_float_nfe(imposto.find('.//nfe:vFCPST', NS_NFE), '.')
                    vlr_pis_item = get_float_nfe(imposto.find('.//nfe:vPIS', NS_NFE), '.')
                    vlr_cofins_item = get_float_nfe(imposto.find('.//nfe:vCOFINS', NS_NFE), '.')
                    
                    vlr_ipi_item = get_float_nfe(imposto.find('.//nfe:vIPI', NS_NFE), '.')
                    imposto_devol = item.find('nfe:impostoDevol', NS_NFE) 
                    if imposto_devol: vlr_ipi_item += get_float_nfe(imposto_devol, 'nfe:IPI/nfe:vIPIDevol')
                    
                    vlr_prod_base = get_float_nfe(prod, 'nfe:vProd')
                    vlr_prod_calculado = round(vlr_prod_base + vlr_ipi_item + vlr_icms_st_item + vlr_fcp_st_item + vlr_frete_item + vlr_seguro_item - vlr_desconto_item + vlr_outras_desp, 2)
                    
                    icms_a_deduzir = (round(vlr_icms_item, 2) + round(vlr_icms_sn_item, 2)) if vlr_icms_mono_item == 0.0 else 0.0
                    bc_pis_cofins_item = round(vlr_prod_calculado - icms_a_deduzir - round(vlr_icms_st_item, 2) - round(vlr_fcp_st_item, 2) - round(vlr_ipi_item, 2), 2)

                    item_data: Dict[str, Any] = {
                        'CHV_NFE': chave_nfe, 'NUM_NF': numero_nf, 'CNPJ_EMITENTE': cnpj_emitente, 'N_ITEM': item.attrib.get('nItem', ''), 
                        'TIPO_NOTA': tipo_nota_texto, 'TIPO_DESTINATARIO': tipo_dest,
                        'COD_PROD': get_text_nfe(prod, 'nfe:cProd'), 'DESC_PROD': get_text_nfe(prod, 'nfe:xProd'), 
                        'NCM': get_text_nfe(prod, 'nfe:NCM'), 'CEST': cest_code, 'cBenef': get_text_nfe(prod, 'nfe:cBenef'), 
                        'CFOP': cfop_text, 'QTD': quantidade, 'UNID': get_text_nfe(prod, 'nfe:uCom'), 
                        'VLR_UNIT': vlr_unit_base, 'VLR_PROD': vlr_prod_calculado, 'DESPESA_XML': round(vlr_outras_desp, 2),
                        'VLR_ICMS': round(vlr_icms_item, 2), 'VLR_ICMS_ST': round(vlr_icms_st_item, 2), 
                        'VLR_FCP_ST': round(vlr_fcp_st_item, 2), 'VLR_IPI': round(vlr_ipi_item, 2), 
                        'VLR_PIS': round(vlr_pis_item, 2), 'VLR_COFINS': round(vlr_cofins_item, 2), 
                        'VLR_ICMS_SN': round(vlr_icms_sn_item, 2), 'VLR_ICMS_MONO': round(vlr_icms_mono_item, 2), 
                        'BC_PIS_COFINS_CALC': max(bc_pis_cofins_item, 0.0), 'VLR_TOTAL_NF': dados_impostos['VL_DOC_XML'],
                        'CST_ICMS_XML': cst_icms_xml, 'VLR_BC_ICMS_XML': round(vlr_bc_icms_xml, 2), 'pICMS_XML': p_icms_xml
                    }
                    dados_itens.append(item_data)
                    
                dados_impostos['ICMS_SN_XML'] = round(icms_sn_total_itens, 2)
                dados_impostos['ICMS_MONO_XML'] = round(icms_mono_total_itens, 2)

                linha_completa: Dict[str, Any] = {
                    'CHV_NFE': chave_nfe, 'NUM_NF': numero_nf, 'CNPJ_EMITENTE': cnpj_emitente,
                    'CFOP_XML': '/'.join(sorted(list(filter(None, cfops_set)))) if cfops_set else '',
                    'CEST_XML': '/'.join(sorted(list(filter(None, cest_set)))) if cest_set else '',
                    'TIPO_NOTA': tipo_nota_texto,
                    'OBSERVACOES_XML': observacoes_xml 
                }
                linha_completa.update(dados_impostos)
                dados_totais.append(linha_completa)
            

            elif inf_cte is not None:
                try:
                    chave_cte = inf_cte.attrib.get('Id', '').replace('CTe', '')
                    if not chave_cte or len(chave_cte) != 44:
                        arquivos_com_erro += 1
                        continue
                    
                    if chave_cte in chaves_processadas:
                        if view_context and hasattr(view_context, 'progress_bar'):
                            view_context.progress_bar.value = (i + 1) / total_files
                            view_context.progress_bar.update()
                        continue
                    chaves_processadas.add(chave_cte)

                    ide = inf_cte.find(f"{NS_CTE_FIND}ide")
                    emi = inf_cte.find(f"{NS_CTE_FIND}emit")
                    rem = inf_cte.find(f"{NS_CTE_FIND}rem")
                    dest = inf_cte.find(f"{NS_CTE_FIND}dest")
                    receb = inf_cte.find(f"{NS_CTE_FIND}receb")
                    exped = inf_cte.find(f"{NS_CTE_FIND}exped")
                    
                    vPrest = inf_cte.find(f"{NS_CTE_FIND}vPrest")
                    imp = inf_cte.find(f"{NS_CTE_FIND}imp")
                    
                    icms_element = imp.find(f"{NS_CTE_FIND}ICMS") if imp is not None else None
                    icms_type_tag = next(iter(icms_element), None) if icms_element is not None else None

                    compl = inf_cte.find(f"{NS_CTE_FIND}compl")
                    observacoes_cte = get_text_cte(compl, 'xObs') if compl is not None else ''

                    num_cte_xml = get_text_cte(ide, 'nCT') 
                    cfop_xml = get_text_cte(ide, 'CFOP')
                    
                    cnpj_emi_cte = get_text_cte(emi, 'CNPJ')
                    ie_emi_cte = get_text_cte(emi, 'IE')
                    uf_emi_cte = get_text_cte(emi.find(f"{NS_CTE_FIND}enderEmi"), 'UF') if emi.find(f"{NS_CTE_FIND}enderEmi") is not None else ''

                    def get_party_data(node):
                        if node is None: return '', ''
                        return (get_text_cte(node, 'CNPJ') or get_text_cte(node, 'CPF')), get_text_cte(node, 'xNome')

                    cnpj_rem, nome_rem = get_party_data(rem)
                    cnpj_dest, nome_dest = get_party_data(dest)
                    cnpj_receb, nome_receb = get_party_data(receb)
                    cnpj_exped, nome_exped = get_party_data(exped)

                    toma3 = ide.find(f"{NS_CTE_FIND}toma3")
                    toma4 = ide.find(f"{NS_CTE_FIND}toma4")
                    
                    tomador_indicador = ''
                    tomador_cnpj = ''
                    tomador_nome = ''

                    if toma3 is not None:
                        tomador_indicador = get_text_cte(toma3, 'toma')
                    elif toma4 is not None:
                        tomador_indicador = get_text_cte(toma4, 'toma')
                        
                    if tomador_indicador == '0': # Remetente
                        tomador_cnpj = cnpj_rem
                        tomador_nome = nome_rem
                    elif tomador_indicador == '1': # Expedidor
                        tomador_cnpj = cnpj_exped
                        tomador_nome = nome_exped
                    elif tomador_indicador == '2': # Recebedor
                        tomador_cnpj = cnpj_receb
                        tomador_nome = nome_receb
                    elif tomador_indicador == '3': # Destinatário
                        tomador_cnpj = cnpj_dest
                        tomador_nome = nome_dest
                    elif tomador_indicador == '4': # Outros
                        if toma4 is not None:
                             tomador_cnpj = get_text_cte(toma4, 'CNPJ') or get_text_cte(toma4, 'CPF')
                             tomador_nome = get_text_cte(toma4, 'xNome')

                    item_predominante = ''
                    inf_norm = inf_cte.find(f"{NS_CTE_FIND}infCTeNorm")
                    if inf_norm is not None:
                        inf_carga = inf_norm.find(f"{NS_CTE_FIND}infCarga")
                        if inf_carga is not None:
                            item_predominante = get_text_cte(inf_carga, 'proPred')

                    if not item_predominante:
                         if compl is not None and compl.find(f"{NS_CTE_FIND}ObsCont/infCont") is not None:
                             item_predominante = get_text_cte(compl.find(f"{NS_CTE_FIND}ObsCont/infCont"), 'xCampo')
                    
                    vlr_total_cte = get_float_cte(vPrest, 'vTPrest')
                    vlr_bc_xml = get_float_cte(icms_type_tag, 'vBC')
                    vlr_icms_xml = get_float_cte(icms_type_tag, 'vICMS')
                    aliq_icms_xml = get_float_cte(icms_type_tag, 'pICMS')
                    cst_cte = get_text_cte(icms_type_tag, 'CST')
                    
                    mun_origem = get_text_cte(ide, 'xMunIni')
                    mun_destino = get_text_cte(ide, 'xMunFim')

                    # VERIFICAR SE O CT-E É CANCELADO
                    tipo_cte_texto = "Normal"
                    if "(can)" in arquivo.name.lower() or "cancelada" in arquivo.name.lower():
                        tipo_cte_texto = "Cancelada"
                        
                    prot_cte = inf_cte.find(f"../{NS_CTE_FIND}protCTe")
                    if prot_cte is not None:
                        c_stat = get_text_cte(prot_cte, 'infProt/cStat')
                        if c_stat in ['101', '151', '155']:
                            tipo_cte_texto = "Cancelada"

                    dados_cte_xml.append({
                        'CHV_CTE': chave_cte,
                        'NUM_CTE_XML': num_cte_xml,
                        'CNPJ_TRANSPORTADOR': cnpj_emi_cte,
                        'IE_TRANSPORTADOR': ie_emi_cte,
                        'UF_EMITENTE_CTE': uf_emi_cte,
                        'REMETENTE_NOME': nome_rem,
                        'DESTINATARIO_NOME': nome_dest,
                        'TOMADOR_CNPJ': tomador_cnpj,
                        'TOMADOR_NOME': tomador_nome,
                        'MUN_ORIGEM': mun_origem,
                        'MUN_DESTINO': mun_destino,
                        'VL_TOTAL_CTE_XML': round(vlr_total_cte, 2),
                        'VL_BC_ICMS_XML': round(vlr_bc_xml, 2),
                        'VL_ICMS_XML': round(vlr_icms_xml, 2),
                        'ALIQ_ICMS_XML': round(aliq_icms_xml, 2),
                        'CFOP_XML': cfop_xml,
                        'CST_XML': cst_cte,
                        'ITEM_PREDOMINANTE': item_predominante,
                        'TIPO_NOTA': tipo_cte_texto, 
                        'OBSERVACOES_XML': observacoes_cte 
                    })

                except Exception as e_cte:
                    logging.warning(f"Erro ao processar dados do CT-e {arquivo.name}: {e_cte}")
                    arquivos_com_erro += 1
                    continue
            
            else:
                continue
            
        except ET.ParseError: 
            logging.error(f"Erro de Parse no XML: {arquivo.name}")
            arquivos_com_erro += 1
            continue
        except Exception as e: 
            logging.error(f"Erro inesperado ao processar o XML {arquivo.name}: {e}")
            arquivos_com_erro += 1
            continue
        
        if view_context and hasattr(view_context, 'progress_bar'):
            view_context.progress_bar.value = (i + 1) / total_files
            view_context.progress_bar.update()

    if not dados_totais and not dados_cte_xml: 
        logging.warning("Nenhum XML de NF-e ou CT-e válido foi processado.")
    
    if arquivos_com_erro > 0:
        logging.warning(f"{arquivos_com_erro} de {total_files} arquivos XML não puderam ser processados.")

    logging.info("Processamento de XMLs (NF-e e CT-e) concluído.")
    df_totais = pd.DataFrame(dados_totais)
    df_itens = pd.DataFrame(dados_itens) 
    df_cte_xml = pd.DataFrame(dados_cte_xml)

    if not df_totais.empty: df_totais.drop_duplicates(subset=['CHV_NFE'], keep='first', inplace=True)
    if not df_itens.empty: df_itens.drop_duplicates(subset=['CHV_NFE', 'N_ITEM'], keep='first', inplace=True)
    if not df_cte_xml.empty: df_cte_xml.drop_duplicates(subset=['CHV_CTE'], keep='first', inplace=True)
    
    return df_totais, df_itens, df_cte_xml