import flet as ft
import pyodbc
import re
import requests
import base64
import csv
import time
from urllib.parse import unquote

def safe_float(val):
    try: 
        return float(str(val).replace(',', '.'))
    except: 
        return 0.0

def classificar_cfop(cfop):
    if not cfop or cfop == "0000": return "Desconhecido"
    prefixo = cfop[:1]
    
    tipo_base = "Entrada" if prefixo in ['1', '2', '3'] else "Saída"
    
    if cfop in ['5101', '5102', '5103', '5104', '5111', '5112', '5403', '5405', '6101', '6102', '6103', '6104', '6107', '6108', '6111', '6112', '6403', '6404']:
        return f"{tipo_base} - Venda"
    elif cfop in ['1201', '1202', '2201', '2202', '5201', '5202', '6201', '6202']:
        return f"{tipo_base} - Devolução"
    elif cfop in ['1556', '2556', '5556', '6556', '1553', '2553', '5553', '6553']:
        return f"{tipo_base} - Uso e Consumo"
    elif cfop in ['5901', '5902', '5903', '5904', '5915', '5916', '6901', '6902', '6915']:
        return f"{tipo_base} - Remessa/Retorno"
    elif cfop in ['5151', '5152', '6151', '6152']:
        return f"{tipo_base} - Transferência"
    else:
        return f"{tipo_base} - Outras Op. ({cfop})"

