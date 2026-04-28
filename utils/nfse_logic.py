import os
import xml.etree.ElementTree as ET
import pandas as pd
from fpdf import FPDF

class NfseLogic:
    def formatar_moeda(self, valor):
        try:
            return f"{float(valor):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
        except:
            return "0,00"

    def extrair_dados_sped(self, caminho_xml):
        try:
            tree = ET.parse(caminho_xml)
            root = tree.getroot()
            ns = {'ns': 'http://www.sped.fazenda.gov.br/nfse'}
            
            def find_t(xpath):
                node = root.find(xpath, ns)
                return node.text if node is not None else ""

            v_servico = find_t(".//ns:vServ") or "0"
            valor_iss = float(v_servico) * 0.02 # Baseado no seu padrão de 2%
            
            data_emi = find_t(".//ns:dhEmi")
            emissao = f"{data_emi[8:10]}/{data_emi[5:7]}/{data_emi[0:4]}" if data_emi else ""
            
            comp_raw = find_t(".//ns:dCompet")
            compet_nota = f"{comp_raw[5:7]}/{comp_raw[0:4]}" if comp_raw else ""

            return {
                "prestador_info": f"Prestador: 0023162 - {find_t('.//ns:emit/ns:CNPJ')} - {find_t('.//ns:emit/ns:xNome')}",
                "competencia_global": compet_nota,
                "NFSE": find_t(".//ns:nNFSe"),
                "COMPET": compet_nota,
                "TOMADOR": f"{find_t('.//ns:toma/ns:CNPJ')} - {find_t('.//ns:toma/ns:xNome')}",
                "EMISSÃO": emissao,
                "CÓDIGO SERVIÇO": f"{find_t('.//ns:serv/ns:cServ/ns:cTribNac')} (2.00%)",
                "VALOR SERVIÇO": self.formatar_moeda(v_servico),
                "DESCONTO": "0,00",
                "BASE DE CALCULO": self.formatar_moeda(v_servico),
                "VALOR ISS": self.formatar_moeda(valor_iss),
                "PRESTADOR MUNICIPIO": "Sim",
                "RETIDO": "Não",
                "REGIME TRIBUTAÇÃO": "Microempresa Municipal",
                "SIMPLES": "Sim",
                "SITUAÇÃO": "Ativa"
            }
        except:
            return None

    def generate_pdf_report(self, pasta_xml, caminho_saida=None):
        # Correção: Se não receber o caminho de saída, define um padrão na própria pasta
        if caminho_saida is None:
            caminho_saida = os.path.join(pasta_xml, "relatorio_notas.pdf")

        arquivos = [f for f in os.listdir(pasta_xml) if f.lower().endswith(".xml")]
        dados_lista = []
        p_header, c_header = "Não identificado", ""

        for arq in arquivos:
            info = self.extrair_dados_sped(os.path.join(pasta_xml, arq))
            if info:
                p_header = info['prestador_info']
                c_header = info['competencia_global']
                linha = {k: v for k, v in info.items() if k not in ['prestador_info', 'competencia_global']}
                dados_lista.append(linha)

        if not dados_lista:
            return False, "Nenhum dado extraído dos XMLs."

        class PDF(FPDF):
            def header(self):
                self.set_font("Arial", "B", 10)
                self.cell(0, 5, p_header, ln=True)
                self.cell(0, 5, f"Competência: {c_header}", ln=True)
                self.ln(4)
                self.set_fill_color(240, 240, 240)
                self.set_font("Arial", "B", 5.5)
                l = [10, 12, 55, 18, 18, 18, 12, 18, 14, 15, 10, 25, 10, 12]
                cols = ["NFSe", "Compet.", "Tomador", "Emissão", "Cód. Serv.", "Valor Serv.", "Desc.", "Base Calc.", "Valor ISS", "Prest. Mun.", "Ret.", "Regime", "Simples", "Sit."]
                for i, col in enumerate(cols):
                    self.cell(l[i], 7, col, border='TB', align="C", fill=True)
                self.ln()

        pdf = PDF(orientation="L", unit="mm", format="A4")
        pdf.add_page()
        pdf.set_font("Arial", "", 5.5)
        larguras = [10, 12, 55, 18, 18, 18, 12, 18, 14, 15, 10, 25, 10, 12]

        for linha in dados_lista:
            for i, valor in enumerate(linha.values()):
                pdf.cell(larguras[i], 6, str(valor)[:45], border=0, align="C")
            pdf.ln()

        pdf.output(caminho_saida)
        return True, caminho_saida