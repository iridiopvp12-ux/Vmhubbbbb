import os
import sqlite3
import pandas as pd
import re
import json
import glob
import time
from datetime import datetime
from src.utils.database import DB_NAME 

from src.utils.sped_filter_logic import SpedFilterLogic
from src.utils.keys_extractor_logic import KeysExtractorLogic
from src.utils.sieg_manager import SiegManager
from src.utils.sped_parser import process_sped_file

try:
    from src.utils.cnpj_manager import GestorDadosCNPJ
    CNPJ_AVAILABLE = True
except ImportError:
    CNPJ_AVAILABLE = False
    print("AVISO: src/utils/cnpj_manager.py não encontrado. Ferramentas de CNPJ desativadas.")

try:
    from src.utils.report_generator import generate_fiscal_report, generate_generic_report
except ImportError:
    from src.utils.report_generator import generate_fiscal_report
    generate_generic_report = None

from src.utils.legal_database import add_company, get_all_companies, update_doc_status, delete_company, init_legal_db
from src.utils.conciliacao_logic import ConciliacaoLogic


class SuperTools:
    """
    O 'Canivete Suíço' da IA.
    Centraliza o acesso ao Banco, Sistema de Arquivos, API Sieg e Processamento Fiscal.
    """
        
    _cnpj_manager = GestorDadosCNPJ(dias_validade=30) if CNPJ_AVAILABLE else None

    @staticmethod
    def _flatten_json(y):
        """Transforma JSON complexo em dicionário plano."""
        out = {}
        def flatten(x, name=''):
            if type(x) is dict:
                for a in x:
                    flatten(x[a], name + a + '_')
            elif type(x) is list:
                i = 0
                for a in x:
                    if i < 10: 
                        flatten(a, name + str(i) + '_')
                    i += 1
            else:
                if x is not None and str(x).strip() != "":
                    clean_key = name[:-1].upper().replace('.', '_')
                    out[clean_key] = x
        flatten(y)
        return out

    # ==========================================
    # FERRAMENTAS DE CNPJ (INDIVIDUAL E EM LOTE)
    # ==========================================

    @staticmethod
    def consultar_dados_cnpj(cnpj: str):
        """Busca dados de uma empresa individual e retorna texto resumido."""
        if not SuperTools._cnpj_manager: return "Erro: Módulo CNPJ Manager não instalado."
        try:
            cnpj_limpo = re.sub(r'\D', '', str(cnpj))
            if not cnpj_limpo: return "CNPJ inválido."

            res = SuperTools._cnpj_manager.consultar(cnpj_limpo)
            if "erro" in res: return f"Erro na consulta: {res['erro']}"
            
            return (
                f"DADOS DA EMPRESA:\n"
                f"Razão: {res.get('razao_social')}\n"
                f"CNPJ: {res.get('cnpj')}\n"
                f"Situação: {res.get('situacao_cadastral')}\n"
                f"Simples Nacional: {res.get('simples', {}).get('optante', 'Não informado')}"
            )
        except Exception as e:
            return f"Erro ao consultar CNPJ: {str(e)}"

    @staticmethod
    def gerar_planilha_dinamica(lista_cnpjs: list[str], colunas_desejadas: list[str] = None, filtro_cnae: str = None, apenas_simples: bool = False):
        """
        [NOVO] Gera uma planilha única consolidada com ABSOLUTAMENTE TODOS os dados da API (Modo Dossiê Completo em Lote).
        """
        if not SuperTools._cnpj_manager: return "Erro: Módulo CNPJ Manager não instalado."
        
        empresas_processadas = []

        for cnpj in lista_cnpjs:
            cnpj_limpo = re.sub(r'\D', '', str(cnpj))
            if not cnpj_limpo: continue

            dados = SuperTools._cnpj_manager.consultar(cnpj_limpo)
            if "erro" in dados:
                continue

            # 1. A MÁGICA ACONTECE AQUI: Transforma o JSON de 10 níveis em mais de 100 colunas diretas!
            dados_planos = SuperTools._flatten_json(dados)

            # Extração manual apenas para garantir que os filtros funcionem
            cnae_api = dados.get('estabelecimento', {}).get('atividade_principal', {}).get('id', '')
            simples_obj = dados.get('simples', {})
            optante_simples_raw = simples_obj.get('optante') if simples_obj else False
            optante_simples = "Sim" if optante_simples_raw in [True, "Sim", "true", "S"] else "Não"

            # 2. Aplicação dos Filtros
            if filtro_cnae:
                cnae_limpo = re.sub(r'\D', '', str(filtro_cnae))
                cnae_api_limpo = re.sub(r'\D', '', str(cnae_api))
                if cnae_limpo not in cnae_api_limpo:
                    continue 

            if apenas_simples and optante_simples != "Sim":
                continue 

            # 3. Monta a linha final: Começamos com as essenciais e colamos o resto
            linha_completa = {
                "CNPJ": dados.get('cnpj', cnpj_limpo),
                "Razão Social": dados.get('razao_social', ''),
                "Nome Fantasia": dados.get('estabelecimento', {}).get('nome_fantasia', ''),
                "Optante Simples": optante_simples,
                "CNAE Principal": cnae_api,
            }
            
            # Adiciona TODAS as dezenas/centenas de informações da API na mesma linha!
            linha_completa.update(dados_planos)

            # 4. Lógica de Colunas
            linha_filtrada = {}
            # Se a IA/Usuário não pediu colunas específicas, mandamos O DOSSIÊ COMPLETO DE TUDO
            if not colunas_desejadas or len(colunas_desejadas) == 0:
                linha_filtrada = linha_completa 
            else:
                # Se a IA pediu colunas específicas, filtra só elas
                for col in colunas_desejadas:
                    if col in linha_completa:
                        linha_filtrada[col] = linha_completa[col]
                    else:
                        for k, v in linha_completa.items():
                            if col.lower() in k.lower().replace("_", " "):
                                linha_filtrada[col] = v
                                break
            
            if linha_filtrada:
                empresas_processadas.append(linha_filtrada)

        if not empresas_processadas:
            return "Nenhuma empresa atendeu aos critérios estabelecidos ou CNPJs inválidos."

        # 5. Geração do Arquivo Excel ESTILIZADO
        try:
            pasta_destino = "temp_uploads"
            os.makedirs(pasta_destino, exist_ok=True)
            caminho_arquivo = os.path.join(pasta_destino, f"Dossie_Massa_Rico_{int(time.time())}.xlsx")
            
            df = pd.DataFrame(empresas_processadas)
            
            writer = pd.ExcelWriter(caminho_arquivo, engine='openpyxl')
            df.to_excel(writer, index=False, sheet_name='Dossiê Completo')
            
            workbook = writer.book
            worksheet = writer.sheets['Dossiê Completo']
            
            try:
                from openpyxl.styles import PatternFill, Font, Alignment
                header_fill = PatternFill(start_color="326b9b", end_color="326b9b", fill_type="solid")
                header_font = Font(color="FFFFFF", bold=True)
                center_alignment = Alignment(horizontal="center", vertical="center")
                
                for cell in worksheet[1]:
                    cell.fill = header_fill
                    cell.font = header_font
                    cell.alignment = center_alignment

                for col in worksheet.columns:
                    max_length = 0
                    column = col[0].column_letter
                    for cell in col:
                        try:
                            if len(str(cell.value)) > max_length:
                                max_length = len(cell.value)
                        except:
                            pass
                    adjusted_width = min(max_length + 2, 50)
                    adjusted_width = max(adjusted_width, 15)
                    worksheet.column_dimensions[column].width = adjusted_width
            except ImportError:
                pass

            writer.close()
            
            return f"Dossiê em lote gerado com sucesso! Retornamos {len(df.columns)} colunas de informação de {len(empresas_processadas)} empresas. Arquivo salvo em: {caminho_arquivo}"
        except Exception as e:
            return f"Erro ao gerar a planilha Excel: {str(e)}"

    @staticmethod
    def verificar_mudancas_banco():
        """Verifica histórico de alterações no banco de dados local."""
        if not SuperTools._cnpj_manager: return "Erro: Módulo CNPJ Manager não instalado."
        try:
            return SuperTools._cnpj_manager.relatorio_geral_mudancas()
        except Exception as e:
            return f"Erro ao verificar mudanças: {str(e)}"

    @staticmethod
    def criar_planilha_empresa(cnpj_ou_nome: str):
        """Gera Excel completo (Dossiê) com dados de uma única empresa."""
        if not SuperTools._cnpj_manager: return "Erro: Módulo CNPJ Manager não instalado."
        try:
            termo = str(cnpj_ou_nome).strip()
            cnpj_alvo = termo if re.match(r'^\d+$', re.sub(r'\D', '', termo)) else None
            
            if not cnpj_alvo:
                res_sql = SuperTools.executar_sql(f"SELECT cnpj FROM companies WHERE name LIKE '%{termo}%' LIMIT 1")
                if "Dados: []" in res_sql or not res_sql:
                    return "Empresa não encontrada pelo nome."
                match = re.search(r'\d{14}', res_sql)
                if match: cnpj_alvo = match.group(0)
                else: return "Erro ao extrair CNPJ."

            dados_brutos = SuperTools._cnpj_manager.consultar(cnpj_alvo)
            if "erro" in dados_brutos: return f"Erro na API: {dados_brutos['erro']}"

            dados_planos = SuperTools._flatten_json(dados_brutos)
            pasta_destino = "Sieg_Downloads"
            if not os.path.exists(pasta_destino): os.makedirs(pasta_destino)
            
            razao = str(dados_brutos.get("razao_social", "Empresa")).replace('/', '-').replace('\\', '-')
            nome_arq = re.sub(r'[^a-zA-Z0-9\-\_]', ' ', razao)[:30].strip()
            caminho_final = os.path.join(pasta_destino, f"Dossie_{nome_arq}.xlsx")

            if generate_generic_report:
                sucesso = generate_generic_report([dados_planos], caminho_final, titulo=f"Dossiê: {razao}")
                if sucesso: return f"Planilha gerada: {caminho_final}"
                else: return "Erro ao salvar Excel."
            else:
                return "Erro: Função 'generate_generic_report' ausente."
        except Exception as e:
            return f"Erro crítico: {str(e)}"

    # ==========================================
    # FERRAMENTAS DE BANCO DE DADOS E ARQUIVOS
    # ==========================================

    @staticmethod
    def executar_sql(query: str):
        """Executa consultas SQL no banco 'contabilidade.db'."""
        try:
            conn = sqlite3.connect(DB_NAME) 
            cursor = conn.cursor()
            cursor.execute(query)
            
            if query.strip().upper().startswith("SELECT"):
                colunas = [d[0] for d in cursor.description]
                dados = cursor.fetchall()
                conn.close()
                return f"Colunas: {colunas}\nDados: {dados}"
            else:
                conn.commit()
                conn.close()
                return "Comando SQL executado com sucesso."
        except Exception as e:
            return f"Erro SQL: {str(e)}"

    @staticmethod
    def ver_estrutura_banco():
        """[NOVO] Retorna lista de tabelas e colunas do banco."""
        try:
            conn = sqlite3.connect(DB_NAME)
            cursor = conn.cursor()
            cursor.execute("SELECT name FROM sqlite_master WHERE type='table';")
            tabelas = cursor.fetchall()
            
            res = "ESTRUTURA DO BANCO:\n"
            for t in tabelas:
                tab = t[0]
                cursor.execute(f"PRAGMA table_info({tab})")
                cols = [c[1] for c in cursor.fetchall()]
                res += f"- {tab}: {', '.join(cols)}\n"
            conn.close()
            return res
        except Exception as e:
            return f"Erro ao ler banco: {str(e)}"

    @staticmethod
    def diagnosticar_erro():
        """[NOVO] Lê as últimas linhas do log mais recente."""
        try:
            log_dir = "logs"
            if not os.path.exists(log_dir): return "Pasta logs não existe."
            
            arquivos = glob.glob(os.path.join(log_dir, "*.txt"))
            if not arquivos: return "Nenhum log encontrado."
            
            ultimo_log = max(arquivos, key=os.path.getmtime)
            
            with open(ultimo_log, 'r', encoding='utf-8', errors='ignore') as f:
                linhas = f.readlines()
                return "".join(linhas[-20:])
        except Exception as e:
            return f"Erro ao ler logs: {str(e)}"

    @staticmethod
    def ler_arquivo(caminho: str):
        """Lê arquivos de texto."""
        try:
            if not os.path.exists(caminho): return "Arquivo não encontrado."
            if os.path.getsize(caminho) > 5 * 1024 * 1024: 
                return "Arquivo muito grande (>5MB)."
            with open(caminho, 'r', encoding='latin-1') as f:
                return f.read()
        except Exception as e: return f"Erro ao ler: {str(e)}"

    @staticmethod
    def criar_arquivo(caminho: str, conteudo: str):
        """Cria arquivos de texto."""
        try:
            with open(caminho, 'w', encoding='utf-8') as f:
                f.write(conteudo)
            return f"Arquivo criado: {caminho}"
        except Exception as e: return f"Erro ao criar: {str(e)}"

    @staticmethod
    def listar_diretorio(pasta: str = "."):
        """Lista arquivos na pasta."""
        try:
            return str(os.listdir(pasta))
        except Exception as e: return str(e)

    # ==========================================
    # FERRAMENTAS FISCAIS E SPED
    # ==========================================

    @staticmethod
    def analisar_sped_resumo(caminho_arquivo: str):
        """Lê SPED e retorna totais."""
        try:
            if not os.path.exists(caminho_arquivo): return "Arquivo não encontrado."
            df = process_sped_file(caminho_arquivo)
            if df is None or df.empty: return "SPED sem dados fiscais."
            
            tot_val = df['Valor_Item'].sum()
            tot_icms = df['Valor_ICMS'].sum()
            tot_pis = df['Valor_PIS'].sum()
            tot_cofins = df['Valor_COFINS'].sum()
            top_cfop = df.groupby('CFOP')['Valor_Item'].sum().sort_values(ascending=False).head(5).to_string()

            return (
                f"RESUMO SPED ({os.path.basename(caminho_arquivo)})\n"
                f"Total Itens: R$ {tot_val:,.2f}\n"
                f"Total ICMS:  R$ {tot_icms:,.2f}\n"
                f"Total PIS:   R$ {tot_pis:,.2f}\n"
                f"Total COFINS: R$ {tot_cofins:,.2f}\n"
                f"TOP CFOPs:\n{top_cfop}"
            )
        except Exception as e: return f"Erro na análise: {str(e)}"

    @staticmethod
    def gerar_excel_sped(caminho_arquivo: str):
        """Converte SPED para Excel."""
        try:
            df = process_sped_file(caminho_arquivo)
            if df is None: return "Erro ao processar."
            saida = caminho_arquivo.replace(".txt", "_RELATORIO.xlsx")
            if generate_fiscal_report(df, saida):
                return f"Excel gerado: {saida}"
            return "Erro ao salvar Excel."
        except Exception as e: return str(e)

    @staticmethod
    def filtrar_sped(caminho_entrada: str, data_inicio: str, data_fim: str):
        """Filtra SPED por datas."""
        try:
            logic = SpedFilterLogic()
            saida = caminho_entrada.replace(".txt", "_FILTRADO.txt")
            try:
                d_ini = datetime.strptime(data_inicio, "%Y-%m-%d").date()
                d_fim = datetime.strptime(data_fim, "%Y-%m-%d").date()
            except ValueError:
                d_ini = datetime.strptime(data_inicio, "%d/%m/%Y").date()
                d_fim = datetime.strptime(data_fim, "%d/%m/%Y").date()

            ok, msg = logic.filter_sped_by_date(caminho_entrada, saida, d_ini, d_fim, None)
            return {"status": "sucesso" if ok else "erro", "msg": msg, "arquivo": saida}
        except Exception as e: return str(e)

    @staticmethod
    def extrair_chaves_sped(caminho_entrada: str):
        """Extrai chaves de NFe/CTe."""
        try:
            logic = KeysExtractorLogic()
            saida = caminho_entrada.replace(".txt", "_CHAVES.txt")
            ok, msg, chaves = logic.extract_keys(caminho_entrada, saida, None)
            return {"status": "sucesso", "qtd_chaves": len(chaves), "arquivo": saida}
        except Exception as e: return str(e)

    @staticmethod
    def baixar_xml_sieg(chave: str, pasta_destino: str = "Sieg_Downloads"):
        """Baixa XML via Sieg."""
        try:
            manager = SiegManager()
            os.makedirs(pasta_destino, exist_ok=True)
            ok, msg = manager.download_flexible(chave, pasta_destino, True, True)
            return {"status": "ok" if ok else "erro", "msg": msg}
        except Exception as e: return str(e)

    # ==========================================
    # FERRAMENTAS DE LEGALIZAÇÃO
    # ==========================================

    @staticmethod
    def inicializar_banco_legalizacao():
        """Garante que o banco de dados da legalização (legalizacao.db) esteja criado."""
        try:
            init_legal_db()
            return "Banco da legalização inicializado com sucesso."
        except Exception as e:
            return f"Erro ao inicializar banco legalização: {str(e)}"

    @staticmethod
    def listar_empresas_legalizacao():
        """Retorna as empresas cadastradas no módulo de Legalização com status e datas de vencimento."""
        try:
            SuperTools.inicializar_banco_legalizacao()
            empresas = get_all_companies()
            if not empresas:
                return "Nenhuma empresa cadastrada no módulo Legalização."

            res = f"Total de empresas: {len(empresas)}\n\n"
            for emp in empresas:
                res += f"ID: {emp['id']} | CNPJ: {emp['cnpj']} | Razão: {emp['razao_social']}\n"
                
                for k, v in emp.items():
                    if k.endswith('_status') and v:
                        nome_doc = k.replace('_status', '')
                        data_venc = emp.get(f"{nome_doc}_date") # Puxa a data do banco
                        res += f"  - {nome_doc}: {v} (Vence em: {data_venc if data_venc else 'N/A'})\n"
            return res
        except Exception as e:
            return f"Erro ao listar empresas: {str(e)}"

    @staticmethod
    def adicionar_empresa_legalizacao(cnpj: str, razao_social: str):
        """Adiciona uma nova empresa no módulo de Legalização."""
        try:
            SuperTools.inicializar_banco_legalizacao()
            data = {"cnpj": cnpj, "razao_social": razao_social}
            success, msg = add_company(data)
            return f"Sucesso: {success} | Mensagem: {msg}"
        except Exception as e:
            return f"Erro ao adicionar empresa: {str(e)}"

    @staticmethod
    def atualizar_status_documento_legalizacao(company_id: int, doc_name: str, action: str):
        """
        Atualiza o status de um documento na Legalização.
        - doc_name: certificado_digital, alvara_bombeiro, alvara_localizacao, alvara_sanitario, tll, tlp, tff, compete, termo_st, invest
        - action: 'Regular' ou 'Vencido' ou 'Pendente' ou 'Dispensado'
        """
        try:
            SuperTools.inicializar_banco_legalizacao()
            success = update_doc_status(company_id, doc_name, action)
            if success:
                return f"Status do documento '{doc_name}' para a empresa {company_id} atualizado para '{action}'."
            else:
                return f"Falha ao atualizar status do documento '{doc_name}'."
        except Exception as e:
            return f"Erro ao atualizar status: {str(e)}"

    @staticmethod
    def deletar_empresa_legalizacao(company_id: int):
        """Remove uma empresa do módulo de Legalização pelo ID."""
        try:
            SuperTools.inicializar_banco_legalizacao()
            success = delete_company(company_id)
            if success:
                return f"Empresa com ID {company_id} deletada com sucesso."
            else:
                return f"Falha ao deletar empresa com ID {company_id}."
        except Exception as e:
            return f"Erro ao deletar empresa: {str(e)}"

    # ==========================================
    # FERRAMENTAS DE CONCILIAÇÃO
    # ==========================================

    @staticmethod
    def iniciar_conciliacao_contabil():
        """
        Inicia o processo de conciliação contábil usando a base de conhecimento/memória.
        """
        try:
            logic = ConciliacaoLogic()
            logic.executar_conciliacao(usar_ia=False) 
            return "Conciliação contábil finalizada com sucesso."
        except Exception as e:
            return f"Erro ao iniciar conciliação: {str(e)}"

    @staticmethod
    def resumo_conciliacao_contabil():
        """
        Gera um resumo do banco de dados contábil (tabela log_auditoria).
        """
        try:
            conn = sqlite3.connect("contabilidade.db")
            cursor = conn.cursor()

            cursor.execute("SELECT count(name) FROM sqlite_master WHERE type='table' AND name='log_auditoria'")
            if cursor.fetchone()[0] == 0:
                conn.close()
                return "Banco contábil vazio ou tabela 'log_auditoria' não existe."

            cursor.execute("SELECT status, count(*) FROM log_auditoria GROUP BY status")
            rows = cursor.fetchall()
            conn.close()

            res = "RESUMO DA CONCILIAÇÃO CONTÁBIL:\n"
            total = 0
            for row in rows:
                status, count = row
                res += f"- {status}: {count}\n"
                total += count

            res += f"Total de Registros: {total}"
            return res
        except Exception as e:
            return f"Erro ao gerar resumo da conciliação: {str(e)}"