class VmHubEngine:
    def __init__(self):
        self.conn_str = "DSN=Contabil;UID=externo;PWD=1234;"
        self.empresas = {}
        self.empresas_id = {} 
        
        self.sieg_url_pesquisar = "https://api.sieg.com/BaixarXmls" 
        self.sieg_api_key = unquote("z6wPFMhVt%2bubi5rPCQUr6A%3d%3d")

    def mapear_empresas(self):
        print("\n" + "="*50)
        print("🔄 [BANCO DE DADOS] Iniciando teste de conexão...")
        
        try:
            conn = pyodbc.connect(self.conn_str, readonly=True)
            cursor = conn.cursor()
            print("✅ [BANCO DE DADOS] Conectado com sucesso ao Domínio!")
            
            query = "SELECT codi_emp, cgce_emp, apel_emp, nome_emp FROM bethadba.geempre WHERE cgce_emp IS NOT NULL ORDER BY apel_emp"
            cursor.execute(query)
            
            self.empresas.clear()
            self.empresas_id.clear()
            
            for r in cursor.fetchall():
                codi_emp = r[0]
                cnpj = str(r[1]).zfill(14)
                nome = str(r[2] if r[2] else r[3]).strip()
                
                self.empresas[cnpj] = nome
                self.empresas_id[cnpj] = codi_emp
                
            conn.close()
            print(f"📊 [BANCO DE DADOS] {len(self.empresas)} empresas carregadas.")
            print("="*50 + "\n")
            return "OK"
        except Exception as e: 
            return str(e)

    def buscar_detalhes_completos(self, cnpj, d_ini, d_fim, auditar_entradas, auditar_saidas):
        notas_dominio = {}
        try:
            cnpj_limpo = re.sub(r'\D', '', str(cnpj)).zfill(14)
            codi_emp = self.empresas_id.get(cnpj_limpo)
            
            if not codi_emp: return False, "Empresa não encontrada no banco."

            conn = pyodbc.connect(self.conn_str, readonly=True)
            cursor = conn.cursor()
            
            if auditar_saidas:
                try:
                    sql_saidas = f"SELECT chave_nfe_sai, chave_eletronica, nume_sai, dsai_sai, codi_nat, vcon_sai FROM bethadba.efsaidas WHERE codi_emp = {codi_emp} AND dsai_sai BETWEEN '{d_ini}' AND '{d_fim}'"
                    cursor.execute(sql_saidas)
                    for r in cursor.fetchall():
                        c1, c2 = str(r[0]).strip() if r[0] else "", str(r[1]).strip() if r[1] else ""
                        chave_limpa = re.sub(r'\D', '', c1 if c1 else c2).zfill(44)[-44:]
                        if len(chave_limpa) != 44: continue
                        
                        v_nota = safe_float(r[5])
                        if chave_limpa in notas_dominio:
                            notas_dominio[chave_limpa]["vNF"] += v_nota
                        else:
                            cfop = str(r[4])
                            notas_dominio[chave_limpa] = {
                                "chave": chave_limpa, "nNF": str(r[2]), "data": str(r[3])[:10],
                                "natOp": "---", "cfop": cfop, "tipo_nota": classificar_cfop(cfop),
                                "vNF": v_nota, "vICMS": 0.0, "vBC": "0.00", "vST": "0.00"
                            }
                except Exception: pass

                try:
                    sql_servicos = f"SELECT chave_eletronica, nume_ser, dser_ser, vcon_ser FROM bethadba.efservicos WHERE codi_emp = {codi_emp} AND dser_ser BETWEEN '{d_ini}' AND '{d_fim}'"
                    cursor.execute(sql_servicos)
                    for r in cursor.fetchall():
                        c1 = str(r[0]).strip() if r[0] else ""
                        chave_limpa = re.sub(r'\D', '', c1).zfill(44)[-44:]
                        if len(chave_limpa) != 44: continue
                        
                        v_nota = safe_float(r[3])
                        if chave_limpa in notas_dominio:
                            notas_dominio[chave_limpa]["vNF"] += v_nota
                        else:
                            notas_dominio[chave_limpa] = {
                                "chave": chave_limpa, "nNF": str(r[1]), "data": str(r[2])[:10],
                                "natOp": "---", "cfop": "0000", "tipo_nota": "Saída - Serviço",
                                "vNF": v_nota, "vICMS": 0.0, "vBC": "0.00", "vST": "0.00"
                            }
                except Exception: pass

            if auditar_entradas:
                try:
                    sql_entradas = f"SELECT chave_nfe_ent, chave_eletronica, nume_ent, ddoc_ent, codi_nat, vcon_ent FROM bethadba.efentradas WHERE codi_emp = {codi_emp} AND ddoc_ent BETWEEN '{d_ini}' AND '{d_fim}'"
                    cursor.execute(sql_entradas)
                except:
                    sql_entradas = f"SELECT chave_nfe_ent, '', nume_ent, ddoc_ent, codi_nat, vcon_ent FROM bethadba.efentradas WHERE codi_emp = {codi_emp} AND ddoc_ent BETWEEN '{d_ini}' AND '{d_fim}'"
                    cursor.execute(sql_entradas)

                for r in cursor.fetchall():
                    c1, c2 = str(r[0]).strip() if r[0] else "", str(r[1]).strip() if r[1] else ""
                    chave_limpa = re.sub(r'\D', '', c1 if c1 else c2).zfill(44)[-44:]
                    if len(chave_limpa) != 44: continue
                        
                    v_nota = safe_float(r[5])
                    if chave_limpa in notas_dominio:
                        notas_dominio[chave_limpa]["vNF"] += v_nota
                    else:
                        cfop = str(r[4])
                        notas_dominio[chave_limpa] = {
                            "chave": chave_limpa, "nNF": str(r[2]), "data": str(r[3])[:10],
                            "natOp": "---", "cfop": cfop, "tipo_nota": classificar_cfop(cfop),
                            "vNF": v_nota, "vICMS": 0.0, "vBC": "0.00", "vST": "0.00"
                        }
            conn.close()
            return True, notas_dominio
        except Exception as e: return False, str(e)

    def pesquisar_sieg_detalhado(self, cnpj, d_ini, d_fim, tipo_xml, auditar_entradas, auditar_saidas):
        if not self.sieg_api_key: return False, "API Key vazia"
        cnpj_limpo = re.sub(r'\D', '', str(cnpj)).zfill(14)
        notas_sieg = {}
        consultas_para_fazer = []
        if auditar_saidas: consultas_para_fazer.append({"CnpjEmit": cnpj_limpo})
        if auditar_entradas: consultas_para_fazer.append({"CnpjDest": cnpj_limpo})
        if not consultas_para_fazer: return True, {} 
            
        params = {"api_key": self.sieg_api_key}
        d_ini_f = f"{d_ini[6:10]}-{d_ini[3:5]}-{d_ini[0:2]}T00:00:00" if "/" in d_ini else f"{d_ini}T00:00:00"
        d_fim_f = f"{d_fim[6:10]}-{d_fim[3:5]}-{d_fim[0:2]}T23:59:59" if "/" in d_fim else f"{d_fim}T23:59:59"
        headers = {"apikey": self.sieg_api_key}

        for consulta in consultas_para_fazer:
            skip, take = 0, 10 
            while True:
                payload = {"XmlType": int(tipo_xml), "Take": take, "Skip": skip, "DataEmissaoInicio": d_ini_f, "DataEmissaoFim": d_fim_f, "Downloadevent": False}
                payload.update(consulta)
                sucesso, texto_resposta, status_code = False, "", 0
                
                for tentativa in range(3):
                    try:
                        print(f"📡 [SIEG] {cnpj_limpo} | Lote: {skip} (Tentativa {tentativa+1}/3)")
                        res = requests.post(self.sieg_url_pesquisar, params=params, headers=headers, json=payload, timeout=90)
                        status_code = res.status_code
                        if status_code == 429: return False, "Rate Limit da API atingido."
                        sucesso, texto_resposta = True, res.text.strip()
                        break 
                    except requests.exceptions.ReadTimeout:
                        time.sleep(5) 
                    except Exception as e:
                        return False, str(e)

                if not sucesso: return False, "Timeout de 90s do SIEG."

                if status_code == 200:
                    if texto_resposta.startswith('"') and texto_resposta.endswith('"'): texto_resposta = texto_resposta[1:-1]
                    if not texto_resposta: break
                        
                    lista_base64 = texto_resposta.split(',')
                    encontrou = False
                    for b64 in lista_base64:
                        if not b64.strip(): continue
                        encontrou = True
                        try:
                            xml = base64.b64decode(b64).decode('utf-8', errors='ignore')
                            def extrair(regex, padrao="0.00"):
                                m = re.search(regex, xml)
                                return m.group(1) if m else padrao

                            ch_match = re.search(r'Id="[A-Za-z]*(\d{44})"', xml) or re.search(r'<ch[A-Za-z]+>(\d{44})</ch[A-Za-z]+>', xml)
                            if ch_match:
                                chave = ch_match.group(1)
                                cfop = extrair(r'<CFOP>(\d{4})</CFOP>', "0000")
                                if cfop != "0000":
                                    is_ent, is_sai = cfop[:1] in ['1','2','3'], cfop[:1] in ['5','6','7']
                                    if (is_ent and not auditar_entradas) or (is_sai and not auditar_saidas): continue 

                                notas_sieg[chave] = {
                                    "chave": chave, "cfop": cfop, "tipo_nota": classificar_cfop(cfop),
                                    "vNF": safe_float(extrair(r'<vNF>(.*?)</vNF>')),
                                    "vICMS": safe_float(extrair(r'<vICMS>(.*?)</vICMS>')),
                                    "nNF": extrair(r'<nNF>(\d+)</nNF>', "---")
                                }
                        except: pass
                    if not encontrou or len(lista_base64) < take: break
                    skip += take 
                else: return False, f"HTTP {status_code}"
        return True, notas_sieg

