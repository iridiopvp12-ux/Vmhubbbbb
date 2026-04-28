import requests
import base64
import os

class SiegClient:
    def __init__(self, api_key, email):
        self.api_key = api_key
        self.email = email
        self.base_url = "https://api.sieg.com/api" 
        self.headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.api_key}"
        }

    def baixar_por_chave(self, chave, tipo_arquivo="xml"):
        # define a rota dependendo do tipo de arquivo
        if tipo_arquivo == "xml":
            endpoint = f"{self.base_url}/Download/Xml" 
        else:
            endpoint = f"{self.base_url}/Download/Pdf" 

        payload = {
            "Chaves": [chave], 
            "TipoXml": "NFe" 
        }
        
        # se o modelo for 57, ajusta pra CTe
        if len(chave) == 44 and chave[20:22] == '57':
             payload["TipoXml"] = "CTe"

        try:
            response = requests.post(endpoint, json=payload, headers=self.headers, timeout=10)
            if response.status_code == 200:
                dados = response.json()
                
                # pega o base64 de dentro do json de retorno
                if tipo_arquivo == "xml":
                    return dados.get('xmls', [{}])[0].get('xmlBase64')
                else:
                    return dados.get('pdfs', [{}])[0].get('pdfBase64')
            return None
            
        except Exception as e:
            print(f"Erro ao baixar {chave}: {e}")
            return None

    def salvar_arquivo(self, conteudo_b64, caminho_completo):
        if not conteudo_b64: 
            return False
            
        try:
            # decodifica e salva no disco
            bytes_data = base64.b64decode(conteudo_b64)
            with open(caminho_completo, "wb") as f:
                f.write(bytes_data)
            return True
        except:
            return False