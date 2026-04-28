import flet as ft
from src.utils.conciliacao_logic import ConciliacaoLogic
from src.utils.extrator_pdf_logic import ExtratorPDFLogic
import math
import threading
import pandas as pd

COR_ESCURA = "#326b9b"
COR_MEDIA_1 = "#74a4cc"
COR_MEDIA_2 = "#74acd4"
COR_CLARA = "#a7d2eb"
COR_FUNDO = "#f4f8fb" 
COR_SOMBRA = "#1A326b9b"

class ContabilView(ft.Column):
    def __init__(self, page: ft.Page):
        super().__init__()
        self.page_instance = page
        self.expand = True
        self.spacing = 0

        self.file_picker = ft.FilePicker(on_result=self.on_file_picker_result)
        self.page_instance.overlay.append(self.file_picker)
        self.page_instance.update() 
        
        self.logic = ConciliacaoLogic()
        self.extrator_logic = ExtratorPDFLogic()
        
        self.current_picker = None 
        self.dados_completos = []
        self.nome_db_em_edicao = "" 

        self.extrator_pdf_path = None

        self.active_tab_label = "Menu"
        self.open_tabs = ["Menu"]
        self.tab_contents = {}

        self.tabs_row = ft.Row(scroll=ft.ScrollMode.AUTO, spacing=5)
        self.content_area = ft.Container(expand=True, padding=30, bgcolor=ft.Colors.TRANSPARENT)

        self.setup_conciliacao_ui()
        self.init_menu()

        self.controls = [
            ft.Container(
                padding=ft.padding.only(left=30, top=20, right=30), 
                content=ft.Column([
                    ft.Row([
                        ft.Icon(ft.Icons.ACCOUNT_BALANCE, size=32, color=COR_ESCURA),
                        ft.Text("Módulo Contábil", size=28, weight="w900", color=COR_ESCURA)
                    ], spacing=10),
                    self.get_accent_line()
                ], spacing=0)
            ),
            ft.Container(
                content=self.tabs_row,
                padding=ft.padding.only(left=20, top=10, right=20),
                border=ft.border.only(bottom=ft.border.BorderSide(1, ft.Colors.GREY_300)),
                bgcolor=ft.Colors.TRANSPARENT
            ),
            self.content_area
        ]
        
        self.render_tabs(initial=True)
        self.set_content("Menu", initial=True)
        self.carregar_tabela_db(is_init=True) 

    def get_tf_style(self):
        return {
            "border_radius": 8, "border_color": COR_CLARA,
            "focused_border_color": COR_ESCURA, "cursor_color": COR_ESCURA,
            "content_padding": 15, "text_size": 13
        }

    def get_dropdown_style(self):
        return {
            "border_radius": 8, "border_color": COR_CLARA,
            "focused_border_color": COR_ESCURA, "content_padding": 15, "text_size": 13
        }

    def get_btn_style(self, is_primary=True):
        bg = COR_ESCURA if is_primary else ft.Colors.WHITE
        fg = ft.Colors.WHITE if is_primary else COR_ESCURA
        border = ft.border.BorderSide(1, COR_ESCURA) if not is_primary else None
        return ft.ButtonStyle(
            bgcolor=bg, color=fg, shape=ft.RoundedRectangleBorder(radius=8),
            elevation=3 if is_primary else 0, side=border,
            padding=ft.padding.symmetric(horizontal=20, vertical=15)
        )

    def get_accent_line(self):
        return ft.Container(
            height=4, width=60, border_radius=2,
            gradient=ft.LinearGradient(colors=[COR_MEDIA_2, COR_CLARA]),
            margin=ft.margin.only(top=5, bottom=10)
        )

    def build_card_container(self, content_list):
        return ft.Container(
            padding=30, margin=ft.margin.symmetric(vertical=15),
            bgcolor=ft.Colors.WHITE, border_radius=15, border=ft.border.all(1, ft.Colors.GREY_200),
            shadow=ft.BoxShadow(spread_radius=1, blur_radius=10, color=COR_SOMBRA),
            content=ft.Column(content_list, scroll=ft.ScrollMode.AUTO), expand=True
        )

    def render_tabs(self, initial=False):
        self.tabs_row.controls = []
        for label in self.open_tabs:
            is_active = (label == self.active_tab_label)
            color = COR_ESCURA if is_active else ft.Colors.GREY_600
            bg_color = ft.Colors.WHITE if is_active else ft.Colors.TRANSPARENT
            icon = ft.Icons.GRID_VIEW if label == "Menu" else ft.Icons.DESCRIPTION
            
            tab_btn = ft.Container(
                padding=ft.padding.symmetric(horizontal=16, vertical=12),
                bgcolor=bg_color,
                border=ft.border.only(
                    bottom=ft.border.BorderSide(3 if is_active else 0, COR_ESCURA),
                    top=ft.border.BorderSide(1, ft.Colors.GREY_200) if is_active else None,
                    left=ft.border.BorderSide(1, ft.Colors.GREY_200) if is_active else None,
                    right=ft.border.BorderSide(1, ft.Colors.GREY_200) if is_active else None,
                ),
                border_radius=ft.border_radius.only(top_left=8, top_right=8),
                on_click=lambda e, l=label: self.switch_tab(l),
                ink=True,
                content=ft.Row([
                    ft.Icon(icon, size=16, color=color),
                    ft.Text(label, color=color, weight=ft.FontWeight.BOLD if is_active else ft.FontWeight.NORMAL),
                    ft.IconButton(
                        ft.Icons.CLOSE, icon_size=14, icon_color=ft.Colors.GREY_400,
                        on_click=lambda e, l=label: self.close_tab(l), visible=(label != "Menu")
                    )
                ], alignment=ft.MainAxisAlignment.CENTER)
            )
            self.tabs_row.controls.append(tab_btn)
        if not initial: 
            self.safe_update()

    def switch_tab(self, label):
        if label != self.active_tab_label:
            self.active_tab_label = label
            self.render_tabs()
            self.set_content(label)

    def close_tab(self, label):
        if label in self.open_tabs:
            self.open_tabs.remove(label)
            if self.active_tab_label == label: self.switch_tab("Menu")
            else: self.render_tabs()

    def set_content(self, label, initial=False):
        if label in self.tab_contents:
            self.content_area.content = self.tab_contents[label]
            if not initial: 
                self.safe_update()

    def safe_update(self):
        if getattr(self, "page", None):
            self.update()

    def init_menu(self):
        self.tab_contents["Menu"] = ft.Column(
            scroll=ft.ScrollMode.AUTO,
            controls=[
                ft.Text("Ferramentas Contábeis", size=32, weight="bold", color=COR_ESCURA),
                self.get_accent_line(),
                ft.Text("Selecione um módulo para iniciar sua operação:", color=ft.Colors.GREY_600, size=16),
                ft.Container(height=20),
                ft.Row(wrap=True, spacing=20, run_spacing=20, controls=[
                    self.create_card("Conciliação Contábil", ft.Icons.COMPARE_ARROWS, "Cruzar relatórios do sistema com balancetes.", self.open_conciliacao_tab),
                    self.create_card("Conversor de Extrato", ft.Icons.DOCUMENT_SCANNER, "Converte extratos bancários em PDF para Excel.", self.open_extrator_pdf_tab),
                ])
            ]
        )

    def create_card(self, title, icon, desc, on_click):
        return ft.Card(
            elevation=10, 
            content=ft.Container(
                width=280, height=190, padding=25, ink=True, on_click=on_click,
                bgcolor=ft.Colors.WHITE, border_radius=15,
                border=ft.border.only(top=ft.border.BorderSide(4, COR_ESCURA)),
                shadow=ft.BoxShadow(spread_radius=1, blur_radius=10, color=COR_SOMBRA),
                content=ft.Column([
                    ft.Container(content=ft.Icon(icon, size=35, color=COR_ESCURA), padding=12, bgcolor=COR_FUNDO, border_radius=50),
                    ft.Text(title, size=16, weight="w900", color=COR_ESCURA, text_align="center"),
                    ft.Text(desc, size=13, color=ft.Colors.GREY_600, text_align="center"),
                ], alignment="center", horizontal_alignment="center")
            )
        )

    def on_file_picker_result(self, e: ft.FilePickerResultEvent):
        if e.files and len(e.files) > 0:
            self.on_file_result(e.files[0].path)
        elif e.path:
            self.on_save_result(e.path)
        else:
            pass

    def pick_file(self, target, text_field):
        self.current_picker = target
        self.file_picker.pick_files(allow_multiple=False)

    def request_save_extrator(self, e):
        self.current_picker = 'save_extrator'
        self.file_picker.save_file(dialog_title="Salvar Extrato Excel", file_name="Extrato_Convertido.xlsx", allowed_extensions=["xlsx"])

    def salvar_relatorio(self, e):
        self.current_picker = 'save_conciliacao'
        self.file_picker.save_file(dialog_title="Salvar Relatório", file_name="Relatorio_Conciliacao.xlsx", allowed_extensions=["xlsx"])

    def open_extrator_pdf_tab(self, e):
        label = "Conversor de Extrato"
        if label not in self.open_tabs:
            self.open_tabs.append(label)
            
            self.txt_pdf_extrator = ft.TextField(label="1. Extrato Bancário em PDF (Escaneado ou Digital)", read_only=True, expand=True, prefix_icon=ft.Icons.PICTURE_AS_PDF, **self.get_tf_style())
            
            self.lbl_status_extrator = ft.Text("Aguardando PDF do Extrato...", weight="bold", color=COR_ESCURA)
            self.progresso_extrator = ft.ProgressBar(visible=False, color=COR_ESCURA, bgcolor=COR_CLARA)
            self.log_view_extrator = ft.ListView(expand=True, spacing=5, auto_scroll=True)
            
            self.btn_executar_extrator = ft.ElevatedButton(
                "Iniciar Conversão para Excel", icon=ft.Icons.AUTO_FIX_HIGH, 
                on_click=self.request_save_extrator, disabled=True, style=self.get_btn_style()
            )

            controls = [
                ft.Row([self.txt_pdf_extrator, ft.IconButton(ft.Icons.FOLDER, icon_color=COR_ESCURA, on_click=lambda _: self.pick_file('pdf_api', self.txt_pdf_extrator))]),
                ft.Container(height=10),
                ft.Row([self.btn_executar_extrator], alignment=ft.MainAxisAlignment.CENTER),
                self.progresso_extrator,
                ft.Row([self.lbl_status_extrator], alignment=ft.MainAxisAlignment.CENTER),
                ft.Divider(height=20),
                ft.Text("Logs do Processamento", size=16, weight="bold", color=COR_ESCURA),
                ft.Container(
                    content=self.log_view_extrator, bgcolor="#1E1E1E", height=200, padding=15, border_radius=8
                )
            ]
            
            self.tab_contents[label] = ft.Column([
                ft.Text("Leitura Automática de Extrato Bancário", size=28, weight="w900", color=COR_ESCURA),
                self.get_accent_line(),
                ft.Text("O sistema fará a leitura ótica (OCR) do Extrato em PDF e criará uma nova planilha Excel com as transações.", color=ft.Colors.GREY_600, size=14),
                ft.Container(height=10),
                self.build_card_container(controls)
            ], expand=True, scroll=ft.ScrollMode.AUTO)

        self.switch_tab(label)

    def log_extrator(self, msg, cor=ft.Colors.WHITE):
        self.log_view_extrator.controls.append(ft.Text(msg, size=13, color=cor, font_family="Consolas"))
        try:
            self.log_view_extrator.scroll_to(offset=-1, duration=100)
            self.safe_update()
        except: pass

    def verificar_prontidao_extrator(self):
        if self.extrator_pdf_path:
            self.btn_executar_extrator.disabled = False
            self.lbl_status_extrator.value = "Pronto para processamento."
            self.safe_update()

    def run_extrator_thread(self, saida_path):
        self.btn_executar_extrator.disabled = True
        self.progresso_extrator.visible = True
        self.lbl_status_extrator.value = "Processando arquivo... Aguarde."
        self.lbl_status_extrator.color = COR_ESCURA
        self.log_view_extrator.controls.clear()
        self.safe_update()

        def task():
            sucesso, msg = self.extrator_logic.processar_pdf(
                self.extrator_pdf_path, 
                saida_path, 
                self.log_extrator
            )
            
            self.lbl_status_extrator.value = msg
            self.lbl_status_extrator.color = ft.Colors.GREEN_700 if sucesso else ft.Colors.RED_700
            self.btn_executar_extrator.disabled = False
            self.progresso_extrator.visible = False
            self.safe_update()

        threading.Thread(target=task).start()

    def open_conciliacao_tab(self, e):
        label = "Conciliação Contábil"
        if label not in self.open_tabs:
            self.open_tabs.append(label)
            self.tab_contents[label] = self.abas_conciliacao_originais 
        self.switch_tab(label)

    def setup_conciliacao_ui(self):
        self.pagina_atual = 0
        self.itens_por_pagina = 50
        self.total_paginas = 1
        
        self.txt_paginacao = ft.Text("Página 1 de 1", size=13, weight="bold", color=COR_ESCURA)
        self.btn_pag_ant = ft.IconButton(ft.Icons.ARROW_BACK_IOS, on_click=self.pagina_anterior, disabled=True, icon_size=16, icon_color=COR_ESCURA)
        self.btn_pag_prox = ft.IconButton(ft.Icons.ARROW_FORWARD_IOS, on_click=self.proxima_pagina, disabled=True, icon_size=16, icon_color=COR_ESCURA)

        self.pagination_controls = ft.Container(
            content=ft.Row([self.btn_pag_ant, self.txt_paginacao, self.btn_pag_prox], alignment=ft.MainAxisAlignment.CENTER),
            padding=5, bgcolor=COR_FUNDO, border_radius=8, border=ft.border.all(1, ft.Colors.GREY_200)
        )

        self.btn_processar = ft.ElevatedButton("Processar Conciliação", icon=ft.Icons.PLAY_ARROW, style=ft.ButtonStyle(bgcolor=ft.Colors.GREEN_600, color=ft.Colors.WHITE, shape=ft.RoundedRectangleBorder(radius=8), padding=15), on_click=self.run_conciliacao)
        self.btn_salvar_aprendizado = ft.ElevatedButton("Salvar Aprendizado & Recalcular", icon=ft.Icons.SAVE, style=ft.ButtonStyle(bgcolor=ft.Colors.ORANGE_600, color=ft.Colors.WHITE, shape=ft.RoundedRectangleBorder(radius=8), padding=15), on_click=lambda e: self.run_conciliacao(e, apenas_recruzar=True), visible=False)
        self.btn_exportar = ft.ElevatedButton("Baixar Relatório Excel", icon=ft.Icons.DOWNLOAD, style=self.get_btn_style(), on_click=self.salvar_relatorio, disabled=True)

        self.txt_busca_modal = ft.TextField(label="Digite para pesquisar a conta...", autofocus=True, **self.get_tf_style())
        self.txt_busca_modal.on_change = self.filtrar_busca_modal
        
        self.lista_resultados_busca = ft.ListView(expand=True, height=200)
        self.modal_pesquisa = ft.AlertDialog(
            modal=True, shape=ft.RoundedRectangleBorder(radius=15), bgcolor=ft.Colors.WHITE,
            title=ft.Text("Localizar Conta no Balancete", color=COR_ESCURA, weight="bold"),
            content=ft.Container(content=ft.Column([self.txt_busca_modal, ft.Text("Clique na conta abaixo para selecionar:", size=12, color=ft.Colors.GREY_600), self.lista_resultados_busca]), height=300, width=500),
            actions=[ft.TextButton("Cancelar", on_click=lambda e: self.fechar_modais(), style=ft.ButtonStyle(color=ft.Colors.GREY_700))],
        )

        self.dd_selecao_balancete = ft.Dropdown(label="Selecione (Top 100 contas)...", hint_text="Use a Lupa para buscar outras", width=400, options=[], menu_height=300, **self.get_dropdown_style())
        self.modal_correcao = ft.AlertDialog(
            modal=True, shape=ft.RoundedRectangleBorder(radius=15), bgcolor=ft.Colors.WHITE,
            title=ft.Text("Vincular Manualmente", color=COR_ESCURA, weight="bold"),
            content=ft.Column([ft.Text("Qual conta do Balancete corresponde a esta?", color=ft.Colors.GREY_800), ft.Text("Obs: O dropdown carrega poucas contas para não travar. Use a Lupa se não achar.", size=11, color=ft.Colors.GREY_500), ft.Container(height=5), self.dd_selecao_balancete], height=150, tight=True),
            actions=[
                ft.TextButton("Cancelar", on_click=lambda e: self.fechar_modais(), style=ft.ButtonStyle(color=ft.Colors.GREY_700)),
                ft.ElevatedButton("Salvar como Provisão", style=ft.ButtonStyle(bgcolor=ft.Colors.RED_500, color=ft.Colors.WHITE, shape=ft.RoundedRectangleBorder(radius=8)), on_click=lambda e: self.salvar_correcao_manual(e, is_provisao=True)),
                ft.ElevatedButton("Salvar Vínculo", on_click=self.salvar_correcao_manual, style=self.get_btn_style()),
            ], actions_alignment=ft.MainAxisAlignment.END
        )

        self.txt_balancete = ft.TextField(label="Arquivo Balancete (Excel/CSV)", expand=True, read_only=True, **self.get_tf_style())
        self.txt_database = ft.TextField(label="Arquivo Database (Relatório Sistema)", expand=True, read_only=True, **self.get_tf_style())
        
        self.dd_bal_conta = ft.Dropdown(label="Coluna da Conta (Ex: A)", width=250, disabled=True, **self.get_dropdown_style())
        self.dd_bal_nome = ft.Dropdown(label="Coluna do Nome (Ex: B)", width=250, disabled=True, **self.get_dropdown_style())
        self.dd_bal_valor = ft.Dropdown(label="Coluna do Valor (Ex: C)", width=250, disabled=True, **self.get_dropdown_style())
        self.row_cols_balancete = ft.Row([self.dd_bal_conta, self.dd_bal_nome, self.dd_bal_valor], wrap=True, visible=False)

        self.dd_db_nome = ft.Dropdown(label="Coluna do Nome DB (Ex: A)", width=300, disabled=True, **self.get_dropdown_style())
        self.dd_db_valor = ft.Dropdown(label="Coluna do Valor DB (Ex: B)", width=300, disabled=True, **self.get_dropdown_style())
        self.row_cols_database = ft.Row([self.dd_db_nome, self.dd_db_valor], wrap=True, visible=False)

        self.dd_tipo = ft.Dropdown(label="Tipo de Análise", options=[ft.dropdown.Option("RECEBER"), ft.dropdown.Option("PAGAR")], value="RECEBER", width=300, **self.get_dropdown_style())
        self.switch_ia = ft.Switch(label="Usar IA Auditora", value=False, active_color=COR_ESCURA)
        self.status_txt = ft.Text("Selecione os arquivos para começar.", color=ft.Colors.GREY_600)
        self.progress_bar = ft.ProgressBar(visible=False, color=COR_ESCURA, bgcolor=COR_CLARA)

        self.dd_filtro_status = ft.Dropdown(
            label="Filtrar Resultados", value="TODOS", width=300, **self.get_dropdown_style(),
            options=[ft.dropdown.Option("TODOS", "Todos"), ft.dropdown.Option("ERROS", "Apenas Divergências/Erros"), ft.dropdown.Option("OK", "Apenas Conciliados (OK)"), ft.dropdown.Option("SOBRAS", "Apenas Sobras")]
        )
        self.dd_filtro_status.on_change = self.aplicar_filtro_visual

        self.table_results = ft.DataTable(
            columns=[ft.DataColumn(ft.Text(c, color=COR_ESCURA, weight="bold")) for c in ["Status", "Nome Database", "Ações", "Valor DB", "Valor Bal", "Diferença"]],
            rows=[], border=ft.border.all(1, ft.Colors.TRANSPARENT), horizontal_lines=ft.border.BorderSide(1, ft.Colors.GREY_100), heading_row_color=COR_CLARA, data_row_min_height=60, data_row_max_height=60
        )
        self.table_conciliados = ft.DataTable(
            columns=[ft.DataColumn(ft.Text(c, color=COR_ESCURA, weight="bold")) for c in ["Status", "Nome Database", "Nome Balancete", "Valor DB", "Valor Bal", "Diferença"]],
            rows=[], border=ft.border.all(1, ft.Colors.TRANSPARENT), horizontal_lines=ft.border.BorderSide(1, ft.Colors.GREY_100), heading_row_color=COR_CLARA, data_row_min_height=50, data_row_max_height=50
        )
        self.table_db = ft.DataTable(
            columns=[ft.DataColumn(ft.Text(c, color=COR_ESCURA, weight="bold")) for c in ["Nome no Database", "Vinculado a", "Ação"]],
            rows=[], border=ft.border.all(1, ft.Colors.TRANSPARENT), horizontal_lines=ft.border.BorderSide(1, ft.Colors.GREY_100), heading_row_color=COR_CLARA, width=800, data_row_min_height=50, data_row_max_height=50
        )
        self.txt_search_db = ft.TextField(label="Pesquisar Vínculo...", suffix_icon=ft.Icons.SEARCH, **self.get_tf_style())
        self.txt_search_db.on_change = self.filtrar_tabela_db

        self.page_instance.overlay.extend([self.modal_correcao, self.modal_pesquisa])
        self.page_instance.update()

        view_config = self.build_card_container([
            ft.Text("1. Importação de Arquivos", size=18, weight="bold", color=COR_ESCURA),
            ft.Row([self.txt_balancete, ft.IconButton(ft.Icons.FOLDER_OPEN, icon_color=COR_ESCURA, on_click=lambda _: self.pick_file('bal', self.txt_balancete))]),
            self.row_cols_balancete, ft.Container(height=10),
            ft.Row([self.txt_database, ft.IconButton(ft.Icons.FOLDER_OPEN, icon_color=COR_ESCURA, on_click=lambda _: self.pick_file('db', self.txt_database))]),
            self.row_cols_database, ft.Divider(color=ft.Colors.GREY_200, height=30),
            ft.Text("2. Configurações de Execução", size=18, weight="bold", color=COR_ESCURA),
            ft.Row([self.dd_tipo, self.switch_ia], vertical_alignment=ft.CrossAxisAlignment.CENTER), ft.Container(height=20), 
            ft.Row([self.btn_processar, self.btn_salvar_aprendizado, self.btn_exportar]), ft.Container(height=15), 
            self.progress_bar, self.status_txt
        ])

        view_analise = self.build_card_container([
            ft.Row([ft.Text("Divergências", size=22, weight="bold", color=COR_ESCURA), self.pagination_controls, self.dd_filtro_status], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
            ft.Divider(color=ft.Colors.GREY_200),
            ft.Container(content=ft.Column([self.table_results], scroll=ft.ScrollMode.ALWAYS), expand=True, border=ft.border.all(1, ft.Colors.GREY_200), border_radius=8)
        ])

        view_conciliados = self.build_card_container([
            ft.Text("Itens Conciliados Automaticamente", size=22, weight="bold", color=ft.Colors.GREEN_700),
            ft.Divider(color=ft.Colors.GREY_200),
            ft.Container(content=ft.Column([self.table_conciliados], scroll=ft.ScrollMode.ALWAYS), expand=True, border=ft.border.all(1, ft.Colors.GREY_200), border_radius=8)
        ])

        view_db = self.build_card_container([
            ft.Row([ft.Text("Memória (De-Para)", size=22, weight="bold", color=COR_ESCURA), ft.ElevatedButton("Atualizar", icon=ft.Icons.REFRESH, on_click=lambda _: self.carregar_tabela_db(), style=self.get_btn_style(False))], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
            ft.Row([self.txt_search_db]), ft.Divider(color=ft.Colors.GREY_200),
            ft.Container(content=ft.Column([self.table_db], scroll=ft.ScrollMode.ALWAYS), expand=True, border=ft.border.all(1, ft.Colors.GREY_200), border_radius=8)
        ])

        self.conciliacao_views = [view_config, view_analise, view_conciliados, view_db]
        self.conciliacao_content_area = ft.Container(content=self.conciliacao_views[0], expand=True)

        def make_inner_tab(icon, title, idx):
            is_active = (idx == 0)
            return ft.Container(
                content=ft.Row([
                    ft.Icon(icon, color=ft.Colors.WHITE if is_active else COR_ESCURA),
                    ft.Text(title, color=ft.Colors.WHITE if is_active else COR_ESCURA, weight="bold")
                ]),
                bgcolor=COR_ESCURA if is_active else ft.Colors.TRANSPARENT,
                padding=ft.padding.symmetric(horizontal=15, vertical=10),
                border_radius=8,
                ink=True,
                on_click=lambda e, i=idx: self.change_inner_tab(i)
            )

        self.inner_tabs_row = ft.Row([
            make_inner_tab(ft.Icons.SETTINGS, "Configuração", 0),
            make_inner_tab(ft.Icons.WARNING_AMBER_ROUNDED, "Análise", 1),
            make_inner_tab(ft.Icons.CHECK_CIRCLE_OUTLINE, "Conciliados", 2),
            make_inner_tab(ft.Icons.STORAGE, "Banco de Vínculos", 3),
        ])

        self.abas_conciliacao_originais = ft.Column([
            ft.Container(content=self.inner_tabs_row, padding=ft.padding.only(bottom=10)),
            self.conciliacao_content_area
        ], expand=True)

    def change_inner_tab(self, idx):
        self.conciliacao_content_area.content = self.conciliacao_views[idx]
        for i, btn in enumerate(self.inner_tabs_row.controls):
            is_active = (i == idx)
            btn.bgcolor = COR_ESCURA if is_active else ft.Colors.TRANSPARENT
            btn.content.controls[0].color = ft.Colors.WHITE if is_active else COR_ESCURA
            btn.content.controls[1].color = ft.Colors.WHITE if is_active else COR_ESCURA
        self.safe_update()

    def get_excel_column_name(self, n):
        name = ''
        n += 1 
        while n > 0:
            n, remainder = divmod(n - 1, 26)
            name = chr(65 + remainder) + name
        return name

    def on_file_result(self, path):
        if self.current_picker == 'pdf_api':
            self.extrator_pdf_path = path
            self.txt_pdf_extrator.value = path
            self.txt_pdf_extrator.update()
            self.verificar_prontidao_extrator()
            return
            
        self.progress_bar.visible = True
        self.status_txt.value = "Lendo arquivo..."
        self.safe_update()
        
        def processar_leitura():
            try:
                df = pd.DataFrame()
                if path.lower().endswith(('.xls', '.xlsx', '.xlsm')):
                    df = pd.read_excel(path, header=None, nrows=1) 
                elif path.lower().endswith('.csv'):
                    df = pd.read_csv(path, sep=None, header=None, nrows=1, encoding='latin-1', engine='python')
                
                if df.empty:
                    raise Exception("O arquivo parece estar vazio ou não pôde ser lido.")

                num_colunas = len(df.columns)
                
                opcoes = [ft.dropdown.Option(self.get_excel_column_name(i)) for i in range(num_colunas)]
                
                if self.current_picker == 'bal':
                    self.txt_balancete.value = path
                    self.dd_bal_conta.options = self.dd_bal_nome.options = self.dd_bal_valor.options = opcoes
                    self.dd_bal_conta.disabled = self.dd_bal_nome.disabled = self.dd_bal_valor.disabled = False
                    self.row_cols_balancete.visible = True
                elif self.current_picker == 'db':
                    self.txt_database.value = path
                    self.dd_db_nome.options = self.dd_db_valor.options = opcoes
                    self.dd_db_nome.disabled = self.dd_db_valor.disabled = False
                    self.row_cols_database.visible = True
                
                self.status_txt.value = "Carregado! Selecione as colunas de acordo com as letras no Excel."
                self.status_txt.color = ft.Colors.GREEN
            except Exception as ex:
                self.status_txt.value = f"Erro: {ex}"
                self.status_txt.color = ft.Colors.RED
            finally:
                self.progress_bar.visible = False
                self.safe_update()
        threading.Thread(target=processar_leitura).start()

    def on_save_result(self, path):
        if self.current_picker == 'save_extrator':
            self.run_extrator_thread(path)
            return

        if self.current_picker == 'save_conciliacao':
            sucesso, msg = self.logic.exportar_relatorio_excel(path)
            self.page_instance.snack_bar = ft.SnackBar(ft.Text(msg), bgcolor=ft.Colors.GREEN if sucesso else ft.Colors.RED)
            self.page_instance.snack_bar.open = True
            self.page_instance.update()

    def pagina_anterior(self, e):
        if self.pagina_atual > 0:
            self.pagina_atual -= 1
            self.aplicar_filtro_visual(None, manter_pagina=True)

    def proxima_pagina(self, e):
        if self.pagina_atual < self.total_paginas - 1:
            self.pagina_atual += 1
            self.aplicar_filtro_visual(None, manter_pagina=True)

    def atualizar_controles_paginacao(self):
        self.txt_paginacao.value = f"Página {self.pagina_atual + 1} de {max(1, self.total_paginas)}"
        self.btn_pag_ant.disabled = (self.pagina_atual == 0)
        self.btn_pag_prox.disabled = (self.pagina_atual >= self.total_paginas - 1)
        self.safe_update()

    def carregar_tabela_db(self, is_init=False):
        self.db_cache = self.logic.listar_vinculos_db()
        self.filtrar_tabela_db(is_init=is_init)

    def filtrar_tabela_db(self, e=None, is_init=False):
        filtro = self.txt_search_db.value.upper() if self.txt_search_db.value else ""
        self.table_db.rows = []
        for db, bal in getattr(self, 'db_cache', []):
            if filtro in db or filtro in bal:
                cor = ft.Colors.PINK_600 if "[PROVISÃO]" in str(db) else ft.Colors.BLACK87
                self.table_db.rows.append(ft.DataRow(cells=[
                    ft.DataCell(ft.Text(db, color=cor)), ft.DataCell(ft.Text(bal, weight="bold", color=COR_ESCURA)),
                    ft.DataCell(ft.IconButton(icon=ft.Icons.DELETE, icon_color=ft.Colors.RED_400, on_click=lambda _, n=db: self.deletar_vinculo_db(n))),
                ]))
        if not is_init:
            self.safe_update()

    def deletar_vinculo_db(self, nome_db):
        if self.logic.remover_vinculo_permanente(str(nome_db).replace(" [PROVISÃO]", "")):
            self.carregar_tabela_db()

    def abrir_busca_avancada(self, e, nome_db):
        self.nome_db_em_edicao = nome_db
        self.txt_busca_modal.value = ""
        self.opcoes_cache = self.logic.obter_opcoes_correcao()
        self.modal_pesquisa.open = True
        self.filtrar_busca_modal(None)
        self.safe_update()

    def filtrar_busca_modal(self, e):
        filtro = self.txt_busca_modal.value.upper()
        self.lista_resultados_busca.controls = [
            ft.ListTile(title=ft.Text(opt, size=13), on_click=lambda _, val=opt: self.selecionar_da_busca(val))
            for opt in self.opcoes_cache if filtro in str(opt).upper()
        ][:50]
        if getattr(self, "page", None):
            self.lista_resultados_busca.update()

    def selecionar_da_busca(self, valor_bal):
        self.fechar_modais()
        self.processar_salvamento(valor_bal)

    def abrir_seletor_manual(self, e, nome_db):
        self.nome_db_em_edicao = nome_db
        self.dd_selecao_balancete.options = [ft.dropdown.Option(str(n)) for n in self.logic.obter_opcoes_correcao()[:100]]
        self.modal_correcao.open = True
        self.safe_update()

    def fechar_modais(self):
        self.modal_correcao.open = self.modal_pesquisa.open = False
        self.safe_update()

    def salvar_correcao_manual(self, e, is_provisao=False):
        if self.dd_selecao_balancete.value or is_provisao:
            self.fechar_modais()
            self.processar_salvamento(self.dd_selecao_balancete.value, is_provisao)

    def processar_salvamento(self, novo_bal, is_provisao=False):
        self.logic.adicionar_vinculo_manual(self.nome_db_em_edicao, novo_bal, is_provisao=is_provisao)
        for row in self.dados_completos:
            if str(row['Nome DB']).replace(" (Agrupado)", "") == self.nome_db_em_edicao:
                row['Nome Bal'], row['Valor Bal'] = (novo_bal, self.logic.obter_saldo_conta(novo_bal)) if novo_bal else ("-", 0.0)
                row['Status'] = "PROVISÃO" if is_provisao else "OK (Manual)"
                row['Diferença'] = row['Valor DB'] - row['Valor Bal']
                break
        self.aplicar_filtro_visual(None, manter_pagina=True)
        self.btn_salvar_aprendizado.visible, self.btn_exportar.disabled = True, True
        self.carregar_tabela_db()

    def run_conciliacao(self, e, apenas_recruzar=False):
        if not self.txt_balancete.value or not self.txt_database.value: return
        self.progress_bar.visible = True
        self.btn_processar.disabled = True
        self.status_txt.value = "Iniciando processamento..."
        self.status_txt.color = COR_ESCURA
        self.safe_update()

        def processar():
            try:
                if not apenas_recruzar:
                    ok_bal, m_b = self.logic.processar_balancete(self.txt_balancete.value, self.dd_tipo.value, self.dd_bal_conta.value, self.dd_bal_nome.value, self.dd_bal_valor.value)
                    if not ok_bal:
                        self.status_txt.value = f"Erro no Balancete: {m_b}"
                        self.status_txt.color = "red"
                        return 
                    
                    ok_db, m_d = self.logic.processar_database(self.txt_database.value, self.dd_db_nome.value, self.dd_db_valor.value)
                    if not ok_db:
                        self.status_txt.value = f"Erro no Database: {m_d}"
                        self.status_txt.color = "red"
                        return

                self.dados_completos = self.logic.executar_conciliacao(usar_ia=self.switch_ia.value if not apenas_recruzar else False)
                self.aplicar_filtro_visual(None)
                self.btn_exportar.disabled = False
                self.status_txt.value = "Conciliação concluída com sucesso!"
                self.status_txt.color = "green"
                
                if not apenas_recruzar: 
                    self.change_inner_tab(1) 
                    
            except Exception as ex: 
                self.status_txt.value = f"Erro Fatal na Lógica: {ex}"
                self.status_txt.color = "red"
            finally:
                self.progress_bar.visible = False
                self.btn_processar.disabled = False
                self.safe_update()
                
        threading.Thread(target=processar).start()

    def aplicar_filtro_visual(self, e, manter_pagina=False):
        filtro = self.dd_filtro_status.value
        df = [r for r in self.dados_completos if filtro == "TODOS" or (filtro == "OK" and ("OK" in str(r['Status']) or "PROVISÃO" in str(r['Status']))) or (filtro == "SOBRAS" and "SOBRA" in str(r['Status'])) or (filtro == "ERROS" and not ("OK" in str(r['Status']) or "PROVISÃO" in str(r['Status']) or "SOBRA" in str(r['Status'])))]
        if not manter_pagina: self.pagina_atual = 0
        self.fill_results_table(df)
        self.fill_conciliados_table([r for r in self.dados_completos if "OK" in str(r['Status']) or "PROVISÃO" in str(r['Status'])])

    def fill_results_table(self, data):
        self.total_paginas = max(1, math.ceil(len(data) / self.itens_por_pagina))
        self.table_results.rows = []
        for r in data[self.pagina_atual * self.itens_por_pagina : (self.pagina_atual + 1) * self.itens_por_pagina]:
            st = str(r['Status'])
            cor = ft.Colors.GREEN_700 if "OK" in st else (ft.Colors.PINK_600 if "PROVISÃO" in st else ft.Colors.RED_700)
            acao = ft.DataCell(ft.Text(r['Nome Bal'])) if "SOBRA" in st else ft.DataCell(ft.Row([ft.TextButton(text=r['Nome Bal'] if r['Nome Bal'] != "-" else "VINCULAR", on_click=lambda e, n=r['Nome DB']: self.abrir_seletor_manual(e, n)), ft.IconButton(ft.Icons.SEARCH, on_click=lambda e, n=r['Nome DB']: self.abrir_busca_avancada(e, n))]))
            self.table_results.rows.append(ft.DataRow(cells=[ft.DataCell(ft.Text(st, color=cor)), ft.DataCell(ft.Text(r['Nome DB'], width=220)), acao, ft.DataCell(ft.Text(f"{r['Valor DB']:,.2f}")), ft.DataCell(ft.Text(f"{r['Valor Bal']:,.2f}")), ft.DataCell(ft.Text(f"{r['Diferença']:,.2f}", color=cor))]))
        self.atualizar_controles_paginacao()

    def fill_conciliados_table(self, data):
        self.table_conciliados.rows = [ft.DataRow(cells=[ft.DataCell(ft.Text(str(r['Status']), color=ft.Colors.GREEN_700)), ft.DataCell(ft.Text(str(r['Nome DB']), width=220)), ft.DataCell(ft.Text(str(r['Nome Bal']))), ft.DataCell(ft.Text(f"{r['Valor DB']:,.2f}")), ft.DataCell(ft.Text(f"{r['Valor Bal']:,.2f}")), ft.DataCell(ft.Text(f"{r['Diferença']:,.2f}"))]) for r in data[:100]]