import sqlite3
import pandas as pd
from datetime import datetime, timedelta

DB_NAME = "legalizacao.db"

# Lista de documentos para facilitar manutenção
DOC_COLUMNS = [
    "certificado_digital", "alvara_bombeiro", "alvara_localizacao",
    "alvara_sanitario", "tll", "tlp", "tff", "compete", "termo_st", "invest"
]

def init_legal_db():
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    
    # Monta a query dinamicamente baseada na lista de documentos
    cols_sql = ""
    for doc in DOC_COLUMNS:
        cols_sql += f", {doc}_date TEXT, {doc}_status TEXT DEFAULT 'Pendente'"

    cursor.execute(f'''
        CREATE TABLE IF NOT EXISTS companies (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            cnpj TEXT UNIQUE NOT NULL,
            razao_social TEXT NOT NULL
            {cols_sql}
        )
    ''')
    
    # --- ATUALIZAÇÃO SEGURA DO BANCO ---
    # Tenta adicionar a coluna de email. Se já existir, ignora o erro e segue o jogo.
    try:
        cursor.execute("ALTER TABLE companies ADD COLUMN email_cliente TEXT")
    except sqlite3.OperationalError:
        pass
    # -----------------------------------

    conn.commit()
    conn.close()

def add_company(data):
    """
    data: dict com cnpj, razao_social, email_cliente e datas/status dos docs.
    """
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    
    # Adicionado email_cliente
    columns = ["cnpj", "razao_social", "email_cliente"]
    values = [data["cnpj"], data["razao_social"], data.get("email_cliente", "")]
    placeholders = ["?", "?", "?"]

    for doc in DOC_COLUMNS:
        date_key = f"{doc}_date"
        status_key = f"{doc}_status" # Chave para verificar se veio 'Dispensado' do front

        # 1. Caso especial: Documento marcado como DISPENSADO
        if status_key in data and data[status_key] == "Dispensado":
            columns.append(f"{doc}_status")
            values.append("Dispensado")
            placeholders.append("?")
            
            # Garante que a data fique vazia (NULL) no banco
            columns.append(f"{doc}_date")
            values.append(None)
            placeholders.append("?")
            continue # Pula para o próximo documento

        # 2. Caso normal: Tem DATA preenchida
        if date_key in data and data[date_key]:
            columns.append(f"{doc}_date")
            values.append(data[date_key])
            placeholders.append("?")
            
            # Define status inicial padrão como "Regular" se tiver data
            columns.append(f"{doc}_status")
            values.append("Regular")
            placeholders.append("?")

    # INSERT OR REPLACE permite atualizar se o CNPJ já existir
    sql = f"INSERT OR REPLACE INTO companies ({', '.join(columns)}) VALUES ({', '.join(placeholders)})"
    
    try:
        cursor.execute(sql, values)
        conn.commit()
        return True, "Empresa salva com sucesso!"
    except Exception as e:
        return False, str(e)
    finally:
        conn.close()

def get_all_companies():
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM companies ORDER BY razao_social")
    
    db_rows = cursor.fetchall()
    rows = [dict(row) for row in db_rows]
    
    conn.close()
    return rows

def update_doc_status(company_id, doc_name, action):
    """
    action: 'solicitado' (adiciona 30 dias), 'dispensado' (muda status)
    """
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    
    try:
        if action == "dispensado":
            sql = f"UPDATE companies SET {doc_name}_status = 'Dispensado', {doc_name}_date = NULL WHERE id = ?"
            cursor.execute(sql, (company_id,))
            
        elif action == "solicitado":
            # Busca data atual do documento para somar 30 dias
            cursor.execute(f"SELECT {doc_name}_date FROM companies WHERE id = ?", (company_id,))
            result = cursor.fetchone()
            current_date_str = result[0] if result else None
            
            if current_date_str:
                try:
                    dt = datetime.strptime(current_date_str, "%Y-%m-%d")
                    new_date = dt + timedelta(days=30)
                    new_date_str = new_date.strftime("%Y-%m-%d")
                    
                    sql = f"UPDATE companies SET {doc_name}_status = 'Solicitado', {doc_name}_date = ? WHERE id = ?"
                    cursor.execute(sql, (new_date_str, company_id))
                except ValueError:
                    # Se a data estiver inválida, apenas muda o status
                    sql = f"UPDATE companies SET {doc_name}_status = 'Solicitado' WHERE id = ?"
                    cursor.execute(sql, (company_id,))
            else:
                # Se não tem data, apenas marca como solicitado
                sql = f"UPDATE companies SET {doc_name}_status = 'Solicitado' WHERE id = ?"
                cursor.execute(sql, (company_id,))

        conn.commit()
        return True
    except Exception as e:
        print(f"Erro ao atualizar status: {e}")
        return False
    finally:
        conn.close()