def main(page: ft.Page):
    engine = VmHubEngine()
    page.title = "VmHub Pro | Dashboard de Auditoria"
    page.theme_mode = ft.ThemeMode.LIGHT
    page.bgcolor = "#F0F2F5"
    page.padding = 0
    
    dados_para_exportar = []
    
    search_field = ft.TextField(
        label="Buscar cliente...", prefix_icon=ft.Icons.SEARCH,
        on_change=lambda e: render_lista(),
        border_radius=10, height=45, text_size=13
    )
    
    # ABAS ALFABÉTICAS PARA O MENU LATERAL
    tabs_filtro = ft.Tabs(
        selected_index=0,
        on_change=lambda e: render_lista(),
        tabs=[
            ft.Tab(text="Todas"),
            ft.Tab(text="A-E"),
            ft.Tab(text="F-J"),
            ft.Tab(text="K-O"),
            ft.Tab(text="P-T"),
            ft.Tab(text="U-Z"),
        ]
    )

    lista_clientes = ft.ListView(expand=True, spacing=2)
    status_bar = ft.Text("Pronto.", size=11, color=ft.Colors.GREY_500, italic=True)

    left_panel = ft.Container(
        width=340,
        bgcolor=ft.Colors.WHITE,
        border=ft.border.only(right=ft.border.BorderSide(1, ft.Colors.GREY_300)),
        content=ft.Column([
            ft.Container(
                content=ft.Column([
                    ft.Text("VmHub Pro", size=24, weight="black", color=ft.Colors.INDIGO_900),
                    ft.Text("AUDITORIA FISCAL", size=10, color=ft.Colors.GREY_500, weight="bold"),
                ], spacing=0),
                padding=ft.padding.only(left=20, top=20, bottom=10)
            ),
            ft.Container(search_field, padding=ft.padding.symmetric(horizontal=20)),
            ft.Container(tabs_filtro, padding=ft.padding.symmetric(horizontal=10)),
            ft.Container(
                content=ft.Row([ft.Icon(ft.Icons.CLOUD_SYNC, size=14, color=ft.Colors.GREY_500), status_bar]),
                padding=ft.padding.symmetric(horizontal=20, vertical=5)
            ),
            ft.Divider(height=1, color=ft.Colors.GREY_200),
            ft.Container(lista_clientes, expand=True, padding=ft.padding.all(10))
        ])
    )

    # ---------------- UI COMPONENTS - PAINEL DIREITO (DASHBOARD) ---------------- #
    right_panel = ft.Container(expand=True, bgcolor="#F8FAFC", padding=30)
    
    def salvar_arquivo_excel(e: ft.FilePickerResultEvent):
        if e.path:
            try:
                with open(e.path, 'w', newline='', encoding='utf-8-sig') as f:
                    writer = csv.writer(f, delimiter=';')
                    writer.writerow(["NF", "Data", "CFOP", "Natureza/Tipo", "Valor NF (R$)", "ICMS (R$)", "Chave de Acesso"])
                    for linha in dados_para_exportar: writer.writerow(linha)
                page.snack_bar = ft.SnackBar(ft.Text(f"✅ Exportado: {e.path}"), bgcolor=ft.Colors.GREEN_700)
                page.snack_bar.open = True
                page.update()
            except Exception as ex:
                page.snack_bar = ft.SnackBar(ft.Text(f"❌ Erro: {str(ex)}"), bgcolor=ft.Colors.RED_700)
                page.snack_bar.open = True
                page.update()

    export_dialog = ft.FilePicker(on_result=salvar_arquivo_excel)
    page.overlay.append(export_dialog)

    def carregar_banco():
        lista_clientes.controls.clear()
        status_bar.value = "Carregando banco..."
        page.update()
        resultado = engine.mapear_empresas()
        if resultado == "OK":
            status_bar.value = f"{len(engine.empresas)} empresas"
            render_lista()
        else:
            status_bar.value = "Erro de conexão"
        page.update()

    # NOVA FUNÇÃO DE RENDERIZAÇÃO: Integra o TextField com o Tab selecionado
    def render_lista():
        lista_clientes.controls.clear()
        if not engine.empresas: return
        
        termo = search_field.value.lower() if search_field.value else ""
        aba_index = tabs_filtro.selected_index
        
        filtros = {
            1: "ABCDE",
            2: "FGHIJ",
            3: "KLMNO",
            4: "PQRST",
            5: "UVWXYZ0123456789"
        }
        letras_validas = filtros.get(aba_index, "")

        for cnpj, nome in engine.empresas.items():
            # Filtro das Abas Alfabéticas
            if aba_index > 0:
                primeira_letra = nome.strip().upper()[0] if nome.strip() else ""
                if primeira_letra not in letras_validas:
                    continue
                    
            # Filtro da Barra de Pesquisa
            if termo and (termo not in cnpj and termo not in nome.lower()):
                continue

            lista_clientes.controls.append(
                ft.Container(
                    content=ft.ListTile(
                        title=ft.Text(nome, weight="bold", size=13, color=ft.Colors.BLUE_GREY_900, max_lines=1),
                        subtitle=ft.Text(f"CNPJ: {cnpj}", size=11, color=ft.Colors.GREY_600),
                        leading=ft.Icon(ft.Icons.ACCOUNT_BALANCE, color=ft.Colors.INDIGO_300),
                        on_click=lambda _, c=cnpj: abrir_dashboard_cliente(c)
                    ),
                    border_radius=8,
                    on_hover=lambda e: atualizar_fundo_hover(e.control, e.data)
                )
            )
        page.update()

    def atualizar_fundo_hover(container, is_hovered):
        container.bgcolor = ft.Colors.BLUE_50 if is_hovered == "true" else ft.Colors.TRANSPARENT
        container.update()

    def criar_card_resumo(titulo, valor, icone, cor, bg_cor):
        return ft.Card(
            elevation=2,
            color=ft.Colors.WHITE,
            surface_tint_color=ft.Colors.WHITE,
            expand=True,
            content=ft.Container(
                padding=20,
                content=ft.Row([
                    ft.Container(
                        content=ft.Icon(icone, color=cor, size=30),
                        bgcolor=bg_cor, 
                        padding=15,
                        border_radius=12
                    ),
                    ft.Column([
                        ft.Text(titulo, size=13, color=ft.Colors.GREY_600, weight="bold"),
                        ft.Text(str(valor), size=26, weight="black", color=ft.Colors.BLUE_GREY_900)
                    ], spacing=2, alignment=ft.MainAxisAlignment.CENTER)
                ])
            )
        )

    def abrir_dashboard_cliente(cnpj_selecionado):
        nome_empresa = engine.empresas[cnpj_selecionado]
        
        d_ini = ft.TextField(label="Data Inicial", value="2026-03-01", width=140, height=45, prefix_icon=ft.Icons.DATE_RANGE, border_radius=8)
        d_fim = ft.TextField(label="Data Final", value="2026-03-31", width=140, height=45, prefix_icon=ft.Icons.DATE_RANGE, border_radius=8)
        chk_entradas = ft.Switch(label="Compras (Entrada)", value=False, active_color=ft.Colors.INDIGO)
        chk_saidas = ft.Switch(label="Vendas (Saída)", value=True, active_color=ft.Colors.INDIGO)
        
        radio_tipo_doc = ft.Dropdown(
            label="Tipo DOC", width=120, border_radius=8,
            options=[ft.dropdown.Option("1", "NF-e"), ft.dropdown.Option("2", "CT-e"), ft.dropdown.Option("3", "NFS-e"), ft.dropdown.Option("4", "NFC-e")],
            value="1"
        )

        container_ok = ft.Column(scroll=ft.ScrollMode.AUTO, expand=True)
        container_erros = ft.Column(scroll=ft.ScrollMode.AUTO, expand=True)
        container_faltantes = ft.Column(scroll=ft.ScrollMode.AUTO, expand=True)
        
        tabela_dominio = ft.DataTable(
            columns=[
                ft.DataColumn(ft.Text("NF", weight="bold")), ft.DataColumn(ft.Text("Data", weight="bold")),
                ft.DataColumn(ft.Text("CFOP", weight="bold")), ft.DataColumn(ft.Text("Tipo", weight="bold")),
                ft.DataColumn(ft.Text("Valor (R$)", weight="bold"), numeric=True), ft.DataColumn(ft.Text("Chave", weight="bold")),
            ],
            rows=[], heading_row_color=ft.Colors.BLUE_GREY_50, border=ft.border.all(1, ft.Colors.GREY_200)
        )

        row_cards_resumo = ft.Row(visible=False)

        def gerar_detalhe(n_dom, n_sg=None, contexto="ambos"):
            def info_col(titulo, dom_val, sg_val=None):
                if contexto == "ambos" and sg_val is not None:
                    return ft.Column([
                        ft.Text(titulo, weight="bold", size=11, color=ft.Colors.GREY_500),
                        ft.Text(f"Domínio: {dom_val}", size=12, color=ft.Colors.BLUE_GREY_900, weight="w500"),
                        ft.Text(f"SIEG: {sg_val}", size=12, color=ft.Colors.INDIGO_700, weight="w500")
                    ], spacing=1)
                else:
                    return ft.Column([
                        ft.Text(titulo, weight="bold", size=11, color=ft.Colors.GREY_500),
                        ft.Text(dom_val, size=12, color=ft.Colors.BLUE_GREY_900, weight="w500")
                    ], spacing=1)

            dados = n_dom if n_dom else n_sg
            return ft.Container(
                bgcolor=ft.Colors.GREY_50, padding=15, border_radius=8,
                content=ft.Column([
                    ft.Row([ft.Icon(ft.Icons.RECEIPT_LONG, size=16), ft.Text(f"Chave: {dados.get('chave')}", selectable=True, font_family="Consolas", size=12)]),
                    ft.Divider(height=1),
                    ft.Row([
                        info_col("CFOP", n_dom.get("cfop", "---") if n_dom else "---", n_sg.get("cfop", "---") if n_sg else None),
                        info_col("Vlr NFe", f"R$ {n_dom.get('vNF', 0.0):.2f}" if n_dom else "---", f"R$ {n_sg.get('vNF', 0.0):.2f}" if n_sg else None),
                        info_col("ICMS", f"R$ {n_dom.get('vICMS', 0.0):.2f}" if n_dom else "---", f"R$ {n_sg.get('vICMS', 0.0):.2f}" if n_sg else None),
                    ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN)
                ], spacing=10)
            )

        btn_auditar = ft.ElevatedButton("CRUZAR COM A NUVEM", icon=ft.Icons.CLOUD_SYNC, bgcolor=ft.Colors.INDIGO_600, color=ft.Colors.WHITE, height=45)
        btn_so_banco = ft.ElevatedButton("SÓ BANCO LOCAL", icon=ft.Icons.STORAGE, bgcolor=ft.Colors.WHITE, color=ft.Colors.INDIGO_900, height=45)

        def rodar_auditoria(e, apenas_banco=False):
            if not chk_entradas.value and not chk_saidas.value:
                page.snack_bar = ft.SnackBar(ft.Text("Marque Entradas ou Saídas!"), bgcolor=ft.Colors.RED)
                page.snack_bar.open = True
                page.update()
                return

            btn_auditar.disabled = True
            btn_so_banco.disabled = True
            pb = ft.ProgressBar(color=ft.Colors.INDIGO)
            right_panel.content.controls.insert(2, pb) 
            
            container_ok.controls.clear()
            container_erros.controls.clear()
            container_faltantes.controls.clear()
            tabela_dominio.rows.clear()
            dados_para_exportar.clear()
            row_cards_resumo.visible = False
            page.update()

            # --- BANCO DOMÍNIO ---
            sucesso_dom, notas_dominio = engine.buscar_detalhes_completos(cnpj_selecionado, d_ini.value, d_fim.value, chk_entradas.value, chk_saidas.value)
            
            if not sucesso_dom:
                container_faltantes.controls.append(ft.Text(f"🚨 ERRO DO BANCO DOMÍNIO:\n{notas_dominio}", color=ft.Colors.RED, weight="bold"))
                painel_abas.selected_index = 2
                page.snack_bar = ft.SnackBar(ft.Text("Erro ao consultar banco de dados local!"), bgcolor=ft.Colors.RED)
                page.snack_bar.open = True
                restaurar_botoes(pb)
                return

            for chave, n in notas_dominio.items():
                tabela_dominio.rows.append(ft.DataRow(cells=[
                    ft.DataCell(ft.Text(n.get('nNF', ''))), ft.DataCell(ft.Text(n.get('data', ''))),
                    ft.DataCell(ft.Text(n.get('cfop', ''))), ft.DataCell(ft.Text(n.get('tipo_nota', ''))),
                    ft.DataCell(ft.Text(f"{n.get('vNF', 0.0):.2f}")), ft.DataCell(ft.Text(chave, size=11, font_family="Consolas"))
                ]))
                dados_para_exportar.append([n.get('nNF', ''), n.get('data', ''), n.get('cfop', ''), n.get('tipo_nota', ''), str(n.get('vNF', 0.0)).replace('.', ','), str(n.get('vICMS', 0.0)).replace('.', ','), f"'{chave}"])

            if apenas_banco:
                atualizar_dashboard_cards(len(notas_dominio), 0, 0, 0)
                painel_abas.selected_index = 3 
                restaurar_botoes(pb)
                return

            # --- NUVEM SIEG ---
            sucesso_sieg, notas_sieg = engine.pesquisar_sieg_detalhado(cnpj_selecionado, d_ini.value, d_fim.value, radio_tipo_doc.value, chk_entradas.value, chk_saidas.value)
            
            if not sucesso_sieg:
                container_faltantes.controls.append(ft.Text(f"🚨 ERRO DE CONEXÃO COM O SIEG:\n{notas_sieg}", color=ft.Colors.RED, weight="bold"))
                atualizar_dashboard_cards(len(notas_dominio), 0, 0, 0) 
                painel_abas.selected_index = 2 
                page.snack_bar = ft.SnackBar(ft.Text("O SIEG falhou ou deu timeout. Verifique a aba Faltantes!"), bgcolor=ft.Colors.RED)
                page.snack_bar.open = True
                restaurar_botoes(pb)
                return

            # --- CRUZAMENTO ---
            chaves_dom = set(notas_dominio.keys())
            chaves_sg = set(notas_sieg.keys())
            em_comum = chaves_dom.intersection(chaves_sg)
            falta_no_dominio = chaves_sg - chaves_dom
            falta_no_sieg = chaves_dom - chaves_sg

            erros_valor, notas_ok = 0, 0

            for chave in em_comum:
                n_dom, n_sg = notas_dominio[chave], notas_sieg[chave]
                if abs(n_dom["vNF"] - n_sg["vNF"]) > 0.05 or abs(n_dom["vICMS"] - n_sg["vICMS"]) > 0.05:
                    erros_valor += 1
                    container_erros.controls.append(ft.ExpansionTile(title=ft.Text(f"Nota #{n_dom['nNF']} - Divergência", color=ft.Colors.RED_700, weight="bold"), subtitle=ft.Text(f"Chave: {chave}", size=11), controls=[gerar_detalhe(n_dom, n_sg, "ambos")]))
                else:
                    notas_ok += 1
                    container_ok.controls.append(ft.ExpansionTile(title=ft.Text(f"Nota #{n_dom['nNF']} - OK", color=ft.Colors.GREEN_700, weight="bold"), subtitle=ft.Text(f"Chave: {chave}", size=11), controls=[gerar_detalhe(n_dom, n_sg, "ambos")]))

            for chave in falta_no_dominio:
                n_sg = notas_sieg[chave]
                container_faltantes.controls.append(ft.ExpansionTile(title=ft.Text(f"Nota #{n_sg.get('nNF')} - Falta Lançar no Domínio", color=ft.Colors.RED_700, weight="bold"), controls=[gerar_detalhe(None, n_sg, "sieg")]))

            for chave in falta_no_sieg:
                n_dom = notas_dominio[chave]
                container_faltantes.controls.append(ft.ExpansionTile(title=ft.Text(f"Nota #{n_dom.get('nNF')} - Sobrando no Domínio", color=ft.Colors.ORANGE_800, weight="bold"), controls=[gerar_detalhe(n_dom, None, "dominio")]))

            if erros_valor > 0: painel_abas.selected_index = 1
            elif falta_no_dominio or falta_no_sieg: painel_abas.selected_index = 2
            else: painel_abas.selected_index = 0

            atualizar_dashboard_cards(len(notas_dominio), len(notas_sieg), erros_valor, len(falta_no_dominio) + len(falta_no_sieg))
            restaurar_botoes(pb)

        def restaurar_botoes(pb):
            btn_auditar.disabled = False
            btn_so_banco.disabled = False
            right_panel.content.controls.remove(pb)
            page.update()

        def atualizar_dashboard_cards(tot_dom, tot_sieg, tot_err, tot_falt):
            row_cards_resumo.controls = [
                criar_card_resumo("DOMÍNIO", tot_dom, ft.Icons.STORAGE, ft.Colors.BLUE, ft.Colors.BLUE_50),
                criar_card_resumo("SIEG", tot_sieg, ft.Icons.CLOUD, ft.Colors.INDIGO, ft.Colors.INDIGO_50),
                criar_card_resumo("DIVERGÊNCIAS", tot_err, ft.Icons.WARNING, ft.Colors.ORANGE, ft.Colors.ORANGE_50),
                criar_card_resumo("FALTANTES", tot_falt, ft.Icons.ERROR, ft.Colors.RED, ft.Colors.RED_50)
            ]
            row_cards_resumo.visible = True

        btn_auditar.on_click = lambda e: rodar_auditoria(e, apenas_banco=False)
        btn_so_banco.on_click = lambda e: rodar_auditoria(e, apenas_banco=True)

        painel_abas = ft.Tabs(
            selected_index=0, expand=True,
            tabs=[
                ft.Tab(text="1. Bateram (OK)", content=ft.Container(container_ok, padding=10)),
                ft.Tab(text="2. Divergências", content=ft.Container(container_erros, padding=10)),
                ft.Tab(text="3. Faltantes", content=ft.Container(container_faltantes, padding=10)),
                ft.Tab(text="4. Base Domínio", content=ft.Container(
                    content=ft.Column([
                        ft.Row([ft.ElevatedButton("Exportar CSV", icon=ft.Icons.DOWNLOAD, on_click=lambda _: export_dialog.save_file(file_name=f"{cnpj_selecionado}.csv", allowed_extensions=["csv"]))], alignment=ft.MainAxisAlignment.END),
                        ft.Row([tabela_dominio], scroll=ft.ScrollMode.AUTO, expand=True)
                    ], expand=True), padding=10
                ))
            ]
        )

        right_panel.content = ft.Column([
            ft.Row([
                ft.Column([
                    ft.Text(nome_empresa, size=28, weight="black", color=ft.Colors.BLUE_GREY_900),
                    ft.Text(f"CNPJ: {cnpj_selecionado}", size=14, color=ft.Colors.GREY_600)
                ])
            ]),
            ft.Card(
                elevation=0, color=ft.Colors.WHITE,
                content=ft.Container(
                    padding=20, border=ft.border.all(1, ft.Colors.GREY_200), border_radius=12,
                    content=ft.Column([
                        ft.Row([d_ini, d_fim, radio_tipo_doc, chk_entradas, chk_saidas], alignment=ft.MainAxisAlignment.START, spacing=20),
                        ft.Row([btn_auditar, btn_so_banco], spacing=15)
                    ], spacing=20)
                )
            ),
            row_cards_resumo,
            ft.Container(content=painel_abas, expand=True, bgcolor=ft.Colors.WHITE, border_radius=12, border=ft.border.all(1, ft.Colors.GREY_200), padding=10)
        ], expand=True, spacing=20)
        
        page.update()

    right_panel.content = ft.Container(
        content=ft.Column([
            ft.Icon(ft.Icons.DASHBOARD_CUSTOMIZE, size=80, color=ft.Colors.GREY_300),
            ft.Text("Selecione uma empresa ao lado para começar", size=18, color=ft.Colors.GREY_500, weight="bold")
        ], alignment=ft.MainAxisAlignment.CENTER, horizontal_alignment=ft.CrossAxisAlignment.CENTER),
        alignment=ft.alignment.center, expand=True
    )

    page.add(
        ft.Row([left_panel, right_panel], expand=True, spacing=0)
    )
    
    carregar_banco()

if __name__ == "__main__":
    ft.app(target=main)