import pandas as pd
import google.generativeai as genai

class SemanticNCMEngine:
    def __init__(self, api_key: str):
        self.api_key = api_key
        if self.api_key:
            genai.configure(api_key=self.api_key)
            self.model = genai.GenerativeModel(model_name="gemini-2.5-pro", generation_config={"temperature": 0.0})

    def check_semantics(self, df_itens: pd.DataFrame) -> list:
        # A implementação real pegaria amostras de DESC_PROD e NCM e bateria na IA.
        # Por hora, como os itens podem ser milhares, vamos apenas preparar o esqueleto.
        erros_semanticos = []
        if not self.api_key or df_itens.empty or 'DESC_PROD' not in df_itens.columns or 'NCM' not in df_itens.columns:
            return erros_semanticos

        # Simulação: "O LLM validaria aqui cruzando descrição vs NCM reportado"
        # Na versão completa, você agrupa itens únicos e envia no prompt em batch.
        return erros_semanticos

    def format_errors(self, erros_python: list, nome_bloco: str) -> str:
        if not erros_python:
            return f"Nenhum erro detetado nas operações de {nome_bloco}."
        
        if not self.api_key:
            return "\n".join(erros_python)

        str_erros_matematicos = "\n".join(erros_python)
        prompt = f"""
        Você é um formatador de Relatórios de Auditoria fiscal brasileira.
        O motor Python validou o bloco de {nome_bloco} e encontrou os seguintes erros:
        
        {str_erros_matematicos}

        Tarefa: Formate profissionalmente em bullet points. Mantenha as Chaves de Acesso visíveis.
        """
        try:
            response = self.model.generate_content(prompt)
            return response.text
        except Exception as e:
            return f"Erro na formatação da IA: {e}\n\nErros originais:\n{str_erros_matematicos}"
