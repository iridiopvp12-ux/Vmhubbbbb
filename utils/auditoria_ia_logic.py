import os
import json
import time
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment
from google import genai

# Configurações Globais
CHAVE_API = "AIzaSyA-RrwFASLdPfed-x_Pmw9Js2_Xp1w-1Bw" 
cliente_ia = genai.Client(api_key=CHAVE_API)
UF_EMPRESA = "ES"  # Define o estado da empresa tomadora para a regra do CFOP

BASE_CNPJ = {
    "00105063000102": {"razao": "SOLVIS INDUSTRIA E COMERCIO DE ELETRONICOS LTDA", "uf": "PR", "cidade": "CURITIBA", "endereco": "R DESEMBARGADOR WESTPHALEN", "cod_serv": "179"},
    "30877628000130": {"razao": "DANIELLA HOFFMAM ANTUNES BENICIO", "uf": "ES", "cidade": "NOVA VENECIA", "endereco": "R ALEGRIA", "cod_serv": "179"},
    "54090954000161": {"razao": "CAFFEU E THOMAZ DISTRIBUIDORA DE PECAS LTDA", "uf": "ES", "cidade": "SÃO MATEUS", "endereco": "R BOLIVIA", "cod_serv": "176"},
    "27320715000188": {"razao": "HOTEL SUPER - ECONOMICO LTDA", "uf": "ES", "cidade": "SERRA", "endereco": "MARIA DELUNARDO TRANCOSO", "cod_serv": "184"},
    "06967257000101": {"razao": "CMTL CLINICA DE MEDICINA DO TRABALHO DE LINHARES LTDA", "uf": "ES", "cidade": "LINHARES", "endereco": "AV VITORIA", "cod_serv": "198"},
    "27969405000199": {"razao": "GLEBER BRUNO DA SILVA ME", "uf": "ES", "cidade": "SÃO MATEUS", "endereco": "ROD. OTHOVARINO DUARTE SANTOS", "cod_serv": "179"},
    "52038991000103": {"razao": "MAB SERVICOS LTDA", "uf": "ES", "cidade": "SÃO MATEUS", "endereco": "R PIAU", "cod_serv": "179"},
    "09548648000171": {"razao": "VIP CONSULTORIA EM INFORMATICA LTDA", "uf": "ES", "cidade": "SÃO MATEUS", "endereco": "R DR ARLINDO SODRE", "cod_serv": "179"},
    "32873048000281": {"razao": "POPE SUPORTE EM INFORMATICA LTDA", "uf": "ES", "cidade": "VILA VELHA", "endereco": "R GERÂNIO", "cod_serv": "179"},
    "34177449000141": {"razao": "INDEXMED TECNOLOGIA LTDA", "uf": "SP", "cidade": "SÃO PAULO", "endereco": "AV ENG LUIZ CARLOS BERRINI", "cod_serv": "179"},
    "47120877000180": {"razao": "MARCELAO SERVIÇOS E MAQUINAS LTDA", "uf": "ES", "cidade": "SÃO MATEUS", "endereco": "ROD. OTHOVARINO DUARTE SANTOS", "cod_serv": "176"},
    "47866934000174": {"razao": "TICKET SERVIÇOS AS", "uf": "SP", "cidade": "SÃO PAULO", "endereco": "AV DRA RUTH CARDOSO", "cod_serv": "181"},
    "63554067000198": {"razao": "HAPVIDA ASSISTENCIA MEDICA S.A", "uf": "CE", "cidade": "FORTALEZA", "endereco": "AV HERACLITO GRACA", "cod_serv": "183"},
    "39814835000463": {"razao": "PNEUMAX LTDA", "uf": "ES", "cidade": "SÃO MATEUS", "endereco": "ROD. ANEL BR 101 NORTE", "cod_serv": "176"},
    "36462778000160": {"razao": "ALTERDATA TECNOLOGIA EM INFORMATICA LTDA", "uf": "RJ", "cidade": "TERESOPOLIS", "endereco": "R PREFEITO SEBASTIÃO TEIXEIRA", "cod_serv": "179"},
    "36420073000180": {"razao": "AURISELL-SERVICOS E COMERCIO LTDA", "uf": "ES", "cidade": "JARDIM CAMBURI", "endereco": "AUGUSTO EMILIO ESTELITA LINS", "cod_serv": "179"},
    "51016243000159": {"razao": "JRG MECANICA DIESEK LTDA", "uf": "RJ", "cidade": "CAMPOS DOS GOYTACAZES", "endereco": "JOAO FULCHI", "cod_serv": "176"},
    "50884703000106": {"razao": "GR DISTRIBUIDORA DE EQUIPAMENTOS CONTRA ICENDIOLTDA", "uf": "RJ", "cidade": "CAMPOS DOS GOYTACAZES", "endereco": "CONSTATINO ESCOCARD", "cod_serv": "176"},
    "50855254000160": {"razao": "BRUNO ALVES RIBEIRO", "uf": "RJ", "cidade": "BOM JESUS DO ITABAPOANA", "endereco": "MARIA CHAVES,50, SANTA TEREZINHA", "cod_serv": "179"},
    "51885825000171": {"razao": "YAGO CARDOSO RANGEL CORREA", "uf": "RJ", "cidade": "CAMPOS DOS GOYTACAZES", "endereco": "DOMINGOS ADRETTE,29,PARQUE CALIFORNIA", "cod_serv": "179"},
    "39237847000120": {"razao": "CASA DO CARIMBRO DE CAMPOS LTDA ME", "uf": "RJ", "cidade": "CAMPOS DOS GOYTACAZES", "endereco": "ALBERTO TORRES, CENTRO", "cod_serv": "179"},
    "46555381000176": {"razao": "MMM PACHECO BERNARDO", "uf": "RJ", "cidade": "SANTO AMARO DE CAMPOS", "endereco": "999 TODOS", "cod_serv": "184"},
    "14102211000140": {"razao": "J. P. TSUCH LTDA", "uf": "RJ", "cidade": "ITABORAI", "endereco": "R ALBERTO AZEVEDO", "cod_serv": "184"},
    "48194063000152": {"razao": "FOX SEVIÇOS DE MANUTENÇÃO, CONSTRUCOES, TREINAMENTO E ENGENHARIA", "uf": "RJ", "cidade": "MACAE", "endereco": "RUA. TEXEIRA DE GOUVEIA", "cod_serv": "179"},
    "27008911000111": {"razao": "HOTEL PORTUGAL LTDA", "uf": "RJ", "cidade": "MACAE", "endereco": "RUA SILVA JARDIM", "cod_serv": "184"},
    "53628347000140": {"razao": "GMS SILVA SERVIÇOS E COMERCIO LTDA", "uf": "RJ", "cidade": "CAMPOS DOS GOYTACAZES", "endereco": "RUA TENENTE-CORONEL CARDOSO", "cod_serv": "189"},
    "41853155000158": {"razao": "ECO TEC SERVIÇOS TECNICOS ESPECIALIZADOS LTDA", "uf": "RJ", "cidade": "CAMPOS DOS GOYTACAZES", "endereco": "DOUTOR ABELARDO DE MELO", "cod_serv": "179"},
    "30417661000188": {"razao": "UNIMED DO NORTE FUMINENSE - COOPERATIVA DE T.MEDICO", "uf": "RJ", "cidade": "ITAPERUNA", "endereco": "RUA DEZ DE MAIO", "cod_serv": "183"},
    "45632677000180": {"razao": "DS DUARTE AUTO SOCORRO LTDA", "uf": "RJ", "cidade": "CAMPOS DOS GOYTACAZES", "endereco": "CARLOS ALBERTO CHEBABE", "cod_serv": "176"},
    "40294225000112": {"razao": "UNIMED DO NORTE FUMINENSE - COOPERATIVA DE T.MEDICO", "uf": "RJ", "cidade": "CAMPOS DOS GOYTACAZES", "endereco": "TENENTE CORONEL CARDOSO", "cod_serv": "183"},
    "30216386000134": {"razao": "IMOBILIARIA ANCHIETA LTDA", "uf": "RJ", "cidade": "CABO FRIO", "endereco": "TEIXEIRA E SOUZA", "cod_serv": "184"},
    "15627440000140": {"razao": "ECO SERVIÇOS AMBIENTE E SAUDE PUBLICA LTDA", "uf": "RJ", "cidade": "ITAPERUNA", "endereco": "RUA MOZART BASTOS SOARES", "cod_serv": "179"},
    "15175998000132": {"razao": "SAPIENSIA DESENVOLVIMENTO DE TECNOLOGIAS LTDA", "uf": "RJ", "cidade": "MACAE", "endereco": "RUA. MINISTRO SALGADO FILHO", "cod_serv": "179"},
    "59544982000125": {"razao": "HOTEL POUSADA RIOCENTRO LTDA", "uf": "RJ", "cidade": "RIO DE JANEIRO", "endereco": "DOS BANDEIRANTES", "cod_serv": "184"},
    "23192865000100": {"razao": "VICTOR AMADEU SOCIEDADE DE ADVOGADOS", "uf": "RJ", "cidade": "MACAE", "endereco": "RUA DOUTOR LUIZ BELLEGARD", "cod_serv": "179"},
    "13789830000191": {"razao": "R MONTEIRO DE CARVALHO LTDA", "uf": "RJ", "cidade": "CAMPOS DOS GOYTACAZES", "endereco": "PROFESSORA CARMEN CARNEIRO", "cod_serv": "189"},
    "43551388000121": {"razao": "PAI&FILHOS PECAS E ACESSORIOS PARA AUTO LTDA", "uf": "RJ", "cidade": "SILVA CUNHA", "endereco": "RUA ITAPORANGA", "cod_serv": "176"},
    "31925548000176": {"razao": "GRUPO HOSPITALAR DO RIO DE JANEIRO LTDA", "uf": "RJ", "cidade": "RIO DE JANEIRO", "endereco": "PRESIDENTE VARGAS", "cod_serv": "183"},
    "30545170000112": {"razao": "JR TANGUA SERVIÇOS AUTOMATICOS LTDA", "uf": "RJ", "cidade": "TANGUA", "endereco": "JOSE QUINTILIANO DA LUZ", "cod_serv": "176"},
    "09295925000505": {"razao": "ASPEN COMERCIO E SERVICOS DE AUTOMOVEIS LTDA", "uf": "RJ", "cidade": "CAMPOS DOS GOYTACAZES", "endereco": "RUA ALBERTO LAMEGO", "cod_serv": "443"},
    "19454508000198": {"razao": "TECNOREEFER REFRIGERAÇÃO E LOCAÇÃO EIRELI", "uf": "RJ", "cidade": "MACAE", "endereco": "RUA DJANIR MENDES DOS SANTOS", "cod_serv": "174"},
    "39898952000100": {"razao": "RECAUCHUTADORA BR CAMPOS LTDA", "uf": "RJ", "cidade": "CAMPOS DOS GOYTACAZES", "endereco": "999 CARLOS ALBERTO CHABABE", "cod_serv": "176"},
    "14860427000174": {"razao": "CLINICA EXCELLENCE MEDICINA DO TRABALHO LTDA", "uf": "ES", "cidade": "SÃO MATEUS", "endereco": "RUA DOUTOR ARLINDO SODRE", "cod_serv": "425"},
    "10412238000188": {"razao": "BARCELOS E CORTEZE EMPREENDIMENTOS LTDA", "uf": "RJ", "cidade": "NITEROI", "endereco": "MAESTRO FELICIO TOLEDO", "cod_serv": "425"},
    "08436839000189": {"razao": "FORTE TELECOM LTDA", "uf": "RJ", "cidade": "CAMPOS DOS GOYTACAZES", "endereco": "GESTÃO MACHADO", "cod_serv": "179"},
    "62634438000189": {"razao": "LVN SOLUCOES LTDA", "uf": "RJ", "cidade": "BOM JESUS DO ITABAPOANA", "endereco": "INAH BORGES JUNGER", "cod_serv": "179"},
    "18965860000125": {"razao": "WR ALMEIDA AUTO ELETRICA LTDA", "uf": "RJ", "cidade": "CAMPOS DOS GOYTACAZES", "endereco": "OITO", "cod_serv": "176"},
    "20644731000187": {"razao": "SENIOR TREINAMENTO E GESTÃO LTDA", "uf": "RJ", "cidade": "MACAE", "endereco": "R DOUTOR BUENO", "cod_serv": "179"},
    "25454159000107": {"razao": "HSE QUALITY CONSULTORIA E ENGENHARIA LTDA", "uf": "ES", "cidade": "SÃO MATEUS", "endereco": "R ANA PLACIDO PIROLA", "cod_serv": "179"},
    "29309127000179": {"razao": "AMIL ASSISTENCIA MEDICA INTERNACIONAL AS", "uf": "SP", "cidade": "SÃO PAULO", "endereco": "AV DOUTOR CHUCRI ZAIDAN", "cod_serv": "183"},
    "04927092000291": {"razao": "CETAN - CENTRO TECNOLOGICO DE ANALISES LTDA EPP", "uf": "ES", "cidade": "VILA VELHA", "endereco": "R CASTELO BRANCO", "cod_serv": "425"},
    "45109526000142": {"razao": "JB TREINAMENTOS DGR LTDA", "uf": "SP", "cidade": "GUARULHOS", "endereco": "AV SALGADO FILHO", "cod_serv": "179"},
    "55306713000170": {"razao": "JOSIANE RAMOS", "uf": "RJ", "cidade": "CAMPOS DOS GOYTACAZES", "endereco": "CARLOS ALBERTO CHEBABE", "cod_serv": "176"},
    "07537311000133": {"razao": "TIBAN CONSULTORIA E SERVIÇOS LTDA - ME", "uf": "BA", "cidade": "LAURO DE FREITAS", "endereco": "R ROMUALDO DE BRITO", "cod_serv": "179"},
    "43396015000123": {"razao": "SAMANTA BARROS ROSA", "uf": "RJ", "cidade": "CAMPOS DOS GOYTACAZES", "endereco": "G, 28, CODIM", "cod_serv": "176"},
    "01135999000491": {"razao": "PODIUM VEICULOS LTDA - CAMPOS", "uf": "RJ", "cidade": "CAMPOS DOS GOYTACAZES", "endereco": "AV SILVIO BASTOS TAVARES", "cod_serv": "443"},
    "36638107000107": {"razao": "BELYRIO COMUNICAÇÃO VISUAL LTDA", "uf": "ES", "cidade": "SÃO MATEUS", "endereco": "R JOAO BENTO SILVARES", "cod_serv": "179"},
    "21054178000195": {"razao": "C A S BARRETO INSTALAÇÃO E MANUTENÇÃO ME", "uf": "RJ", "cidade": "CAMPOS DOS GOYTACAZES", "endereco": "PROFESSORA CARMEN CARNEIRO", "cod_serv": "179"},
    "35830868000101": {"razao": "UNIMED DE MACAE COOPERATIVA DE ASSISTENCIA À SAUDE", "uf": "RJ", "cidade": "MACAE", "endereco": "R EUZEBIO DE QUEIROZ", "cod_serv": "183"},
    "58119199000151": {"razao": "ODONTOPREV S/A", "uf": "SP", "cidade": "BARUERI", "endereco": "SITIO TAMBORE", "cod_serv": "183"},
    "12240018000140": {"razao": "SOCIETA MEDITERRANEA CERTIFICAZIONI DO BRASIL LTDA ME", "uf": "SP", "cidade": "SANTO ANDRE", "endereco": "PRAÇA DO CARMO", "cod_serv": "179"},
    "29077646000159": {"razao": "TOP SAUDE DE RIO DAS OUTRAS CLINIICA MEDICA E LABORATORIO LTDA", "uf": "RJ", "cidade": "RIO DAS OSTRAS", "endereco": "R RAUL DE OLIVEIRA RODRIGUES", "cod_serv": "198"},
    "57550876000129": {"razao": "CAVERNA DO DRAGÃO I HOSPEDAGEM E TURISMO LTDA", "uf": "RJ", "cidade": "RIO DE JANEIRO", "endereco": "DOS BANDEIRANTES", "cod_serv": "184"},
    "32274284000109": {"razao": "FORNECEDORA ALIMENTICIA JOSEMEL LTDA", "uf": "RJ", "cidade": "RIO DE JANEIRO", "endereco": "RIO DE JANEIRO", "cod_serv": "179"},
    "59867423000156": {"razao": "LABORATORIO  DE METROLOGIA DE CAMPOS DOS GOYTACAZES LTDA", "uf": "RJ", "cidade": "CAMPOS DOS GOYTACAZES", "endereco": "RIO DE JANEIRO", "cod_serv": "179"},
    "24451963000170": {"razao": "C.R. RAMALHO G. PINTO SERVICOS E NEGOCIOS", "uf": "RJ", "cidade": "AV DUQUE DE CAXIAS", "endereco": "RIO DE JANEIRO", "cod_serv": "179"},
    "07934338000160": {"razao": "H.P ALVARENÇA & ALVERENGA LTDA", "uf": "RJ", "cidade": "OSWALDO BARCELOS DE ANDRADE", "endereco": "RIO DE JANEIRO", "cod_serv": "179"},
    "39249226000166": {"razao": "F N A REFRIGERAÇÃO LTDA", "uf": "RJ", "cidade": "CAMPOS DOS GOYTACAZES", "endereco": "RIO DE JANEIRO", "cod_serv": "176"},
    "16384569000138": {"razao": "PRE SAL CURSOS FORMAÇÃO PROFISSIONAL LTDA ME", "uf": "RJ", "cidade": "CAMPOS DOS GOYTACAZES", "endereco": "RIO DE JANEIRO", "cod_serv": "179"},
    "40294225000112": {"razao": "UNIMED DE CAMPOS COOPERATIVA DE TRABALHO", "uf": "RJ", "cidade": "CAMPOS DOS GOYTACAZES", "endereco": "RIO DE JANEIRO", "cod_serv": "183"},
    "34736879000156": {"razao": "FELIPE CRISPIM DE SOUZA", "uf": "RJ", "cidade": "CAMPOS DOS GOYTACAZES", "endereco": "RIO DE JANEIRO", "cod_serv": "176"},
    "33228024002448": {"razao": "WLM PARTICIPAÇOES E COMERCIO DE MAQUINAS E VEICULOS S.A", "uf": "RJ", "cidade": "CAMPOS DOS GOYTACAZES", "endereco": "RIO DE JANEIRO", "cod_serv": "176"},
    "57551297000109": {"razao": "CAVERNA DO DRAGAO II HOSPEDAGEM E TURISMO LTDA", "uf": "RJ", "cidade": "RIO DE JANEIRO", "endereco": "RIO DE JANEIRO", "cod_serv": "184"},
    "05146182000127": {"razao": "LIMA & ABREU COMERCIOS E SERVIÇOS GRAFICOS LTDA", "uf": "RJ", "cidade": "CAMPOS DOS GOYTACAZES", "endereco": "RIO DE JANEIRO", "cod_serv": "179"},
    "02846220000166": {"razao": "CLAUDIO'S BOM JARDIM AUTO PEÇAS LTDA", "uf": "RJ", "cidade": "BOM JARDIM", "endereco": "ROD PRESIDENTE JOÃO GOULART", "cod_serv": "189"},
    "03627408000186": {"razao": "POSTO DE MOLAS SHALLON LTDA ME", "uf": "RJ", "cidade": "CAMPOS DOS GOYTACAZES", "endereco": "CARLOS ALBERTO CHEBABE", "cod_serv": "176"},
    "35356454000184": {"razao": "VALTER ANTONIO ALVES MACIEL", "uf": "RJ", "cidade": "CAMPOS DOS GOYTACAZES", "endereco": "SENADOR JOSÉ CARLOS PEREIRA PINTO", "cod_serv": "176"},
    "63824446000150": {"razao": "GIOVANA SILVA CRUZ SARTORI", "uf": "ES", "cidade": "CACHOEIRO DE ITAPEMIRIM", "endereco": "DOMINGOS FABRIS", "cod_serv": "176"},
    "18985999000130": {"razao": "AIRPORT TRAINING SERVIÇOS AUXILIARES DE TRANSPORTE AEREO LTDA", "uf": "RJ", "cidade": "RIO DE JANEIRO", "endereco": "NELSON CARDOSO", "cod_serv": "179"},
    "08238299000129": {"razao": "CONTROLID INDUSTRIA, COMERCIO DE HARDWARE E SERVIÇOS DE TECNO", "uf": "SP", "cidade": "SÃO PAULO", "endereco": "R HUNGRIA", "cod_serv": "449"},
    "05152630000103": {"razao": "CARDAN GUARUS COMERCIAL DE PEÇAS LTDA ME", "uf": "RJ", "cidade": "CAMPOS DOS GOYTACAZES", "endereco": "CARLOS ALBERTO CHEBABE", "cod_serv": "176"},
    "51655851000103": {"razao": "M.C.A COMERCIO E SERVIÇOS DE MANUTENÇÃO MECANICA LTDA", "uf": "RJ", "cidade": "CAMPOS DOS GOYTACAZES", "endereco": "PROFESSORA CARMEN CARNEIRO", "cod_serv": "176"},
    "31076673000159": {"razao": "LAIZ APARECIDA RIBEIRO DE SOUZA", "uf": "RJ", "cidade": "CAMPOS DOS GOYTACAZES", "endereco": "CARLOS ALBERTO CHEBABE", "cod_serv": "176"},
    "05148444000192": {"razao": "FUTURA PLOTAGEM E DESENHO TECNICO LTDA", "uf": "RJ", "cidade": "CAMPOS DOS GOYTACAZES", "endereco": "DOUTOR OLIVEIRA BOTELHO", "cod_serv": "179"},
    "21875704000188": {"razao": "J. R. COMERCIO E SERVIÇOS DE RADIADORES LTDA", "uf": "RJ", "cidade": "MACAE", "endereco": "R ESPIRITO SANTO", "cod_serv": "176"},
    "39531199000462": {"razao": "RECREIO VEICULOS S A", "uf": "RJ", "cidade": "CAMPOS DOS GOYTACAZES", "endereco": "SANTISSIMO SALVADOR", "cod_serv": "176"},
    "09423532000106": {"razao": "COMERCIO KM 101 DE PNEUS LTDA", "uf": "RJ", "cidade": "CAMPOS DOS GOYTACAZES", "endereco": "AV CARLOS ALBERTO CHEBABE", "cod_serv": "176"},
    "09014811000116": {"razao": "P S CONSULTORIA MEDICA PERICIAL LTDA", "uf": "RJ", "cidade": "RIO DE JANEIRO", "endereco": "NOSSA SENHORA DE COPACABANA", "cod_serv": "198"},
    "57551340000128": {"razao": "CAVERNA DO DRAGAO II HOSPEDAGEM E TURISMO LTDA", "uf": "RJ", "cidade": "RIO DE JANEIRO", "endereco": "DOS BANDEIRANTES", "cod_serv": "184"},
    "12539389000127": {"razao": "VITOR VINICIUS DE MOURA", "uf": "RJ", "cidade": "RIO DE JANEIRO", "endereco": "HENRI DUNANT", "cod_serv": "179"},
    "20498199000137": {"razao": "BR 101 CAMPOS PNEUS LTDA", "uf": "RJ", "cidade": "CAMPOS DOS GOYTACAZES", "endereco": "CARLOS ALBERTO CHEBABE", "cod_serv": "176"},
    "60984885000132": {"razao": "THALIS FERREIRA TOMAZ", "uf": "RJ", "cidade": "CAMPOS DOS GOYTACAZES", "endereco": "ROD CAMPOS-ITAPERUNA", "cod_serv": "174"},
    "58027077000135": {"razao": "FABRINI SERVIÇOS ESPECIALIZADOS LTDA", "uf": "RJ", "cidade": "CAMPOS DOS GOYTACAZES", "endereco": "AV CARLOS ALBERTO CHEBABE", "cod_serv": "176"},
    "65375565000107": {"razao": "GREYSON OLIVEIRA SOARES", "uf": "RJ", "cidade": "CAMPOS DOS GOYTACAZES", "endereco": "AV PRESIDENTE VARGAS", "cod_serv": "174"}
}

