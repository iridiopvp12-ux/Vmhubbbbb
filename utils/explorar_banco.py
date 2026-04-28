import pyodbc

def mapear_colunas_dominio():
    # A mesma string de conexão que você já usa no VmHub
    conn_str = "DSN=Contabil;UID=externo;PWD=1234;LINKS=tcpip;"
    
    # As tabelas que precisamos investigar (corrigido para efentradas)
    tabelas = [
        "bethadba.geempre",    # Cadastro de empresas (para achar CNPJ e codi_emp)
        "bethadba.efentradas", # <--- CORRIGIDO: Notas de entrada (compras)
        "bethadba.efsaidas",   # Notas de saída (vendas)
        "bethadba.efservicos"  # Notas de serviço
    ]

    try:
        print("🔌 Conectando ao banco Domínio...\n")
        conn = pyodbc.connect(conn_str, readonly=True)
        cursor = conn.cursor()

        for tabela in tabelas:
            print(f"🔎 --- INSPECIONANDO TABELA: {tabela} ---")
            try:
                # Pega apenas a primeira linha de cada tabela para ver a estrutura
                cursor.execute(f"SELECT TOP 1 * FROM {tabela}")
                row = cursor.fetchone()
                
                if row:
                    # Extrai o nome das colunas do cursor
                    colunas = [column[0] for column in cursor.description]
                    
                    # Imprime Coluna = Valor
                    for col, val in zip(colunas, row):
                        print(f"{col}: {val}")
                else:
                    print(f"⚠️ A tabela {tabela} está vazia ou não tem registros.")
                    
            except Exception as erro_tabela:
                print(f"❌ Erro ao ler a tabela {tabela}: {str(erro_tabela)}")
            
            print("\n" + "="*60 + "\n")

        conn.close()
        print("✅ Mapeamento concluído!")
        
    except Exception as erro_conexao:
        print(f"🚨 Erro fatal de conexão: {str(erro_conexao)}")

if __name__ == "__main__":
    mapear_colunas_dominio()