import sqlite3
import json
import time
import requests
import re
import os
from datetime import datetime, timedelta

class GestorDadosCNPJ:
    def __init__(self, dias_validade=60):
        self.db_name = "cache_cnpjs.db"
        self.dias_validade = dias_validade
        
        self.api_limit_reqs = 3
        self.api_janela_tempo = 61
        self.api_historico = []
        
        self._init_db()

    def _init_db(self):
        """Cria tabelas se não existirem."""
        try:
            conn = sqlite3.connect(self.db_name)
            cursor = conn.cursor()
            
            # Tabela Principal
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS empresas (
                    cnpj TEXT PRIMARY KEY,
                    razao_social TEXT,
                    dados_json TEXT, 
                    data_ultima_consulta DATETIME
                )
            ''')
            
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS historico_alteracoes (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    cnpj TEXT,
                    data_deteccao DATETIME,
                    campo_alterado TEXT,
                    valor_antigo TEXT,
                    valor_novo TEXT
                )
            ''')
            conn.commit()
            conn.close()
        except sqlite3.DatabaseError:
            # Se o arquivo estiver corrompido, recria
            print("[GestorCNPJ] Banco de cache corrompido. Recriando...")
            if os.path.exists(self.db_name):
                os.remove(self.db_name)
            self._init_db()

    def _limpar_cnpj(self, cnpj):
        return re.sub(r'\D', '', str(cnpj))

    def _check_api_limit(self):
        agora = time.time()
        self.api_historico = [t for t in self.api_historico if agora - t < self.api_janela_tempo]
        if len(self.api_historico) >= self.api_limit_reqs:
            tempo_espera = self.api_janela_tempo - (agora - self.api_historico[0])
            if tempo_espera > 0:
                print(f"[Sistema] Limite de API. Aguardando {tempo_espera:.1f}s...")
                time.sleep(tempo_espera)
        self.api_historico.append(time.time())

    def _registrar_mudanca(self, cnpj, campo, v_antigo, v_novo):
        try:
            conn = sqlite3.connect(self.db_name)
            cursor = conn.cursor()
            cursor.execute('''
                INSERT INTO historico_alteracoes (cnpj, data_deteccao, campo_alterado, valor_antigo, valor_novo)
                VALUES (?, ?, ?, ?, ?)
            ''', (cnpj, datetime.now().strftime("%Y-%m-%d %H:%M:%S"), campo, str(v_antigo), str(v_novo)))
            conn.commit()
            conn.close()
        except Exception:
            pass

    def _comparar_dados(self, cnpj, json_velho, json_novo):
        if not json_velho: return
        # Monitora campos chave
        campos = [('situacao_cadastral', 'Situação'), ('razao_social', 'Razão Social'), ('nome_fantasia', 'Nome Fantasia')]
        for k, nome in campos:
            val_old = json_velho.get(k)
            val_new = json_novo.get(k)
            if val_old != val_new:
                self._registrar_mudanca(cnpj, nome, val_old, val_new)

    def consultar(self, cnpj, forcar_atualizacao=False):
        cnpj_limpo = self._limpar_cnpj(cnpj)
        
        # 1. Tenta Cache
        try:
            conn = sqlite3.connect(self.db_name)
            cursor = conn.cursor()
            cursor.execute('SELECT dados_json, data_ultima_consulta FROM empresas WHERE cnpj = ?', (cnpj_limpo,))
            resultado_banco = cursor.fetchone()
            conn.close()

            json_antigo = None
            if resultado_banco:
                try:
                    json_antigo = json.loads(resultado_banco[0])
                    data_att = datetime.fromisoformat(resultado_banco[1])
                    
                    if not forcar_atualizacao and (datetime.now() - data_att < timedelta(days=self.dias_validade)):
                        # GARANTIA: Se o JSON salvo não tiver o campo 'cnpj', a gente injeta agora
                        if 'cnpj' not in json_antigo: json_antigo['cnpj'] = cnpj_limpo
                        return json_antigo 
                except:
                    pass
        except Exception as e:
            print(f"[GestorCNPJ] Erro cache: {e}")

        # 2. Vai na API
        print(f"[API] Consultando CNPJ {cnpj_limpo}...")
        self._check_api_limit()
        
        try:
            resp = requests.get(f"https://publica.cnpj.ws/cnpj/{cnpj_limpo}", timeout=20)
            
            if resp.status_code == 200:
                json_novo = resp.json()
                
                json_novo['cnpj'] = cnpj_limpo
                json_novo['_data_consulta'] = datetime.now().strftime("%d/%m/%Y %H:%M")
                
                if json_antigo: self._comparar_dados(cnpj_limpo, json_antigo, json_novo)

                try:
                    conn = sqlite3.connect(self.db_name)
                    cursor = conn.cursor()
                    cursor.execute('''
                        INSERT OR REPLACE INTO empresas (cnpj, razao_social, dados_json, data_ultima_consulta)
                        VALUES (?, ?, ?, ?)
                    ''', (cnpj_limpo, json_novo.get('razao_social'), json.dumps(json_novo), datetime.now().isoformat()))
                    conn.commit()
                    conn.close()
                except Exception as e:
                    print(f"Erro ao salvar: {e}")
                
                return json_novo
            
            elif resp.status_code == 429:
                return {"erro": "Muitas requisições. Aguarde 1 minuto."}
            else:
                return {"erro": f"Erro API: {resp.status_code}"}

        except Exception as e:
            return {"erro": f"Erro Conexão: {str(e)}"}

    def relatorio_geral_mudancas(self):
        try:
            conn = sqlite3.connect(self.db_name)
            cursor = conn.cursor()
            cursor.execute('SELECT * FROM historico_alteracoes ORDER BY data_deteccao DESC LIMIT 50')
            mudancas = cursor.fetchall()
            conn.close()
            return str(mudancas) if mudancas else "Sem alterações."
        except Exception:
            return "Erro ao ler histórico."