def formatar_moeda(valor):
    """Garante que a saída no TXT tenha a mesma formatação do exemplo."""
    v_str = str(valor).replace('.', ',')
    if v_str.endswith(',0'):
        return v_str[:-2]
    return v_str

def extrair_dados_nfse_com_ia(caminho_pdf, log_func):
    try:
        log_func("[SISTEMA] Fazendo upload do PDF para a IA analisar...", "blue")
        arquivo_pdf = cliente_ia.files.upload(file=caminho_pdf)
        
        while str(arquivo_pdf.state) == "PROCESSING" or (hasattr(arquivo_pdf.state, 'name') and arquivo_pdf.state.name == "PROCESSING"):
            arquivo_pdf = cliente_ia.files.get(name=arquivo_pdf.name)
            time.sleep(1)
            
        if str(arquivo_pdf.state) == "FAILED" or (hasattr(arquivo_pdf.state, 'name') and arquivo_pdf.state.name == "FAILED"):
            log_func("❌ Erro: O Gemini falhou ao processar o arquivo PDF.", "red")
            return None

        log_func("[IA] Auditando: cruzando a tabela resumo com o corpo das notas...", "orange")

        prompt = """Você é um assistente de auditoria fiscal. Analise este documento PDF.
O documento pode conter uma "Tabela de Resumo" e/ou "Notas Fiscais de Serviço" detalhadas.
Sua tarefa:
1. Extraia os dados das notas fiscais.
2. REGRA DE OURO 1 (PDF SÓ COM RESUMO): Se o PDF contiver APENAS a tabela de resumo (sem as páginas detalhadas das notas), aceite os dados do resumo como corretos e coloque TODAS as notas em "notas_validadas".
3. REGRA DE OURO 2 (DIVERGÊNCIAS): SÓ classifique uma nota como "divergencia" se você tiver o Resumo E a Nota Detalhada da mesma operação e os valores/números NÃO baterem.
4. DADOS AUSENTES: Se não encontrar o CNPJ, UF ou retenções (IR, PIS, COFINS, CSLL), deixe vazio ("") ou zerado (0.0) e coloque a nota em "notas_validadas" normalmente. O sistema cuidará disso.

Retorne EXATAMENTE um objeto JSON com esta estrutura:
{
  "notas_validadas": [
    {
      "cnpj": "string (apenas numeros)",
      "data_entrada": "DD/MM/AAAA",
      "data_emissao": "DD/MM/AAAA",
      "num_nota": "string",
      "valor": 1500.50,
      "fornecedor": "string",
      "uf_prestador": "string (SIGLA com exatas 2 letras, ex: ES, RJ, SP)",
      "retencao_ir": 0.0,
      "retencao_pis": 0.0,
      "retencao_cofins": 0.0,
      "retencao_csll": 0.0
    }
  ],
  "divergencias": [
    {
      "cnpj": "string (apenas numeros)",
      "data_emissao": "DD/MM/AAAA",
      "num_nota": "string (ou null)",
      "fornecedor": "string",
      "motivo": "Ex: Valor divergente entre resumo e detalhe",
      "valor": 1500.50,
      "uf_prestador": "string (SIGLA com exatas 2 letras, ex: ES, RJ, SP)",
      "retencao_ir": 0.0,
      "retencao_pis": 0.0,
      "retencao_cofins": 0.0,
      "retencao_csll": 0.0
    }
  ]
}
Responda APENAS com o JSON válido."""

        resposta = cliente_ia.models.generate_content(
            model='gemini-2.5-flash',
            contents=[arquivo_pdf, prompt]
        )
        
        texto_limpo = resposta.text.strip()
        if texto_limpo.startswith("```json"):
            texto_limpo = texto_limpo[7:]
        if texto_limpo.startswith("```"):
            texto_limpo = texto_limpo[3:]
        if texto_limpo.endswith("```"):
            texto_limpo = texto_limpo[:-3]

        dados_auditados = json.loads(texto_limpo.strip())
        cliente_ia.files.delete(name=arquivo_pdf.name)

        validadas_qtd = len(dados_auditados.get("notas_validadas", []))
        diverg_qtd = len(dados_auditados.get("divergencias", []))
        
        log_func(f"[SUCESSO] Leitura concluída! {validadas_qtd} validadas, {diverg_qtd} divergências encontradas.", "green")
        return dados_auditados

    except Exception as e:
        log_func(f"[ERRO IA] {e}", "red")
        return None

