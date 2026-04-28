import pandas as pd

class TaxRulesEngine:
    def __init__(self):
        # Aqui no futuro podemos ler de um JSON ou DB.
        self.regras = {}

    def validar_entradas_saidas(self, df_it: pd.DataFrame, nome_bloco: str) -> list:
        erros = []
        if df_it is None or df_it.empty or 'CHV_NFE' not in df_it.columns:
            return erros

        df_it_str = df_it.fillna('').astype(str)
        col_cfop = next((c for c in df_it_str.columns if 'CFOP' in c.upper()), '')
        col_cst = next((c for c in df_it_str.columns if 'CST' in c.upper()), '')
        col_aliq = next((c for c in df_it_str.columns if 'ALIQ' in c.upper()), '')

        if not (col_cfop and col_cst):
            return erros

        if nome_bloco == "ENTRADAS":
            if col_aliq:
                mask_cst_00 = df_it_str[col_cst].str.endswith(('00', '000'))
                mask_aliq_zero = pd.to_numeric(df_it[col_aliq], errors='coerce').fillna(0) == 0
                chaves = df_it.loc[mask_cst_00 & mask_aliq_zero, 'CHV_NFE'].unique()
                for chv in chaves:
                    if len(str(chv)) == 44:
                        erros.append(f"[ERRO TRIBUTÁRIO] Entrada tributada (CST 00) com Alíquota de ICMS Zerada. Chave: {chv}")

            mask_saida_na_entrada = df_it_str[col_cfop].str.startswith(('5', '6', '7'))
            for chv in df_it.loc[mask_saida_na_entrada, 'CHV_NFE'].unique():
                if len(str(chv)) == 44:
                    erros.append(f"[ERRO ESTRUTURAL] CFOP de Saída registrado no bloco de Entradas. Chave: {chv}")

        elif nome_bloco == "SAÍDAS":
            mask_venda_normal = df_it_str[col_cfop].str.contains(r'5102|6102|5101|6101')
            mask_cst_st = df_it_str[col_cst].str.contains(r'060|500|60$')
            chaves = df_it.loc[mask_venda_normal & mask_cst_st, 'CHV_NFE'].unique()
            for chv in chaves:
                if len(str(chv)) == 44:
                    erros.append(f"[ERRO TRIBUTÁRIO] CFOP de Venda Normal (5102/6102) incompatível com CST ST (060/500). Chave: {chv}")

            mask_venda_st = df_it_str[col_cfop].str.contains(r'5405|6404|5403|6403')
            mask_cst_normal = df_it_str[col_cst].str.contains(r'000|101|102|00$')
            chaves = df_it.loc[mask_venda_st & mask_cst_normal, 'CHV_NFE'].unique()
            for chv in chaves:
                if len(str(chv)) == 44:
                    erros.append(f"[ERRO TRIBUTÁRIO] CFOP de ST (5405/6404) incompatível com CST Tributado Integralmente (000/101). Chave: {chv}")

            mask_entrada_na_saida = df_it_str[col_cfop].str.startswith(('1', '2', '3'))
            for chv in df_it.loc[mask_entrada_na_saida, 'CHV_NFE'].unique():
                if len(str(chv)) == 44:
                    erros.append(f"[ERRO ESTRUTURAL] CFOP de Entrada registrado no bloco de Saídas. Chave: {chv}")

        return erros

    def run_all(self, df_it: pd.DataFrame, nome_bloco: str) -> list:
        return self.validar_entradas_saidas(df_it, nome_bloco)
