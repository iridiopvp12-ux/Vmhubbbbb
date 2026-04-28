import logging
import os
import xml.etree.ElementTree as ET
from pathlib import Path

def extrair_chaves_sped_rapido(caminho_sped: str) -> set:
    """
    Varre o ficheiro SPED linha a linha de forma ultra-rápida.
    Captura apenas as chaves de acesso (44 dígitos) dos blocos C100 (NF-e) e D100 (CT-e).
    Possui sistema de dupla tentativa de codificação (latin-1 e utf-8) para evitar erros de leitura.
    """
    chaves_sped = set()
    if not caminho_sped or not os.path.exists(caminho_sped):
        return chaves_sped

    # Tentar abrir com diferentes encodings para evitar erro de decodificação no SPED
    encodings = ['latin-1', 'utf-8']
    for enc in encodings:
        try:
            with open(caminho_sped, 'r', encoding=enc, errors='ignore') as f:
                for linha in f:
                    if linha.startswith('|C100|') or linha.startswith('|D100|'):
                        campos = linha.split('|')
                        if len(campos) > 9:
                            chave = campos[9].strip()
                            if len(chave) == 44 and chave.isdigit():
                                chaves_sped.add(chave)
            break # Se funcionou sem erros críticos, sai do loop
        except Exception as e:
            logging.warning(f"Aviso ao ler SPED com {enc}: {e}")
            
    return chaves_sped

def extrair_chaves_xml_rapido(pasta_xml: str) -> set:
    """
    Varre a pasta de XMLs de forma rápida.
    Blindado contra ficheiros vazios (0 kb) ou corrompidos para não travar o sistema.
    """
    chaves_xml = set()
    if not pasta_xml or not os.path.exists(pasta_xml):
        return chaves_xml

    pasta = Path(pasta_xml)
    try:
        lista_arquivos = list(pasta.glob('*.xml')) + list(pasta.glob('*.XML'))
    except Exception as e:
        logging.error(f"Erro crítico ao listar pasta XML: {e}")
        return chaves_xml

    for arquivo in lista_arquivos:
        try:
            nome_base = arquivo.stem
            numeros = ''.join(filter(str.isdigit, nome_base))
            
            # 1. Tenta extrair a chave pelo nome do ficheiro (Mais rápido)
            if len(numeros) == 44:
                chaves_xml.add(numeros)
                continue
                
            if len(numeros) > 44:
                encontrou = False
                for i in range(len(numeros) - 43):
                    possivel_chave = numeros[i:i+44]
                    if len(possivel_chave) == 44:
                        chaves_xml.add(possivel_chave)
                        encontrou = True
                        break
                if encontrou: continue

            # 2. Fallback: Se o nome não ajudar, abre o XML 
            # (Apenas se o ficheiro não estiver vazio, para não causar crash na biblioteca ElementTree)
            if os.path.getsize(arquivo) > 0: 
                tree = ET.parse(arquivo)
                root = tree.getroot()
                ns_nfe = {'nfe': 'http://www.portalfiscal.inf.br/nfe'}
                ns_cte = {'cte': 'http://www.portalfiscal.inf.br/cte'}
                
                inf_nfe = root.find('.//nfe:infNFe', ns_nfe)
                if inf_nfe is not None:
                    chave = inf_nfe.attrib.get('Id', '').replace('NFe', '')
                    if len(chave) == 44: chaves_xml.add(chave); continue
                        
                inf_cte = root.find('.//cte:infCte', ns_cte)
                if inf_cte is not None:
                    chave = inf_cte.attrib.get('Id', '').replace('CTe', '')
                    if len(chave) == 44: chaves_xml.add(chave)
                    
        except Exception as e:
            # ESCUDO ANTI-CRASH: Se o XML estiver corrompido, apenas regista o erro no log e passa ao próximo ficheiro
            logging.debug(f"Ficheiro ignorado na pré-análise ({arquivo.name}): {e}")

    return chaves_xml

def fazer_pre_analise(pasta_xml: str, arquivo_sped: str):
    """
    Função principal chamada pela Interface (View).
    Retorna dois conjuntos: chaves_encontradas e chaves_faltantes.
    """
    logging.info("Iniciando varredura rápida de Pré-Análise...")
    
    chaves_sped = extrair_chaves_sped_rapido(arquivo_sped)
    chaves_xml = extrair_chaves_xml_rapido(pasta_xml)
    
    chaves_encontradas = chaves_sped.intersection(chaves_xml)
    chaves_faltantes = chaves_sped - chaves_xml
    
    logging.info(f"Pré-Análise Concluída. SPED: {len(chaves_sped)} | XMLs Lidos: {len(chaves_xml)} | Faltantes: {len(chaves_faltantes)}")
    
    return sorted(list(chaves_encontradas)), sorted(list(chaves_faltantes))