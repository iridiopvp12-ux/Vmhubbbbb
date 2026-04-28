import time
import os
import json
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
import google.generativeai as genai

class ExtratorPDFLogic:
    def __init__(self):
        # ⚠️ CHAVE DA API DO GOOGLE GEMINI
        self.api_key = "AIzaSyA-RrwFASLdPfed-x_Pmw9Js2_Xp1w-1Bw" 

    def processar_pdf(self, pdf_path, saida_path, log_func):
        """Integração Direta com a Inteligência Artificial do Google Gemini 1.5"""
        arquivo_gemini = None
        try:
            log_func("▶ ETAPA 1: Autenticando no Google Gemini...")
            
            # Configura a API
            genai.configure(api_key=self.api_key)

            log_func(" Fazendo upload do PDF")
            arquivo_gemini = genai.upload_file(pdf_path, mime_type="application/pdf")
            
            # Aguarda o Google processar o arquivo nos servidores deles
            log_func(" Preparando o documento (Pode levar alguns segundos)...")
            while arquivo_gemini.state.name == "PROCESSING":
                time.sleep(2)
                arquivo_gemini = genai.get_file(arquivo_gemini.name)
                
            if arquivo_gemini.state.name == "FAILED":
                return False, "Erro: O Google Gemini não conseguiu processar este PDF."

            log_func(" Lendo transações ")
            
            # Inicializa o modelo Flash (mais rápido e ideal para leitura de PDFs e tabelas)
            model = genai.GenerativeModel('gemini-2.5-flash')
            
            # O "Prompt Mágico" que dá a instrução rigorosa à IA
            prompt = """
            Você é um assistente financeiro corporativo especialista em extração de dados. 
            Leia este extrato bancário em PDF e extraia TODAS as transações financeiras.
            
            Regras rigorosas:
            1. IGNORE COMPLETAMENTE linhas de "Saldo do dia", "Saldo atual", "Saldo anterior".
            2. REMOVA números de protocolo gigantes (ex: 2248999790, 832726194) das descrições.
            3. O valor DEVE ser um número (float). Use sinal negativo (-) para saídas/débitos e positivo para entradas/créditos.
            4. Retorne EXATAMENTE e APENAS um array JSON válido, sem formatação markdown (```json), sem textos antes ou depois.
            
            Exemplo de saída exigida:
            [
              {"data": "30/04/2025", "desc": "Tarifa confirmacao Boleto de Luiz", "valor": -2.37},
              {"data": "30/04/2025", "desc": "Recebimento de cobranca de Luiz", "valor": 69.90}
            ]
            """
            
            response = model.generate_content([arquivo_gemini, prompt])
            texto_resposta = response.text.strip()
            
            # Limpeza de segurança caso a IA coloque blocos de formatação markdown
            if texto_resposta.startswith("```json"):
                texto_resposta = texto_resposta[7:]
            if texto_resposta.startswith("```"):
                texto_resposta = texto_resposta[3:]
            if texto_resposta.endswith("```"):
                texto_resposta = texto_resposta[:-3]
                
            texto_resposta = texto_resposta.strip()
            
            log_func("🔄 Processando os dados extraídos...")
            try:
                transacoes = json.loads(texto_resposta)
            except json.JSONDecodeError:
                log_func("⚠️ Erro ao decodificar a resposta da IA. Resposta bruta recebida:")
                log_func(texto_resposta[:200] + "...")
                return False, "A IA não retornou os dados no formato esperado."

            if not transacoes:
                return False, "Nenhuma transação encontrada pela IA."

            log_func(f"✅ IA localizou {len(transacoes)} transações limpas e precisas.")

            # ==========================================================
            # ETAPA 3: GERAR O EXCEL PADRÃO EMPRESARIAL
            # ==========================================================
            log_func("▶ ETAPA 3: Gerando e formatando a Planilha...")
            
            wb = openpyxl.Workbook()
            ws = wb.active
            ws.title = "Extrato Convertido"

            fonte_cabecalho = Font(bold=True, color="FFFFFF")
            fundo_cabecalho = PatternFill(start_color="326b9b", end_color="326b9b", fill_type="solid")
            alinhamento_centro = Alignment(horizontal="center", vertical="center")
            alinhamento_esquerda = Alignment(horizontal="left", vertical="center")
            borda_fina = Border(
                left=Side(style='thin'), right=Side(style='thin'),
                top=Side(style='thin'), bottom=Side(style='thin')
            )

            cabecalhos = ["DATA", "DESCRIÇÃO", "VALOR"]
            ws.append(cabecalhos)
            
            for col in range(1, 4):
                celula = ws.cell(row=1, column=col)
                celula.font = fonte_cabecalho
                celula.fill = fundo_cabecalho
                celula.alignment = alinhamento_centro
                celula.border = borda_fina

            linha_atual = 2
            
            for t in transacoes:
                # Segurança para garantir que o valor veio como float matemático
                try:
                    valor_float = float(t.get("valor", 0.0))
                except:
                    valor_float = 0.0

                desc = str(t.get("desc", "")).replace('«', '').replace('»', '').replace('*', '').strip()

                ws.append([t.get("data", ""), desc, valor_float])

                # Formatação
                ws.cell(row=linha_atual, column=1).alignment = alinhamento_centro
                ws.cell(row=linha_atual, column=1).border = borda_fina
                
                ws.cell(row=linha_atual, column=2).alignment = alinhamento_esquerda
                ws.cell(row=linha_atual, column=2).border = borda_fina
                
                cel_valor = ws.cell(row=linha_atual, column=3)
                cel_valor.number_format = '#,##0.00'
                cel_valor.alignment = alinhamento_centro
                cel_valor.border = borda_fina
                
                linha_atual += 1

            ws.column_dimensions['A'].width = 15
            ws.column_dimensions['B'].width = 85
            ws.column_dimensions['C'].width = 20

            ws.freeze_panes = 'A2'

            wb.save(saida_path)
            log_func(f"✅ Sucesso! Planilha gerada")
            
            return True, f"Processo concluído! {len(transacoes)} transações extraídas."
            
        except Exception as e:
            return False, f"Erro no processamento: {str(e)}"
            
        finally:
            # Segurança: Manda o Google apagar o PDF do cérebro deles após ler
            if arquivo_gemini:
                try:
                    genai.delete_file(arquivo_gemini.name)
                    log_func("🧹 Arquivo excluído dos servidores do Google por segurança.")
                except:
                    pass