def gerar_txt_importacao(notas, caminho_txt):
    linhas = []
    for n in notas:
        cnpj_limpo = "".join(filter(str.isdigit, str(n.get("cnpj", ""))))
        razao_nota = str(n.get("fornecedor", "NOME NAO ENCONTRADO")).upper().strip()
        
        # Correção 1: Limpeza severa na string de UF para evitar bugs de espaço
        uf = str(n.get("uf_prestador", "")).upper().strip()
        
        cidade = "LINHARES"
        endereco = "ENDERECO NAO INFORMADO"
        cod_servico = "176" 
        
        dados_fornecedor = None
        
        if cnpj_limpo in BASE_CNPJ:
            dados_fornecedor = BASE_CNPJ[cnpj_limpo]
        else:
            for cnpj_key, dados in BASE_CNPJ.items():
                nome_base = dados["razao"].upper()
                if nome_base in razao_nota or razao_nota in nome_base:
                    dados_fornecedor = dados
                    cnpj_limpo = cnpj_key 
                    break

        if dados_fornecedor:
            razao = dados_fornecedor.get("razao", razao_nota).upper()
            uf = str(dados_fornecedor.get("uf", uf)).upper().strip() # Limpeza extra da base
            cidade = dados_fornecedor.get("cidade", cidade).upper()
            endereco = dados_fornecedor.get("endereco", endereco).upper()
            cod_servico = dados_fornecedor.get("cod_serv", cod_servico)
        else:
            razao = razao_nota

        if not uf or len(uf) != 2:
            uf = UF_EMPRESA

        cfop = "1933" if uf == UF_EMPRESA else "2933"
        
        emissao = n.get("data_emissao", "")
        entrada = n.get("data_entrada", emissao)
        num_nota = n.get("num_nota", "")
        
        valor_bruto = float(n.get("valor", 0.0))
        ret_ir = float(n.get("retencao_ir", 0.0))
        ret_pis = float(n.get("retencao_pis", 0.0))
        ret_cofins = float(n.get("retencao_cofins", 0.0))
        ret_csll = float(n.get("retencao_csll", 0.0))
        total_retencoes = ret_ir + ret_pis + ret_cofins + ret_csll

        valor_str = formatar_moeda(valor_bruto)
        retencoes_str = formatar_moeda(total_retencoes)

        linha = f"{cnpj_limpo};{razao};{uf};{cidade};{endereco};{num_nota};;{emissao};{entrada};0;{cod_servico};{cfop};{valor_str};0;{valor_str};0;0;0;0;0;0;0;0;0;{retencoes_str};;;"
        linhas.append(linha)
        
    with open(caminho_txt, 'w', encoding='utf-8') as f:
        f.write("\n".join(linhas))