def delete_company(company_id):
    """Remove uma empresa pelo ID"""
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    try:
        cursor.execute("DELETE FROM companies WHERE id = ?", (company_id,))
        conn.commit()
        return True
    except Exception as e:
        print(f"Erro ao deletar: {e}")
        return False
    finally:
        conn.close()

# Adicionado new_email nos parâmetros e na query
def update_company(company_id, new_cnpj, new_razao, new_email):
    """Atualiza dados cadastrais da empresa"""
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    try:
        cursor.execute("UPDATE companies SET cnpj = ?, razao_social = ?, email_cliente = ? WHERE id = ?", (new_cnpj, new_razao, new_email, company_id))
        conn.commit()
        return True
    except Exception as e:
        print(f"Erro update_company: {e}")
        return False
    finally:
        conn.close()

def update_doc_date(company_id, doc_name, new_date):
    """Atualiza a data manualmente e define status como Regular"""
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    try:
        sql = f"UPDATE companies SET {doc_name}_date = ?, {doc_name}_status = 'Regular' WHERE id = ?"
        cursor.execute(sql, (new_date, company_id))
        conn.commit()
        return True
    except Exception as e:
        print(f"Erro update_doc_date: {e}")
        return False
    finally:
        conn.close()

def import_companies_from_excel_fixed_cols(file_path):
    """
    Importa planilha baseada na posição fixa das colunas:
    A=CNPJ, B=Razão, C=E-mail, D=Certificado, E=Bombeiro, F=Localização, etc.
    """
    try:
        # Lê o Excel, considerando a linha 1 (índice 0) como cabeçalho
        df = pd.read_excel(file_path)
        
        # Mapeamento atualizado: Índice da Coluna (0-based) -> Chave do Banco
        # A=0 (CNPJ), B=1 (Razão), C=2 (E-mail) -> Tratados separadamente
        col_map = {
            3: "certificado_digital",  # Coluna D
            4: "alvara_bombeiro",      # Coluna E
            5: "alvara_localizacao",   # Coluna F
            6: "alvara_sanitario",     # Coluna G
            7: "tll",                  # Coluna H
            8: "tlp",                  # Coluna I
            9: "tff",                  # Coluna J
            10: "compete",             # Coluna K
            11: "termo_st",            # Coluna L
            12: "invest"               # Coluna M
        }

        count_ok = 0
        errors = []

        # Itera sobre as linhas
        for index, row in df.iterrows():
            try:
                # Pega CNPJ (Col A / índice 0) e Razão (Col B / índice 1)
                if len(row) < 2: continue # Linha inválida
                
                raw_cnpj = row.iloc[0]
                raw_razao = row.iloc[1]

                if pd.isna(raw_cnpj) or pd.isna(raw_razao):
                    continue
                
                cnpj = str(raw_cnpj).strip()
                razao = str(raw_razao).strip()
                
                if not cnpj: continue
                
                # Coleta o E-mail (Col C / índice 2), se existir
                email = ""
                if len(row) > 2 and not pd.isna(row.iloc[2]):
                    email = str(row.iloc[2]).strip()

                company_data = {
                    "cnpj": cnpj,
                    "razao_social": razao,
                    "email_cliente": email
                }

                # Processa as colunas de documentos (D até M)
                for col_idx, db_key in col_map.items():
                    # Verifica se a coluna existe na planilha
                    if col_idx < len(row):
                        val = row.iloc[col_idx]
                    else:
                        val = None

                    if pd.isna(val) or val == "":
                        continue
                    
                    val_str = str(val).strip()
                    
                    # Verifica "Dispensado"
                    if "dispensado" in val_str.lower():
                        company_data[f"{db_key}_status"] = "Dispensado"
                    else:
                        # Tenta processar como Data
                        try:
                            date_val = None
                            if isinstance(val, (pd.Timestamp, datetime)):
                                date_val = val.strftime("%Y-%m-%d")
                            else:
                                # Tenta formatos comuns
                                for fmt in ["%d/%m/%Y", "%d-%m-%Y", "%Y-%m-%d"]:
                                    try:
                                        dt = datetime.strptime(val_str, fmt)
                                        date_val = dt.strftime("%Y-%m-%d")
                                        break
                                    except: pass
                            
                            if date_val:
                                company_data[f"{db_key}_date"] = date_val
                        except:
                            pass # Ignora valor inválido

                # Salva no banco
                success, msg = add_company(company_data)
                if success:
                    count_ok += 1
                else:
                    errors.append(f"Linha {index+2} (CNPJ {cnpj}): {msg}")

            except Exception as e:
                errors.append(f"Erro fatal linha {index+2}: {str(e)}")

        return True, f"Sucesso: {count_ok} empresas importadas.", errors

    except Exception as e:
        return False, f"Erro ao ler arquivo: {str(e)}", []


