import os
from datetime import datetime
import google.generativeai as genai
from fastapi import FastAPI, UploadFile, File, Form
from src.api.super_tools import SuperTools
from dotenv import load_dotenv
from src.config import GEMINI_API_KEY

load_dotenv()

app = FastAPI(title="VmHub Super Agent")

# Lista de ferramentas disponíveis para a IA
tools_list = [
    SuperTools.executar_sql,
    SuperTools.ler_arquivo,
    SuperTools.filtrar_sped,
    SuperTools.extrair_chaves_sped,
    SuperTools.consultar_dados_cnpj,
    SuperTools.gerar_planilha_dinamica, 
    SuperTools.listar_empresas_legalizacao, 
    SuperTools.adicionar_empresa_legalizacao,
    SuperTools.atualizar_status_documento_legalizacao, 
    SuperTools.deletar_empresa_legalizacao,
    SuperTools.iniciar_conciliacao_contabil, 
    SuperTools.resumo_conciliacao_contabil
]

API_KEY = GEMINI_API_KEY
model = None

if not API_KEY or API_KEY == "COLE_SUA_CHAVE_AQUI":
    print("AVISO: GEMINI_API_KEY não configurada corretamente no src/config.py.")
else:
    try:
        genai.configure(api_key=API_KEY)
        
        data_hoje = datetime.now().strftime("%d/%m/%Y")
        
        # Inicialização do modelo global (sem iniciar o chat ainda)
        model = genai.GenerativeModel(
            model_name="gemini-2.5-flash", # Versão recomendada para estabilidade e ferramentas
            tools=tools_list,
            system_instruction=f"""
            ATUAÇÃO: Você é a IA Central do Sistema VmHub. Você tem permissões de ROOT no sistema inteiro.

            CONTEXTO TEMPORAL:
            - A data de hoje é {data_hoje}.
            - IGNORE qualquer data padrão do seu sistema ou treinamento.
            - A data exata e incontestável de hoje será passada no início de CADA mensagem do usuário.
            
            CAPACIDADES E DIRETRIZES GERAIS:
            1. FISCAL e ADMIN: Ler arquivos, rodar SQL, filtrar SPEDs. Proatividade em erros de SQL.
            2. LEGALIZAÇÃO: Adicionar empresas, listar cadastros, atualizar status de documentos.
            3. CONTÁBIL: Iniciar conciliação contábil automatizada e consultar os resumos.

            DIRETRIZES DE RELATÓRIOS E CONSULTA DE CNPJ:
            - Se o usuário pedir para consultar APENAS UM CNPJ de forma rápida, use a ferramenta 'consultar_dados_cnpj'.
            - Se o usuário enviar uma LISTA DE CNPJs, pedir para filtrar várias empresas (ex: "apenas empresas do Simples", ou por CNAE), ou pedir colunas específicas (ex: "quero só a Razão Social e o Capital Social"), você OBRIGATORIAMENTE deve usar a ferramenta 'gerar_planilha_dinamica'.
            - Ao usar 'gerar_planilha_dinamica', preencha os parâmetros de forma inteligente: ative 'apenas_simples=True' se solicitado, passe o 'filtro_cnae' correto, e passe a lista exata de colunas desejadas no parâmetro 'colunas_desejadas'. Se não for pedido colunas específicas, deixe vazio para usar o padrão.
            """
        )
    except Exception as e:
        print(f"Erro ao configurar a SDK genai: {e}")
        model = None


@app.post("/agente")
async def conversar(mensagem: str = Form(...), arquivo: UploadFile = File(None)):
    """
    Endpoint principal para conversa com a IA.
    """
    if not model:
        return {"status": "erro", "detalhes": "Modelo de IA indisponível. Verifique a chave no config.py."}

    # =========================================================================
    # A MÁGICA ESTÁ AQUI: Cria uma sessão NOVA a cada requisição.
    # Isso impede a IA de "alucinar" com conversas e ferramentas do passado.
    # =========================================================================
    chat_session = model.start_chat(enable_automatic_function_calling=True)

    prompt = mensagem

    if arquivo:
        caminho_temp = os.path.join("temp_uploads", arquivo.filename)
        os.makedirs("temp_uploads", exist_ok=True)

        with open(caminho_temp, "wb") as f:
            f.write(await arquivo.read())

        prompt += f"\n\n[SISTEMA]: O usuário carregou o arquivo: {caminho_temp}. Analise-o se necessário para a resposta."

    try:
        response = chat_session.send_message(prompt)
        resp_text = getattr(response, 'text', str(response))

        return {
            "modelo_usado": "Gemini 2.5 Flash",
            "resposta_ia": resp_text
        }
    except Exception as e:
        return {"status": "erro", "detalhes": str(e)}