def gerar_excel_auditoria(notas_validadas_finais, divergencias_finais, caminho_excel):
    wb = openpyxl.Workbook()
    ws_validadas = wb.active
    ws_validadas.title = "Notas Validadas"
    ws_divergencias = wb.create_sheet(title="Divergências")

    header_font = Font(color="FFFFFF", bold=True)
    fill_validadas = PatternFill(start_color="1E3A8A", end_color="1E3A8A", fill_type="solid") 
    fill_divergencias = PatternFill(start_color="B91C1C", end_color="B91C1C", fill_type="solid")
    align_center = Alignment(horizontal="center", vertical="center")

    headers_val = ["Data Emissão", "CNPJ", "Fornecedor", "UF", "Nº Nota", "Valor (R$)", "Retenções (R$)", "CFOP"]
    for col_num, header in enumerate(headers_val, 1):
        cell = ws_validadas.cell(row=1, column=col_num, value=header)
        cell.fill, cell.font, cell.alignment = fill_validadas, header_font, align_center

    for i, d in enumerate(notas_validadas_finais, 2):
        cnpj_limpo = "".join(filter(str.isdigit, str(d.get("cnpj", ""))))
        razao_nota = str(d.get("fornecedor", "")).upper().strip()
        
        # Limpeza na UF vinda do dicionário da IA
        uf_prest = str(d.get("uf_prestador", "")).upper().strip()
        
        dados_fornecedor = None
        if cnpj_limpo in BASE_CNPJ:
            dados_fornecedor = BASE_CNPJ[cnpj_limpo]
        else:
            for c_key, c_dados in BASE_CNPJ.items():
                if c_dados["razao"].upper() in razao_nota or razao_nota in c_dados["razao"].upper():
                    dados_fornecedor = c_dados
                    cnpj_limpo = c_key
                    break

        if dados_fornecedor:
            uf_prest = str(dados_fornecedor.get("uf", uf_prest)).upper().strip()

        # Evita bugs se a UF for devolvida vazia ou errada pela IA
        if not uf_prest or len(uf_prest) != 2:
            uf_prest = UF_EMPRESA

        cfop_calc = "1933" if uf_prest == UF_EMPRESA else "2933"
        total_ret = float(d.get("retencao_ir", 0.0)) + float(d.get("retencao_pis", 0.0)) + float(d.get("retencao_cofins", 0.0)) + float(d.get("retencao_csll", 0.0))

        ws_validadas[f'A{i}'] = d.get('data_emissao', '')
        ws_validadas[f'B{i}'] = cnpj_limpo
        ws_validadas[f'C{i}'] = d.get('fornecedor', '')
        ws_validadas[f'D{i}'] = uf_prest
        ws_validadas[f'E{i}'] = d.get('num_nota', '')
        ws_validadas[f'F{i}'] = d.get('valor', 0.0)
        ws_validadas[f'G{i}'] = total_ret
        ws_validadas[f'H{i}'] = cfop_calc

    headers_div = ["CNPJ", "Nº Nota", "Fornecedor", "Motivo", "Valor Identificado", "Retenções (R$)"]
    for col_num, header in enumerate(headers_div, 1):
        cell = ws_divergencias.cell(row=1, column=col_num, value=header)
        cell.fill, cell.font, cell.alignment = fill_divergencias, header_font, align_center

    for i, d in enumerate(divergencias_finais, 2):
        total_ret_div = float(d.get("retencao_ir", 0.0)) + float(d.get("retencao_pis", 0.0)) + float(d.get("retencao_cofins", 0.0)) + float(d.get("retencao_csll", 0.0))
        ws_divergencias[f'A{i}'] = d.get('cnpj', '')
        ws_divergencias[f'B{i}'] = d.get('num_nota', '')
        ws_divergencias[f'C{i}'] = d.get('fornecedor', '')
        ws_divergencias[f'D{i}'] = d.get('motivo', '')
        ws_divergencias[f'E{i}'] = d.get('valor', 0.0)
        ws_divergencias[f'F{i}'] = total_ret_div

    for ws in [ws_validadas, ws_divergencias]:
        for column_cells in ws.columns:
            length = max(len(str(cell.value)) for cell in column_cells if cell.value)
            ws.column_dimensions[column_cells[0].column_letter].width = length + 4

    wb.save(caminho_excel)