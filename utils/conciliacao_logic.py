import pandas as pd
import difflib
import sqlite3
import os
import re
import json
import xml.etree.ElementTree as ET
from unicodedata import normalize
import google.generativeai as genai

GEMINI_API_KEY = "AIzaSyDZCPjeCKSRS2kBLP9CC6F9gndFy5LAmCA" 
DB_FILE = "contabilidade.db"

class ConciliacaoLogic:
    def __init__(self):
        self.df_balancete = pd.DataFrame()
        self.df_database = pd.DataFrame()
        self.memoria_de_para = {} 
        self.memoria_provisoes = set()
        self.dados_completos = [] 
        
        self.regras_contas = {
            "RECEBER": ['1.1.02.01', '2.1.07.01'], 
            "PAGAR":   ['2.1.03.01', '1.1.03.12']
        }
        
        self._init_db()
        self._carregar_memoria()

    def _init_db(self):
        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS de_para_permanente (
                nome_database TEXT PRIMARY KEY,
                nome_balancete TEXT NOT NULL
            )
        ''')
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS provisoes (
                nome_database TEXT PRIMARY KEY
            )
        ''')
        conn.commit()
        conn.close()

    def _normalizar_chave(self, nome):
        if not isinstance(nome, str): return ""
        
        s = str(nome).replace(" (Agrupado)", "").strip().upper()
        s = normalize('NFKD', s).encode('ASCII', 'ignore').decode('ASCII')
        
        sufixos = [
            ' S/A', ' S.A', ' LTDA', ' EIRELI', ' MEI', ' EPP', ' ME', 
            ' MATRIZ', ' FILIAL', ' - ', 'CLIENTE:', 'FORNECEDOR:', 'NOME:'
        ]
        for suf in sufixos:
            s = s.replace(suf, '')
            
        s = re.sub(r'[^A-Z0-9]', '', s)
        
        return s

    def _carregar_memoria(self):
        try:
            conn = sqlite3.connect(DB_FILE)
            cursor = conn.cursor()
            
            cursor.execute("SELECT nome_database, nome_balancete FROM de_para_permanente")
            rows = cursor.fetchall()
            
            self.memoria_de_para = {}
            for k, v in rows:
                chave_limpa = self._normalizar_chave(k)
                valor_limpo = str(v).strip().upper()
                self.memoria_de_para[chave_limpa] = valor_limpo
            
            cursor.execute("SELECT nome_database FROM provisoes")
            rows_prov = cursor.fetchall()
            self.memoria_provisoes = {str(r[0]).strip().upper() for r in rows_prov}
            
            conn.close()
        except Exception as e:
            print(f"Erro ao carregar memória: {e}")
            self.memoria_de_para = {}
            self.memoria_provisoes = set()

    def adicionar_vinculo_manual(self, nome_db, nome_bal, is_provisao=False):
        if nome_db and (nome_bal or is_provisao):
            try:
                chave_normalizada = self._normalizar_chave(nome_db)
                
                conn = sqlite3.connect(DB_FILE)
                cursor = conn.cursor()
                
                if nome_bal:
                    bal_clean = str(nome_bal).strip().upper()
                    cursor.execute("REPLACE INTO de_para_permanente (nome_database, nome_balancete) VALUES (?, ?)", 
                                   (chave_normalizada, bal_clean))
                    self.memoria_de_para[chave_normalizada] = bal_clean
                
                if is_provisao:
                    cursor.execute("REPLACE INTO provisoes (nome_database) VALUES (?)", (chave_normalizada,))
                    self.memoria_provisoes.add(chave_normalizada)
                else:
                    cursor.execute("DELETE FROM provisoes WHERE nome_database = ?", (chave_normalizada,))
                    if chave_normalizada in self.memoria_provisoes:
                        self.memoria_provisoes.remove(chave_normalizada)

                conn.commit()
                conn.close()
                
                return True
            except Exception as e:
                print(f"Erro ao salvar vínculo: {e}")
        return False

    def remover_vinculo_permanente(self, nome_db_visual):
        try:
            chave = self._normalizar_chave(nome_db_visual)
            
            conn = sqlite3.connect(DB_FILE)
            cursor = conn.cursor()
            cursor.execute("DELETE FROM de_para_permanente WHERE nome_database = ?", (chave,))
            cursor.execute("DELETE FROM de_para_permanente WHERE nome_database = ?", (nome_db_visual,))
            
            cursor.execute("DELETE FROM provisoes WHERE nome_database = ?", (chave,))
            
            conn.commit()
            conn.close()
            
            if chave in self.memoria_de_para:
                del self.memoria_de_para[chave]
            if chave in self.memoria_provisoes:
                self.memoria_provisoes.remove(chave)
                
            return True
        except Exception as e:
            print(f"Erro ao deletar: {e}")
            return False

    def listar_vinculos_db(self):
        try:
            conn = sqlite3.connect(DB_FILE)
            cursor = conn.cursor()
            cursor.execute("SELECT nome_database, nome_balancete FROM de_para_permanente ORDER BY nome_database")
            rows = cursor.fetchall()
            
            cursor.execute("SELECT nome_database FROM provisoes")
            provs = [row[0] for row in cursor.fetchall()]
            
            conn.close()
            
            dados_dict = {}
            
            for db, bal in rows:
                chave = self._normalizar_chave(db)
                dados_dict[chave] = {'db': db, 'bal': bal, 'prov': False}
                
            for p in provs:
                chave = self._normalizar_chave(p)
                if chave in dados_dict:
                    dados_dict[chave]['prov'] = True
                else:
                    dados_dict[chave] = {'db': p, 'bal': "[SEM CONTA]", 'prov': True}

            resultado = []
            for k, v in dados_dict.items():
                nome_exibicao = v['db']
                if v['prov']:
                    nome_exibicao += " [PROVISÃO]"
                resultado.append((nome_exibicao, v['bal']))
            
            resultado.sort(key=lambda x: x[0])
            return resultado
        except Exception as e: 
            print(e)
            return []

    def obter_opcoes_correcao(self):
        if self.df_balancete.empty: return []
        
        todas = set(self.df_balancete['NOME'].unique())
        return sorted(list(todas))

    def obter_saldo_conta(self, nome_conta):
        if self.df_balancete.empty or not nome_conta: return 0.0
        try:
            row = self.df_balancete[self.df_balancete['NOME'] == nome_conta]
            if not row.empty:
                return float(row.iloc[0]['VALOR'])
            return 0.0
        except:
            return 0.0

    def _criar_impressao_digital(self, nome):
        if not isinstance(nome, str): return ""
        nome = nome.replace('*', '').upper()
        nome = normalize('NFKD', nome).encode('ASCII', 'ignore').decode('ASCII')
        nome = re.sub(r'[^A-Z\s]', ' ', nome)
        lixo = ['LTDA', 'EIRELI', 'ME', 'EPP', 'SA', 'S/A', 'MEI', 'COMERCIO', 'INDUSTRIA', 'SERVICOS', 'MATRIZ', 'FILIAL']
        palavras = nome.split()
        palavras_limpas = [p for p in palavras if p not in lixo and len(p) > 2]
        palavras_limpas.sort()
        return " ".join(palavras_limpas)

    def _limpar_valor(self, v):
        try:
            if isinstance(v, (int, float)): return abs(v)
            s = str(v).strip().replace('R$', '').replace('(', '').replace(')', '')
            if s.endswith('-'): s = s[:-1]
            s = s.replace('.', '').replace(',', '.') if ',' in s and '.' in s else s.replace(',', '.')
            return abs(float(s))
        except: return 0.0

    def auditoria_ia(self, divergencias):
        print("--- INICIANDO AUDITORIA IA ---")
        if not GEMINI_API_KEY: return []
        try:
            genai.configure(api_key=GEMINI_API_KEY)
            model = genai.GenerativeModel('gemini-2.0-flash', generation_config={"temperature": 0.0, "response_mime_type": "application/json"})
            lote = divergencias[:80] 
            prompt = f"""
            Atue como Auditor Contábil Brasileiro. Analise a LISTA DE CANDIDATOS.
            Para cada item, verifique se "nome_db" e "nome_bal" referem-se à MESMA EMPRESA.
            Regra: Se a diferença de valor for <= 0.10, considere OK.
            Retorne JSON: [{{ "nome_db": "...", "nome_bal": "...", "veredito": "OK" ou "DIVERGENTE" }}]
            DADOS: {json.dumps(lote)}
            """
            response = model.generate_content(prompt)
            texto_limpo = response.text.replace("```json", "").replace("```", "").strip()
            return json.loads(texto_limpo)
        except Exception as e:
            print(f"Erro IA: {e}")
            return []

    def _ler_arquivo_inteligente(self, caminho):
        if not os.path.exists(caminho): return pd.DataFrame()
        df_lido = pd.DataFrame()
        try:
            with open(caminho, 'r', encoding='utf-8', errors='ignore') as f:
                if f.read(100).strip().startswith('<?xml'): pass
        except: pass
        if df_lido.empty and caminho.lower().endswith(('.xls', '.xlsx', '.xlsm')):
            try: df_lido = pd.read_excel(caminho, header=None)
            except: pass
        if df_lido.empty:
            try: df_lido = pd.read_csv(caminho, sep=None, header=None, encoding='latin-1', on_bad_lines='skip', engine='python')
            except: pass
        if not df_lido.empty:
            keywords = ['nome do parceiro', 'descrição da conta', 'saldo atual', 'nome no database']
            header_idx = -1
            for i, row in df_lido.head(30).iterrows():
                row_str = " ".join([str(x).lower() for x in row.values])
                if any(k in row_str for k in keywords):
                    header_idx = i; break
            if header_idx != -1:
                df_lido.columns = df_lido.iloc[header_idx]
                df_lido = df_lido[header_idx + 1:].copy()
                df_lido.reset_index(drop=True, inplace=True)
        return df_lido

    def obter_colunas_arquivo(self, caminho):
        df = self._ler_arquivo_inteligente(caminho)
        return [str(c).strip() for c in df.columns if str(c).lower() != 'nan'] if not df.empty else []

    def processar_balancete(self, caminho, tipo_analise, col_conta, col_nome, col_saldo):
        df = self._ler_arquivo_inteligente(caminho)
        if df.empty: return False, "Erro leitura Balancete: Arquivo vazio."
        
        df.columns = [str(c).strip() for c in df.columns]
        col_conta, col_nome, col_saldo = str(col_conta).strip(), str(col_nome).strip(), str(col_saldo).strip()

        if col_conta not in df.columns or col_nome not in df.columns or col_saldo not in df.columns:
            return False, f"Colunas não encontradas no Excel. Colunas detectadas: {list(df.columns)}"

        contas_alvo = self.regras_contas.get(tipo_analise, [])
        df[col_conta] = df[col_conta].astype(str).str.strip()
        
        mascara = df[col_conta].apply(lambda x: any(x.startswith(p) for p in contas_alvo))
        df_filtrado = df[mascara].copy()
        
        if df_filtrado.empty: 
            return False, f"Nenhuma conta começando com {contas_alvo} foi achada na coluna '{col_conta}'."
            
        df_filtrado['VALOR'] = df_filtrado[col_saldo].apply(self._limpar_valor)
        df_filtrado['NOME'] = df_filtrado[col_nome].astype(str).str.strip().str.upper()
        df_filtrado['FINGERPRINT'] = df_filtrado['NOME'].apply(self._criar_impressao_digital)
        
        self.df_balancete = df_filtrado.groupby('NOME').agg({'VALOR': 'sum', 'FINGERPRINT': 'first'}).reset_index()
        return True, f"Balancete: {len(self.df_balancete)} contas."

    def processar_database(self, caminho, col_nome, col_valor):
        df = self._ler_arquivo_inteligente(caminho)
        if df.empty: return False, "Erro leitura Database: Arquivo vazio."
        
        df.columns = [str(c).strip() for c in df.columns]
        col_nome, col_valor = str(col_nome).strip(), str(col_valor).strip()

        if col_nome not in df.columns or col_valor not in df.columns:
            return False, f"Colunas não encontradas no Excel. Colunas detectadas: {list(df.columns)}"

        def limpar_nome_db(n):
            n = str(n).upper().strip().replace('*', '')
            for x in ["CLIENTE:", "FORNECEDOR:", "NOME:"]: n = n.replace(x, "")
            n = re.sub(r'\d+', '', n)
            n = n.replace("MATRIZ", "").replace("FILIAL", "")
            return n.strip()
            
        df['NOME_ORIGINAL'] = df[col_nome]
        df['NOME_AGRUPAMENTO'] = df[col_nome].apply(limpar_nome_db)
        df['VALOR'] = df[col_valor].apply(self._limpar_valor)
        
        self.df_database = df.groupby('NOME_AGRUPAMENTO').agg({'VALOR': 'sum', 'NOME_ORIGINAL': 'first'}).reset_index()
        self.df_database.rename(columns={'NOME_AGRUPAMENTO': 'FINGERPRINT', 'NOME_ORIGINAL': 'NOME'}, inplace=True)
        self.df_database['FINGERPRINT'] = self.df_database['NOME'].apply(self._criar_impressao_digital)
        
        return True, f"Database: {len(self.df_database)} grupos empresariais."

    def executar_conciliacao(self, usar_ia=False):
        resultados = []
        bal_por_nome = self.df_balancete.set_index('NOME')['VALOR'].to_dict()
        bal_por_finger = {r['FINGERPRINT']: r['NOME'] for _, r in self.df_balancete.iterrows() if r['FINGERPRINT']}
        
        contas_balancete_usadas = set()
        candidatos_ia = []

        for _, row in self.df_database.iterrows():
            nome_db = row['NOME']
            valor_db = round(row['VALOR'], 2)
            finger_db = row['FINGERPRINT']
            
            nome_match = None
            metodo_match = ""

            chave_busca = self._normalizar_chave(nome_db)
            
            eh_provisao = chave_busca in self.memoria_provisoes
            
            if chave_busca in self.memoria_de_para:
                cand = self.memoria_de_para[chave_busca]
                if cand in bal_por_nome:
                    nome_match = cand
                    metodo_match = "MEMÓRIA"
                elif not eh_provisao:
                    resultados.append({
                        "Nome DB": nome_db, 
                        "Nome Bal": f"{cand} (Ausente no Balancete)", 
                        "Status": "MEMÓRIA (CONTA NÃO EXISTE MAIS)", 
                        "Valor DB": valor_db, 
                        "Valor Bal": 0.0, 
                        "Diferença": valor_db
                    })
                    continue

            if not nome_match:
                if nome_db in bal_por_nome and nome_db not in contas_balancete_usadas:
                    nome_match = nome_db

            if not nome_match:
                if finger_db in bal_por_finger:
                    cand = bal_por_finger[finger_db]
                    if cand not in contas_balancete_usadas:
                        nome_match = cand

            if not nome_match:
                matches = difflib.get_close_matches(nome_db, [k for k in bal_por_nome.keys() if k not in contas_balancete_usadas], n=3, cutoff=0.7)
                for m in matches:
                    val_bal = bal_por_nome[m]
                    if abs(valor_db - val_bal) <= 0.05:
                        nome_match = m
                        metodo_match = "FUZZY_VALOR"
                        break
            
            status = ""; diff = valor_db; valor_bal = 0.0

            if nome_match:
                if nome_match in contas_balancete_usadas and metodo_match != "MEMÓRIA":
                    status = "CONFLITO (DUPLICADO)"
                    nome_match = None
                else:
                    contas_balancete_usadas.add(nome_match)
                    valor_bal = round(bal_por_nome[nome_match], 2)
                    diff = round(valor_db - valor_bal, 2)
                    
                    if abs(diff) <= 0.05:
                        status = "OK"
                        if metodo_match != "MEMÓRIA":
                            self.adicionar_vinculo_manual(nome_db, nome_match)
                    else:
                        status = "DIVERGÊNCIA DE VALOR"
                        if usar_ia:
                            candidatos_ia.append({"nome_db": nome_db, "nome_bal": nome_match, "diff": diff})
            else:
                status = "NÃO ENCONTRADO"
            
            if eh_provisao:
                status = "PROVISÃO"

            resultados.append({
                "Nome DB": nome_db, 
                "Nome Bal": nome_match if nome_match else "-", 
                "Status": status, 
                "Valor DB": valor_db, 
                "Valor Bal": valor_bal, 
                "Diferença": diff
            })

        if usar_ia and candidatos_ia:
            auditoria = self.auditoria_ia(candidatos_ia)
            for item in auditoria:
                if item.get("veredito") == "OK":
                    for res in resultados:
                        if res["Nome DB"] == item["nome_db"] and res["Status"] == "DIVERGÊNCIA DE VALOR":
                            res["Status"] = "DIVERGÊNCIA (CONFIRMADA PELA IA)"

        for nome, valor in bal_por_nome.items():
            if nome not in contas_balancete_usadas and abs(valor) > 0.01:
                resultados.append({
                    "Nome DB": "-", 
                    "Nome Bal": nome, 
                    "Status": "SOBRA NO BALANCETE", 
                    "Valor DB": 0.0, 
                    "Valor Bal": round(valor, 2), 
                    "Diferença": round(-valor, 2)
                })

        ordem = {"DIVERGÊNCIA DE VALOR": 1, "NÃO ENCONTRADO": 2, "MEMÓRIA (CONTA NÃO EXISTE MAIS)": 2, "SOBRA NO BALANCETE": 3, "OK": 4, "PROVISÃO": 5}
        resultados.sort(key=lambda x: ordem.get(x["Status"], 99))
        self.dados_completos = resultados
        return resultados

    def exportar_relatorio_excel(self, caminho):
        if not self.dados_completos: return False, "Sem dados para exportar."
        
        try:
            df = pd.DataFrame(self.dados_completos)
            
            prioridade = {
                "DIVERGÊNCIA DE VALOR": 1,
                "DIVERGÊNCIA (CONFIRMADA PELA IA)": 1,
                "CONFLITO (DUPLICADO)": 1,
                "NÃO ENCONTRADO": 2,
                "MEMÓRIA (CONTA NÃO EXISTE MAIS)": 2,
                "SOBRA NO BALANCETE": 3,
                "PROVISÃO": 4,
                "OK": 5,
                "OK (Manual)": 5
            }
            df['SortKey'] = df['Status'].map(lambda x: prioridade.get(x, 99))
            df = df.sort_values('SortKey').drop(columns=['SortKey'])

            with pd.ExcelWriter(caminho, engine='openpyxl') as writer:
                df.to_excel(writer, sheet_name='Conciliacao', index=False)
                workbook = writer.book
                ws = writer.sheets['Conciliacao']
                
                from openpyxl.styles import PatternFill, Font, Alignment, Border, Side
                from openpyxl.utils import get_column_letter

                header_font = Font(name='Calibri', size=11, bold=True, color="FFFFFF")
                body_font = Font(name='Calibri', size=10)
                
                thin_border = Border(left=Side(style='thin', color="D3D3D3"), 
                                     right=Side(style='thin', color="D3D3D3"), 
                                     top=Side(style='thin', color="D3D3D3"), 
                                     bottom=Side(style='thin', color="D3D3D3"))

                fill_header = PatternFill(start_color="1F4E78", end_color="1F4E78", fill_type="solid") 
                
                fill_ok = PatternFill(start_color="C6EFCE", end_color="C6EFCE", fill_type="solid") 
                font_ok = Font(color="006100") 

                fill_error = PatternFill(start_color="FFC7CE", end_color="FFC7CE", fill_type="solid") 
                font_error = Font(color="9C0006") 

                fill_prov = PatternFill(start_color="E6E6FA", end_color="E6E6FA", fill_type="solid") 
                font_prov = Font(color="4B0082", bold=True) 

                fill_sobra = PatternFill(start_color="FFEB9C", end_color="FFEB9C", fill_type="solid") 
                font_sobra = Font(color="9C6500")


                for cell in ws[1]:
                    cell.fill = fill_header
                    cell.font = header_font
                    cell.alignment = Alignment(horizontal='center', vertical='center')
                    cell.border = thin_border

                for row in ws.iter_rows(min_row=2, max_row=ws.max_row, min_col=1, max_col=ws.max_column):
                    status_cell = row[0] 
                    status_text = str(status_cell.value).upper()
                    
                    current_fill = None
                    current_font = body_font

                    if "OK" in status_text:
                        current_fill = fill_ok
                        current_font = font_ok
                    elif "PROVISÃO" in status_text:
                        current_fill = fill_prov
                        current_font = font_prov
                    elif any(x in status_text for x in ["DIVERGÊNCIA", "NÃO", "CONFLITO", "ERRO"]):
                        current_fill = fill_error
                        current_font = font_error
                    elif "SOBRA" in status_text:
                        current_fill = fill_sobra
                        current_font = font_sobra
                    
                    for cell in row:
                        cell.border = thin_border
                        if current_fill:
                            cell.fill = current_fill
                            cell.font = current_font
                        
                        if isinstance(cell.value, (int, float)):
                            cell.alignment = Alignment(horizontal='right')
                            cell.number_format = '#,##0.00' 
                        else:
                            cell.alignment = Alignment(horizontal='left')

                for column_cells in ws.columns:
                    length = max(len(str(cell.value) if cell.value else "") for cell in column_cells)
                    length = min(length, 50) 
                    ws.column_dimensions[get_column_letter(column_cells[0].column)].width = length + 3

                ws.auto_filter.ref = ws.dimensions

            return True, "Relatório salvo com sucesso!"
        except Exception as e:
            return False, str(e)