# --- FUNÇÃO DE EXPORTAÇÃO PARA EXCEL ---
def export_companies_to_excel(companies, file_path):
    """
    Exporta a lista de empresas para um arquivo Excel com formatação visual
    (cabeçalho colorido, larguras ajustadas, bordas, etc).
    """
    import pandas as pd
    from datetime import datetime
    
    # Mapeamento exato das colunas solicitadas
    columns_map = {
        "certificado_digital": "Certificado Digital",
        "alvara_bombeiro": "Alvará Bombeiros",
        "alvara_localizacao": "Alvará Localização",
        "alvara_sanitario": "Alvará Sanitário",
        "tll": "TLL",
        "tlp": "TLP",
        "tff": "TFF",
        "compete": "COMPETE",
        "termo_st": "Termo ST",
        "invest": "INVEST"
    }

    data = []
    for comp in companies:
        # Adicionado o e-mail aqui para ele aparecer na planilha
        row = {
            "CNPJ": comp.get("cnpj", ""),
            "Razão Social": comp.get("razao_social", ""),
            "E-mail": comp.get("email_cliente", "")
        }

        for doc_key in columns_map.keys(): 
            col_name = columns_map[doc_key]
            status = comp.get(f"{doc_key}_status")
            date_val = comp.get(f"{doc_key}_date")

            if status == "Dispensado":
                row[col_name] = "Dispensado"
            elif date_val:
                try:
                    dt = datetime.strptime(date_val, "%Y-%m-%d")
                    row[col_name] = dt.strftime("%d/%m/%Y")
                except:
                    row[col_name] = date_val
            else:
                row[col_name] = ""

        data.append(row)

    df = pd.DataFrame(data)
    
    try:
        # 1. Salva o arquivo base usando o motor openpyxl
        df.to_excel(file_path, index=False, engine='openpyxl')
        
        # 2. Reabre o arquivo para aplicar a formatação visual
        import openpyxl
        from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
        
        wb = openpyxl.load_workbook(file_path)
        ws = wb.active
        
        # Estilos do Cabeçalho e Bordas
        header_fill = PatternFill(start_color="1F497D", end_color="1F497D", fill_type="solid") # Azul escuro
        header_font = Font(color="FFFFFF", bold=True)
        align_center = Alignment(horizontal="center", vertical="center")
        align_left = Alignment(horizontal="left", vertical="center")
        thin_border = Border(
            left=Side(style='thin'), right=Side(style='thin'), 
            top=Side(style='thin'), bottom=Side(style='thin')
        )
        
        # Formata o Cabeçalho (Linha 1)
        for cell in ws[1]:
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = align_center
            cell.border = thin_border
            
        # Formata as células de dados e ajusta a largura das colunas
        for col in ws.columns:
            max_length = 0
            column_letter = col[0].column_letter
            
            for cell in col:
                # Aplica bordas e alinhamentos nas linhas de dados
                if cell.row > 1:
                    cell.border = thin_border
                    # Mantém CNPJ, Razão Social e E-mail à esquerda, centraliza o resto (A, B e C)
                    if column_letter in ['A', 'B', 'C']: 
                        cell.alignment = align_left
                    else:
                        cell.alignment = align_center 
                        
                # Calcula o tamanho do texto para ajustar a largura
                try:
                    if len(str(cell.value)) > max_length:
                        max_length = len(str(cell.value))
                except:
                    pass
            
            ws.column_dimensions[column_letter].width = max_length + 3

        wb.save(file_path)
        
        return True, "Planilha gerada com formatação visual!"
        
    except ImportError:
        df.to_excel(file_path, index=False)
        return True, "Planilha gerada sem estilos (instale openpyxl para visual avançado)."
    except Exception as e:
        return False, f"Erro ao gerar planilha: {e}"