import pandas as pd
import re
import json
from google import genai

CHAVE_API_GEMINI = "AIzaSyA-RrwFASLdPfed-x_Pmw9Js2_Xp1w-1Bw"
client = genai.Client(api_key=CHAVE_API_GEMINI)
MODELO_ID = "gemini-2.5-flash" 

def excel_col_to_int(col_str):
    num = 0
    for char in col_str.upper():
        if 'A' <= char <= 'Z':
            num = num * 26 + (ord(char) - ord('A') + 1)
    return num - 1

def limpar_valor(valor):
    if pd.isna(valor): return 0.0
    if isinstance(valor, (int, float)): return float(valor)
    v = str(valor).upper()
    v = re.sub(r'[A-Z\$R\s]', '', v)
    v = v.replace('.', '').replace(',', '.')
    try: return float(v)
    except: return 0.0

def limpar_nome(nome):
    if pd.isna(nome) or str(nome).strip() == "": return ""
    nome_str = str(nome).upper().strip()
    nome_str = re.sub(r'^[^A-ZÁÀÂÃÉÈÊÍÏÓÔÕÖÚÇÑ]+', '', nome_str)
    return " ".join(nome_str.split())

def conciliar_com_ia(dados_movimentos, dados_sistema):
    prompt = f"""
    Você é um auditor financeiro sênior. 
    Cruze os dados das duas listas abaixo e encontre as divergências de forma detalhada e analítica.

    LISTA A (Movimentos/Esperado):
    {dados_movimentos}

    LISTA B (Sistema/Processado):
    {dados_sistema}

    REGRAS DE AUDITORIA:
    1. Ignore diferenças sutis ou abreviações de nomes (ex: "João A Silva" = "João Antônio Silva").
    2. Identifique 3 cenários de divergência (campo 'status'):
       - "FALTA NO SISTEMA": Nome consta no Movimento, mas não existe no Sistema.
       - "SOBRA NO SISTEMA": Nome consta no Sistema, mas não existe no Movimento.
       - "DIFERENÇA DE VALOR": Nome bate, mas os valores são diferentes.
    3. No campo 'detalhe_problema', seja explícito e aponte a diferença matemática se houver.
    """

    try:
        response = client.models.generate_content(
            model=MODELO_ID, 
            contents=prompt,
            config={
                "response_mime_type": "application/json",
                "response_schema": {
                    "type": "OBJECT",
                    "properties": {
                        "divergencias": {
                            "type": "ARRAY",
                            "items": {
                                "type": "OBJECT",
                                "properties": {
                                    "nome": {"type": "STRING"},
                                    "valor_movimento": {"type": "NUMBER"},
                                    "valor_sistema": {"type": "NUMBER"},
                                    "status": {"type": "STRING"},
                                    "detalhe_problema": {"type": "STRING"}
                                }
                            }
                        },
                        "resumo": {
                            "type": "OBJECT",
                            "properties": {
                                "total_movimento": {"type": "NUMBER"},
                                "total_sistema": {"type": "NUMBER"},
                                "diferenca_total": {"type": "NUMBER"}
                            }
                        }
                    }
                }
            }
        )
        return json.loads(response.text)
    except Exception as e:
        print(f"Erro na comunicação com a IA: {e}")
        return None

def processar_conciliacao(path_mov, col_n_m, col_v_m, path_sis, col_n_s, col_v_s, path_saida):
    try:
        if path_mov.endswith('.xlsx'):
            df_mov_raw = pd.read_excel(path_mov, header=None)
        else:
            df_mov_raw = pd.read_csv(path_mov, header=None, sep=None, engine='python')

        if path_sis.endswith('.xlsx'):
            df_sis_raw = pd.read_excel(path_sis, header=None)
        else:
            df_sis_raw = pd.read_csv(path_sis, header=None, sep=None, engine='python')

        df_mov = df_mov_raw.iloc[:, [excel_col_to_int(col_n_m), excel_col_to_int(col_v_m)]].copy()
        df_sis = df_sis_raw.iloc[:, [excel_col_to_int(col_n_s), excel_col_to_int(col_v_s)]].copy()
        
        df_mov.columns = ['Nome', 'Valor']
        df_sis.columns = ['Nome', 'Valor']

        df_mov['Nome'] = df_mov['Nome'].apply(limpar_nome)
        df_mov['Valor'] = df_mov['Valor'].apply(limpar_valor)
        df_sis['Nome'] = df_sis['Nome'].apply(limpar_nome)
        df_sis['Valor'] = df_sis['Valor'].apply(limpar_valor)

        df_mov = df_mov[(df_mov['Nome'] != "") & (df_mov['Nome'] != "NOME")]
        df_sis = df_sis[(df_sis['Nome'] != "") & (df_sis['Nome'] != "NOME")]
        
        df_mov = df_mov.dropna(subset=['Nome'])
        df_sis = df_sis.dropna(subset=['Nome'])

        resultado = conciliar_com_ia(df_mov.to_string(index=False), df_sis.to_string(index=False))
        
        if not resultado: return False, "A IA não conseguiu processar os dados. Verifique a internet ou o modelo."

        df_erros = pd.DataFrame(resultado.get('divergencias', []))
        if not df_erros.empty:
            df_erros = df_erros[['nome', 'status', 'valor_movimento', 'valor_sistema', 'detalhe_problema']]
            df_erros.columns = ['Colaborador', 'Status', 'Valor Mov', 'Valor Sis', 'Análise']
        else:
            df_erros = pd.DataFrame([{"Mensagem": "Nenhuma divergência encontrada. Tudo bateu perfeitamente!"}])

        with pd.ExcelWriter(path_saida, engine='xlsxwriter') as writer:
            df_erros.to_excel(writer, sheet_name='Auditoria', startrow=5, index=False)
            ws = writer.sheets['Auditoria']
            workbook = writer.book
            
            fmt_header = workbook.add_format({'bold': True, 'bg_color': '#1F4E78', 'font_color': 'white', 'border': 1})
            fmt_moeda = workbook.add_format({'num_format': 'R$ #,##0.00', 'border': 1})
            fmt_titulo = workbook.add_format({'bold': True, 'font_size': 16, 'font_color': '#1F4E78'})
            
            ws.write('A1', 'Relatório de Auditoria VmHub', fmt_titulo)
            ws.write('A3', 'Total Mov:'); ws.write('B3', resultado['resumo']['total_movimento'], fmt_moeda)
            ws.write('A4', 'Total Sis:'); ws.write('B4', resultado['resumo']['total_sistema'], fmt_moeda)
            
            for col_num, value in enumerate(df_erros.columns.values):
                ws.write(5, col_num, value, fmt_header)
            
            ws.set_column('A:A', 35); ws.set_column('B:B', 25); ws.set_column('C:D', 15, fmt_moeda); ws.set_column('E:E', 60)

        return True, "Relatório gerado com sucesso!"
    except Exception as e:
        return False, f"Falha na leitura dos dados: {str(e)}"