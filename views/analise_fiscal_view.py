import flet as ft
import threading
from pathlib import Path
import os
import json
import subprocess
import re
from src.utils.fiscal_logic import FiscalLogic
from src.utils.logger import log_action

try:
    from src.utils.pre_analise import fazer_pre_analise
except ImportError:
    pass 

try:
    from src.utils.sieg_manager import SiegManager
except ImportError:
    SiegManager = None

COR_ESCURA = "#326b9b"
COR_MEDIA_1 = "#74a4cc"
COR_MEDIA_2 = "#74acd4"
COR_CLARA = "#a7d2eb"
COR_FUNDO = "#f4f8fb" 
COR_SOMBRA = "#1A326b9b" 

class AnaliseFiscalView(ft.Column):
    def __init__(self, page: ft.Page):
        super().__init__()
        self.page_instance = page
        self.expand = True
        self.spacing = 0
        self.logic = FiscalLogic()
        
        self.file_picker = ft.FilePicker(on_result=self.on_file_picker_result)
        self.page_instance.overlay.append(self.file_picker)
        self.page_instance.update() 
        
        self.current_picker_field = None 

        self.init_components()

        self.active_tab_label = "Configurações"
        self.open_tabs = ["Configurações", "Insights da IA"]
        
        self.tab_contents = {
            "Configurações": self.get_config_tab(),
            "Insights da IA": self.get_insight_tab()
        }

        self.tabs_row = ft.Row(scroll=ft.ScrollMode.AUTO, spacing=5)
        self.content_area = ft.Container(expand=True, padding=0, bgcolor=ft.Colors.TRANSPARENT)

        self.controls = [
            ft.Container(
                content=self.tabs_row,
                padding=ft.padding.only(left=20, top=10, right=20),
                border=ft.border.only(bottom=ft.border.BorderSide(1, ft.Colors.GREY_300)),
                bgcolor=ft.Colors.TRANSPARENT
            ),
            self.content_area
        ]

        self.render_tabs(initial=True)
        self.set_content("Configurações", initial=True)

    def render_tabs(self, initial=False):
        self.tabs_row.controls = []
        for label in self.open_tabs:
            is_active = (label == self.active_tab_label)
            self.tabs_row.controls.append(self.create_tab_button(label, is_active))
        if not initial:
            self.tabs_row.update()

    def create_tab_button(self, label, is_active):
        color = COR_ESCURA if is_active else ft.Colors.GREY_600
        bg_color = ft.Colors.WHITE if is_active else ft.Colors.TRANSPARENT
        icon = ft.Icons.SETTINGS if label == "Configurações" else ft.Icons.AUTO_AWESOME
        
        return ft.Container(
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
            ], alignment=ft.MainAxisAlignment.CENTER)
        )

    def switch_tab(self, label):
        if label != self.active_tab_label:
            self.active_tab_label = label
            self.render_tabs()
            self.set_content(label)

    def set_content(self, label, initial=False):
        if label in self.tab_contents:
            self.content_area.content = self.tab_contents[label]
            if not initial:
                self.content_area.update()

    def on_file_picker_result(self, e: ft.FilePickerResultEvent):
        if not self.current_picker_field: return

        if e.files and len(e.files) > 0:
            self.current_picker_field.value = e.files[0].path
            self.current_picker_field.update()
            self.validar_formulario()
        elif e.path:
            self.current_picker_field.value = e.path
            self.current_picker_field.update()
            self.validar_formulario()
            
        self.current_picker_field = None 

    def open_file_dialog(self, text_field, allowed_ext=None):
        self.current_picker_field = text_field
        self.file_picker.pick_files(allow_multiple=False, allowed_extensions=allowed_ext)

    def open_folder_dialog(self, text_field):
        self.current_picker_field = text_field
        self.file_picker.get_directory_path()

    def init_components(self):
        dropdown_style = self.get_tf_style()
        dropdown_style.pop("cursor_color", None)

        self.dd_setor = ft.Dropdown(
            label="Setor / Atividade",
            options=[
                ft.dropdown.Option("Comercio"),
                ft.dropdown.Option("Moveleiro"),
                ft.dropdown.Option("E-commerce"),
                ft.dropdown.Option("Invest"),
            ],
            value="Comercio",
            expand=True,
            **dropdown_style
        )
        self.dd_setor.on_change = self.validar_formulario

        self.sw_apenas_sped = ft.Switch(
            label="Modo Apenas SPED (Ignorar pasta de XMLs)",
            value=False,
            active_color=ft.Colors.RED_500
        )
        self.sw_apenas_sped.on_change = self.toggle_apenas_sped

        self.txt_sped = ft.TextField(label="Arquivo SPED Fiscal (.txt)", read_only=True, expand=True, **self.get_tf_style())
        self.txt_xml = ft.TextField(label="Pasta com os XMLs", read_only=True, expand=True, **self.get_tf_style())
        self.txt_regras = ft.TextField(label="Arquivo de Regras (Acumuladores)", read_only=True, expand=True, **self.get_tf_style())

        self.txt_contexto_ia = ft.TextField(
            label="Instruções Adicionais para a IA",
            hint_text="Ex: 'Sempre que o CFOP for 1151 o XML tem que ser 1151' ou 'Verificar notas de uso e consumo'...",
            multiline=True,
            min_lines=3,
            max_lines=5,
            border_color=COR_CLARA,
            focused_border_color=COR_ESCURA,
            text_size=13
        )

        self.ck_pis = ft.Checkbox(label="PIS", value=True, active_color=COR_ESCURA)
        self.ck_cofins = ft.Checkbox(label="COFINS", value=True, active_color=COR_ESCURA)
        self.ck_ncm = ft.Checkbox(label="NCM", value=True, active_color=COR_ESCURA)
        self.ck_ipi = ft.Checkbox(label="IPI", value=True, active_color=COR_ESCURA)
        self.ck_cst = ft.Checkbox(label="CST", value=True, active_color=COR_ESCURA)

        self.sw_cozivip = ft.Switch(label="Regra Cozivip (XML 5656 -> SPED 1653)", value=False, active_color=COR_ESCURA)
        self.sw_ncm = ft.Switch(label="Usar Regras Detalhadas (NCM)?", value=False, active_color=COR_ESCURA)
        self.sw_ncm.on_change = self.toggle_ncm
        
        self.txt_ncm = ft.TextField(label="Regras Detalhadas (.xlsx)", read_only=True, expand=True, **self.get_tf_style())
        self.btn_ncm = ft.IconButton(
            ft.Icons.RULE_FOLDER, icon_color=COR_ESCURA, tooltip="Selecionar Regras NCM",
            on_click=lambda _: self.open_file_dialog(self.txt_ncm, ["xlsx"])
        )
        self.row_ncm = ft.Row([self.txt_ncm, self.btn_ncm], visible=False)

        self.sw_apuracao = ft.Switch(label="Gerar Apuração (Preencher Template)?", value=False, active_color=COR_ESCURA)
        self.sw_apuracao.on_change = self.toggle_apuracao
        
        self.txt_template = ft.TextField(label="Arquivo Template (.xlsx)", read_only=True, expand=True, **self.get_tf_style())
        self.btn_template = ft.IconButton(
            ft.Icons.TABLE_VIEW, icon_color=COR_ESCURA, tooltip="Selecionar Template",
            on_click=lambda _: self.open_file_dialog(self.txt_template, ["xlsx"])
        )
        self.row_template = ft.Row([self.txt_template, self.btn_template], visible=False)

        self.btn_processar = ft.ElevatedButton(
            "INICIAR AUDITORIA COMPLETA",
            icon=ft.Icons.PLAY_ARROW,
            style=self.get_btn_style(),
            on_click=self.iniciar_pre_analise, 
            disabled=True
        )

        self.progress_bar = ft.ProgressBar(width=None, value=0, visible=False, color=COR_ESCURA, bgcolor=COR_CLARA)
        self.txt_status = ft.Text("Aguardando arquivos...", color=ft.Colors.GREY_700, weight="bold")
        
        self.log_insight = ft.ListView(expand=True, spacing=3, auto_scroll=True)
        self.lista_chaves_ia = ft.ListView(expand=True, spacing=5, auto_scroll=True)
        
        self.painel_lateral = ft.Container(
            visible=False,
            width=350,
            bgcolor=COR_FUNDO,
            border_radius=10,
            border=ft.border.all(1, COR_CLARA),
            padding=15,
            content=ft.Column([
                ft.Row([
                    ft.Icon(ft.Icons.WARNING_AMBER_ROUNDED, color=ft.Colors.AMBER_600),
                    ft.Text("Notas Suspeitas", weight="bold", size=16, color=COR_ESCURA)
                ]),
                ft.Text("Clique no ícone PDF para visualizar a nota no Sieg.", size=11, color=ft.Colors.GREY_600),
                ft.Divider(height=1, color=COR_CLARA),
                self.lista_chaves_ia
            ], expand=True)
        )

    def get_config_tab(self):
        return ft.Container(
            padding=30,
            content=ft.Column([
                ft.Text("Configurações da Análise", size=26, weight="w900", color=COR_ESCURA),
                self.get_accent_line(),
                
                ft.Column([
                    ft.Text("1. Atividade e Contexto", weight="bold", color=ft.Colors.GREY_800),
                    self.dd_setor,
                    self.txt_contexto_ia,
                ], spacing=10),
                
                ft.Divider(color=ft.Colors.GREY_200),
                
                ft.Column([
                    ft.Row([
                        ft.Text("2. Arquivos para Auditoria", weight="bold", color=ft.Colors.GREY_800), 
                        self.sw_apenas_sped
                    ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
                    
                    ft.Row([
                        self.txt_sped, 
                        ft.IconButton(
                            ft.Icons.DESCRIPTION, icon_color=COR_ESCURA, tooltip="Selecionar SPED",
                            on_click=lambda _: self.open_file_dialog(self.txt_sped, ["txt"])
                        )
                    ]),
                    
                    ft.Row([
                        self.txt_xml, 
                        ft.IconButton(
                            ft.Icons.FOLDER_OPEN, icon_color=COR_ESCURA, tooltip="Selecionar Pasta XML",
                            on_click=lambda _: self.open_folder_dialog(self.txt_xml)
                        )
                    ]),
                    
                    ft.Row([
                        self.txt_regras, 
                        ft.IconButton(
                            ft.Icons.RULE, icon_color=COR_ESCURA, tooltip="Selecionar Regras",
                            on_click=lambda _: self.open_file_dialog(self.txt_regras)
                        )
                    ]),
                ], spacing=5),

                ft.Divider(color=ft.Colors.GREY_200),

                ft.Column([
                    ft.Text("3. Personalização do Relatório (Colunas)", weight="bold", color=ft.Colors.GREY_800),
                    ft.Row([self.ck_pis, self.ck_cofins, self.ck_ncm, self.ck_ipi, self.ck_cst], wrap=True),
                ], spacing=5),

                ft.Divider(color=ft.Colors.GREY_200),
                
                ft.Text("Opções Extras:", weight="bold", color=ft.Colors.GREY_700, size=14),
                self.sw_cozivip, 
                self.sw_ncm, self.row_ncm,
                self.sw_apuracao, self.row_template,
                
                ft.Container(height=10),
                self.btn_processar,
                self.progress_bar,
                self.txt_status
            ], scroll=ft.ScrollMode.AUTO)
        )

    def get_insight_tab(self):
        self.row_insights = ft.Row([
            ft.Container(
                content=self.log_insight,
                expand=True,
                bgcolor="#1e1e1e",
                border_radius=10,
                padding=20,
                border=ft.border.all(1, ft.Colors.GREY_800)
            ),
            self.painel_lateral
        ], expand=True)

        return ft.Container(
            padding=30,
            content=ft.Column([
                ft.Text("Relatório Narrativo & Insights da IA", size=22, weight="bold", color=COR_ESCURA),
                ft.Text("Abaixo serão listados os erros e padrões identificados pela inteligência.", color=ft.Colors.GREY_600),
                self.row_insights,
                
                ft.Row([
                    ft.ElevatedButton("Limpar Terminal", icon=ft.Icons.DELETE_OUTLINE, on_click=self.limpar_terminal_ia),
                    ft.ElevatedButton("Exportar Relatório Escrito", icon=ft.Icons.PICTURE_AS_PDF, disabled=True)
                ], alignment=ft.MainAxisAlignment.END)
            ])
        )

    def limpar_terminal_ia(self, e=None):
        self.log_insight.controls.clear()
        self.lista_chaves_ia.controls.clear()
        self.painel_lateral.visible = False
        try: 
            self.row_insights.update()
            self.update()
        except: pass
        
    def registrar_chaves_ia(self, chaves: list):
        if not chaves: return

        self.painel_lateral.visible = True
        self.lista_chaves_ia.controls.clear()

        for chave in chaves:
            btn_baixar = ft.IconButton(
                icon=ft.Icons.PICTURE_AS_PDF, 
                icon_color=ft.Colors.RED_500, 
                tooltip=f"Visualizar PDF da nota no Sieg",
                on_click=lambda e, ch=chave: self.baixar_pdf_sieg_ia(ch)
            )
            linha = ft.Container(
                content=ft.Row([
                    ft.Text(f"{chave}", size=11, font_family="Consolas", selectable=True, expand=True, color=COR_ESCURA),
                    btn_baixar
                ]),
                bgcolor=ft.Colors.WHITE, border_radius=5, padding=5, border=ft.border.all(1, ft.Colors.GREY_300)
            )
            self.lista_chaves_ia.controls.append(linha)
            
        try: 
            self.painel_lateral.update()
            self.row_insights.update()
            self.page_instance.update() 
        except: pass

    def baixar_pdf_sieg_ia(self, chave: str):
        self.update_status(f"Conectando ao Sieg para baixar PDF da nota {chave}...", is_ai=True)
        def _download_pdf_thread():
            try:
                if SiegManager is None:
                    self.update_status("Erro: Classe SiegManager não foi carregada.", is_error=True, is_ai=True)
                    return

                cliente_sieg = SiegManager()
                downloads_path = str(Path.home() / "Downloads")
                sucesso, msg = cliente_sieg.download_flexible(chave, downloads_path, save_xml=False, save_pdf=True)
                
                if sucesso:
                    caminho_arquivo = os.path.join(downloads_path, "Sieg_Downloads", "PDF", f"{chave}.pdf")
                    self.update_status(f"PDF baixado com sucesso em: {caminho_arquivo}", is_ai=True)
                    try: os.startfile(caminho_arquivo)
                    except: self.update_status(f"Arquivo salvo, mas não abriu automaticamente.", is_ai=True)
                else:
                    self.update_status(f"Erro ao baixar do Sieg: {msg}", is_error=True, is_ai=True)
            except Exception as err:
                self.update_status(f"Erro na requisição Sieg: {str(err)}", is_error=True, is_ai=True)
                
        threading.Thread(target=_download_pdf_thread, daemon=True).start()

    def get_tf_style(self):
        return {
            "border_radius": 8, "border_color": COR_CLARA, "focused_border_color": COR_ESCURA,
            "cursor_color": COR_ESCURA, "content_padding": 15, "text_size": 13
        }

    def get_btn_style(self):
        return ft.ButtonStyle(
            bgcolor={ft.ControlState.DISABLED: ft.Colors.GREY_400, ft.ControlState.DEFAULT: COR_ESCURA},
            color=ft.Colors.WHITE, shape=ft.RoundedRectangleBorder(radius=8), elevation=3,
            padding=ft.padding.symmetric(horizontal=20, vertical=15)
        )

    def get_accent_line(self):
        return ft.Container(height=4, width=60, border_radius=2, gradient=ft.LinearGradient(colors=[COR_MEDIA_2, COR_CLARA]), margin=ft.margin.only(top=5, bottom=15))

    def toggle_apenas_sped(self, e):
        self.txt_xml.disabled = e.control.value
        if e.control.value: self.txt_xml.value = "" 
        self.validar_formulario()
        self.update()

    def toggle_ncm(self, e):
        self.row_ncm.visible = e.control.value
        if not e.control.value: self.txt_ncm.value = ""
        self.validar_formulario()
        self.update()

    def toggle_apuracao(self, e):
        self.row_template.visible = e.control.value
        if not e.control.value: self.txt_template.value = ""
        self.validar_formulario()
        self.update()

    def validar_formulario(self, e=None):
        setor = self.dd_setor.value
        xml = self.txt_xml.value
        sped = self.txt_sped.value
        regras = self.txt_regras.value
        apenas_sped = self.sw_apenas_sped.value
        
        pode_iniciar = False

        if setor == "Invest":
            if xml and (regras or self.txt_ncm.value): pode_iniciar = True
        else:
            if apenas_sped:
                if sped and regras: pode_iniciar = True
            else:
                if sped and xml and regras: pode_iniciar = True
            
        if self.sw_apuracao.value and not self.txt_template.value:
            pode_iniciar = False

        self.btn_processar.disabled = not pode_iniciar
        self.btn_processar.update()

    def update_status(self, message: str, is_error=False, is_ai=False):
        self.txt_status.value = message
        self.txt_status.color = ft.Colors.RED if is_error else COR_ESCURA
        
        if is_ai:
            color_log = ft.Colors.RED_300 if is_error else ft.Colors.AMBER_300
            self.log_insight.controls.append(ft.Text(f"> {message}", color=color_log, size=13, font_family="Consolas"))
            try: self.log_insight.update()
            except: pass
                
        try: self.txt_status.update()
        except: pass

    def toggle_loading(self, is_loading: bool):
        self.progress_bar.visible = is_loading
        self.btn_processar.disabled = is_loading
        try:
            self.progress_bar.update()
            self.btn_processar.update()
        except: pass

    def iniciar_pre_analise(self, e):
        if self.dd_setor.value == "Invest":
            self.iniciar_processamento(None)
            return

        if self.sw_apenas_sped.value:
            self.update_status("Modo Exclusivo de SPED ativado pelo usuário.")
            self.iniciar_processamento(None)
            return

        self.toggle_loading(True)
        self.progress_bar.value = None
        self.limpar_terminal_ia()
        self.update_status("Realizando varredura rápida de SPED e XMLs...")
        
        threading.Thread(target=self._run_pre_analise, daemon=True).start()

    def _run_pre_analise(self):
        try:
            chaves_enc, chaves_falta = fazer_pre_analise(self.txt_xml.value, self.txt_sped.value)
            self.update_status(f"Auditoria finalizada! {len(chaves_enc)} XMLs corretos e {len(chaves_falta)} faltantes.")
            self.mostrar_modal_auditoria(chaves_enc, chaves_falta)
        except Exception as e:
            self.update_status(f"Erro na pré-análise: {str(e)}", is_error=True)
            self.toggle_loading(False)

    def mostrar_modal_auditoria(self, chaves_encontradas, chaves_faltantes):
        self.toggle_loading(False)
        self.chaves_faltantes_originais = chaves_faltantes
        self.chaves_filtradas = chaves_faltantes
        self.pagina_atual = 1
        self.itens_por_pagina = 50 

        self.texto_resumo = ft.Text(weight="bold")
        self.lista_faltantes_ui = ft.ListView(height=230, spacing=5)
        
        self.tf_busca = ft.TextField(label="Buscar por Número da Nota ou Chave...", prefix_icon=ft.Icons.SEARCH, height=40, content_padding=10, text_size=12, border_color=COR_CLARA)
        self.tf_busca.on_change = self.filtrar_lista
        
        self.btn_ant = ft.IconButton(ft.Icons.ARROW_BACK_IOS, icon_size=14, on_click=self.pagina_anterior)
        self.btn_prox = ft.IconButton(ft.Icons.ARROW_FORWARD_IOS, icon_size=14, on_click=self.pagina_proxima)
        self.txt_paginacao = ft.Text(size=12, weight="bold")
        self.row_paginacao = ft.Row([self.btn_ant, self.txt_paginacao, self.btn_prox], alignment=ft.MainAxisAlignment.CENTER)

        self.btn_baixar_sieg = ft.ElevatedButton("Baixar Faltantes pelo Sieg", icon=ft.Icons.CLOUD_DOWNLOAD, bgcolor=COR_ESCURA, color=ft.Colors.WHITE, disabled=len(chaves_faltantes) == 0, on_click=lambda e: self.disparar_download_sieg(self.chaves_faltantes_originais))

        self.atualizar_view_lista()

        self.dialog_auditoria = ft.AlertDialog(
            title=ft.Text("Auditoria Prévia de Ficheiros", weight="w900", color=COR_ESCURA),
            content=ft.Container(
                width=650, height=480,
                content=ft.Column([
                    ft.Text("Resumo Inicial:", weight="bold"),
                    ft.Text(f"• XMLs Correspondentes Encontrados: {len(chaves_encontradas)}", color=ft.Colors.GREEN_700),
                    self.texto_resumo, ft.Divider(color=ft.Colors.GREY_300), self.tf_busca,
                    ft.Container(content=self.lista_faltantes_ui, height=250, border=ft.border.all(1, ft.Colors.GREY_300), border_radius=5, padding=10, bgcolor="#fafafa"),
                    self.row_paginacao, self.btn_baixar_sieg
                ], spacing=10)
            ),
            actions=[
                ft.TextButton("Cancelar", on_click=self.fechar_modal),
                ft.ElevatedButton("Gerar Planilha" if not chaves_faltantes else "Ignorar Faltas e Gerar Planilha", bgcolor=ft.Colors.GREEN_600, color=ft.Colors.WHITE, on_click=self.prosseguir_processamento)
            ],
            actions_alignment=ft.MainAxisAlignment.END,
        )
        try: self.page_instance.open(self.dialog_auditoria)
        except Exception:
            self.page_instance.overlay.append(self.dialog_auditoria)
            self.dialog_auditoria.open = True
            self.page_instance.update()

    def baixar_nota_individual(self, chave, btn_control):
        btn_control.disabled = True
        btn_control.icon_color = ft.Colors.AMBER_600
        try: btn_control.update()
        except: pass
        
        self.update_status(f"Conectando ao Sieg para baixar a nota {chave}...")
        
        def _download_thread():
            try:
                if SiegManager is None:
                    self.update_status("Erro: Classe SiegManager não foi carregada.", is_error=True)
                    return
                
                cliente_sieg = SiegManager()
                pasta_destino = self.txt_xml.value 
                
                if not pasta_destino:
                    pasta_destino = str(Path.home() / "Downloads" / "VmHub_XMLs_Faltantes")
                    os.makedirs(pasta_destino, exist_ok=True)
                
                sucesso, caminho_ou_erro = cliente_sieg.download_flexible(chave, pasta_destino, save_xml=True, save_pdf=False)
                
                if sucesso:
                    if chave in self.chaves_faltantes_originais: self.chaves_faltantes_originais.remove(chave)
                    if chave in self.chaves_filtradas: self.chaves_filtradas.remove(chave)
                    self.update_status(f"Nota {chave} baixada e salva na pasta de XMLs!")
                    self.atualizar_view_lista()
                else:
                    self.update_status(f"Erro ao baixar nota {chave}: {caminho_ou_erro}", is_error=True)
                    btn_control.disabled = False
                    btn_control.icon_color = ft.Colors.RED_600
                    try: btn_control.update()
                    except: pass
            except Exception as err:
                self.update_status(f"Erro ao baixar nota {chave}: {str(err)}", is_error=True)
                btn_control.disabled = False
                btn_control.icon_color = ft.Colors.RED_600
                try: btn_control.update()
                except: pass
                
        threading.Thread(target=_download_thread, daemon=True).start()

    def filtrar_lista(self, e):
        termo = self.tf_busca.value.strip().lower()
        if termo: self.chaves_filtradas = [c for c in self.chaves_faltantes_originais if termo in c.lower()]
        else: self.chaves_filtradas = self.chaves_faltantes_originais.copy()
        self.pagina_atual = 1
        self.atualizar_view_lista()

    def pagina_anterior(self, e):
        if self.pagina_atual > 1:
            self.pagina_atual -= 1
            self.atualizar_view_lista()

    def pagina_proxima(self, e):
        total_pag = max(1, (len(self.chaves_filtradas) - 1) // self.itens_por_pagina + 1)
        if self.pagina_atual < total_pag:
            self.pagina_atual += 1
            self.atualizar_view_lista()

    def atualizar_view_lista(self):
        self.lista_faltantes_ui.controls.clear()
        total_itens = len(self.chaves_filtradas)
        total_paginas = max(1, (total_itens - 1) // self.itens_por_pagina + 1)
        inicio = (self.pagina_atual - 1) * self.itens_por_pagina
        fim = inicio + self.itens_por_pagina
        chaves_da_pagina = self.chaves_filtradas[inicio:fim]

        if not self.chaves_faltantes_originais:
            self.lista_faltantes_ui.controls.append(ft.Text("Nenhum XML em falta.", color=ft.Colors.GREEN, weight="bold"))
            self.texto_resumo.value = "• XMLs Faltantes: 0"
            self.texto_resumo.color = ft.Colors.GREEN_700
            if hasattr(self, 'btn_baixar_sieg'):
                self.btn_baixar_sieg.disabled = True
                self.btn_baixar_sieg.text = "Baixar Faltantes pelo Sieg"
        elif not chaves_da_pagina:
            self.lista_faltantes_ui.controls.append(ft.Text("Nenhuma chave encontrada com este número.", color=ft.Colors.GREY))
            self.texto_resumo.value = f"• Buscando: 0 resultados"
        else:
            for chave in chaves_da_pagina:
                btn_baixar_uma = ft.IconButton(icon=ft.Icons.DOWNLOAD, icon_color=COR_ESCURA, icon_size=18, tooltip="Baixar apenas esta nota")
                btn_baixar_uma.on_click = lambda e, ch=chave, btn=btn_baixar_uma: self.baixar_nota_individual(ch, btn)
                linha_nota = ft.Container(content=ft.Row([ft.Text(f"❌ {chave}", color=ft.Colors.RED_700, size=13, font_family="Consolas", selectable=True), btn_baixar_uma], alignment=ft.MainAxisAlignment.SPACE_BETWEEN), padding=ft.padding.only(right=10))
                self.lista_faltantes_ui.controls.append(linha_nota)
                
            self.texto_resumo.value = f"• XMLs Faltantes: {len(self.chaves_faltantes_originais)}"
            self.texto_resumo.color = ft.Colors.RED_700
            if hasattr(self, 'btn_baixar_sieg'):
                self.btn_baixar_sieg.text = f"Baixar Faltantes pelo Sieg ({len(self.chaves_faltantes_originais)})"
                self.btn_baixar_sieg.disabled = False

        self.txt_paginacao.value = f"Página {self.pagina_atual} de {total_paginas}"
        self.btn_ant.disabled = (self.pagina_atual <= 1)
        self.btn_prox.disabled = (self.pagina_atual >= total_paginas)
        self.row_paginacao.visible = total_itens > self.itens_por_pagina

        try: self.dialog_auditoria.update()
        except: pass

    def fechar_modal(self, e=None):
        try: self.page_instance.close(self.dialog_auditoria)
        except Exception:
            self.dialog_auditoria.open = False
            self.page_instance.update()

    def prosseguir_processamento(self, e=None):
        self.fechar_modal()
        self.iniciar_processamento(None)

    def disparar_download_sieg(self, chaves_faltantes):
        self.fechar_modal()
        
        chaves_copia = list(chaves_faltantes)
        
        self.update_status(f"Iniciando conexão com o Sieg para {len(chaves_copia)} notas...")
        self.toggle_loading(True)
        self.progress_bar.value = 0 
        
        try:
            self.progress_bar.update()
            self.page_instance.update()
        except: pass

        threading.Thread(target=self._run_sieg_download, args=(chaves_copia,), daemon=True).start()

    def _run_sieg_download(self, chaves_faltantes):
        try:
            if SiegManager is None:
                self.update_status("Erro: Classe SiegManager não foi carregada.", is_error=True)
                self.toggle_loading(False)
                return

            cliente_sieg = SiegManager()
            pasta_destino = self.txt_xml.value 
            
            if not pasta_destino:
                pasta_destino = str(Path.home() / "Downloads" / "VmHub_XMLs_Faltantes")
                os.makedirs(pasta_destino, exist_ok=True)
            
            sucesso_count = 0
            total_chaves = len(chaves_faltantes)
            
            for i, chave in enumerate(chaves_faltantes):
                self.update_status(f"Baixando XML {i + 1} de {total_chaves}... (Sucesso: {sucesso_count})")
                
                self.progress_bar.value = (i + 1) / total_chaves
                try: 
                    self.progress_bar.update()
                    self.txt_status.update()
                except: pass

                sucesso, _ = cliente_sieg.download_flexible(chave, pasta_destino, save_xml=True, save_pdf=False)
                
                if sucesso:
                    sucesso_count += 1
                    if chave in self.chaves_faltantes_originais: 
                        self.chaves_faltantes_originais.remove(chave)
            
            self.update_status(f"Lote concluído! {sucesso_count} XMLs baixados para a pasta.")
            
            self.prosseguir_processamento()
            
        except Exception as err:
            self.update_status(f"Erro crítico ao baixar lote do Sieg: {str(err)}", is_error=True)
            self.toggle_loading(False)

    def iniciar_processamento(self, e):
        colunas_selecionadas = {
            "PIS": self.ck_pis.value, "COFINS": self.ck_cofins.value,
            "NCM": self.ck_ncm.value, "IPI": self.ck_ipi.value, "CST": self.ck_cst.value
        }
        
        regra_cozivip_ativa = self.sw_cozivip.value

        self.toggle_loading(True)
        self.progress_bar.value = None
        self.limpar_terminal_ia()
        
        if self.txt_contexto_ia.value:
            self.update_status("A IA está processando as regras e analisando dados...", is_ai=True)
        else:
            self.update_status("Iniciando motor de análise e cruzamento pesado...")
        
        threading.Thread(target=self._run_logic, args=(colunas_selecionadas, regra_cozivip_ativa), daemon=True).start()

    def _run_logic(self, colunas, regra_cozivip_ativa):
        try:
            resultado = self.logic.processar_analise(
                setor=self.dd_setor.value, pasta_xml=self.txt_xml.value, arquivo_sped=self.txt_sped.value,
                arquivo_regras=self.txt_regras.value, arquivo_regras_ncm=self.txt_ncm.value if self.sw_ncm.value else None,
                arquivo_template=self.txt_template.value if self.sw_apuracao.value else None,
                contexto_ia=self.txt_contexto_ia.value, colunas_report=colunas, view_context=self,
                regra_cozivip=regra_cozivip_ativa 
            )
            self.update_status(f"FIM: {resultado}")
        except Exception as e:
            self.update_status(f"ERRO CRÍTICO: {str(e)}", is_error=True, is_ai=True)
        finally:
            self.progress_bar.value = 1
            self.toggle_loading(False)

    def fechar_modal_uso_consumo(self, e=None):
        try: 
            self.page_instance.close(self.dialog_uso_consumo)
        except Exception:
            self.dialog_uso_consumo.open = False
            self.page_instance.update()

    def mostrar_modal_uso_consumo(self, chaves):
        self.lista_uso_consumo_ui = ft.ListView(height=300, spacing=5)
        
        for chave in chaves:
            btn_baixar_pdf = ft.IconButton(
                icon=ft.Icons.PICTURE_AS_PDF, 
                icon_color=ft.Colors.RED_700, 
                tooltip="Baixar PDF da Nota (Sieg)", 
                on_click=lambda e, ch=chave: self.baixar_pdf_sieg_ia(ch)
            )
            linha = ft.Container(
                content=ft.Row([
                    ft.Text(f"📌 {chave}", color=COR_ESCURA, size=13, font_family="Consolas", selectable=True, expand=True), 
                    btn_baixar_pdf
                ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
                padding=ft.padding.only(right=10),
                border=ft.border.only(bottom=ft.border.BorderSide(1, ft.Colors.GREY_200)) 
            )
            self.lista_uso_consumo_ui.controls.append(linha)

        self.dialog_uso_consumo = ft.AlertDialog(
            title=ft.Row([
                ft.Icon(ft.Icons.INFO_OUTLINE, color=ft.Colors.AMBER_700),
                ft.Text("Notas de Uso e Consumo", weight="w900", color=COR_ESCURA)
            ]),
            content=ft.Container(
                width=650, height=400,
                content=ft.Column([
                    ft.Text(f"Foram encontradas {len(chaves)} notas contendo o termo 'uso e consumo' no campo de observações do XML.", weight="bold", color=ft.Colors.GREY_800),
                    ft.Container(
                        content=self.lista_uso_consumo_ui, 
                        border=ft.border.all(1, ft.Colors.GREY_300), 
                        border_radius=5, 
                        padding=10, 
                        expand=True,
                        bgcolor="#fafafa"
                    )
                ], spacing=10)
            ),
            actions=[
                ft.TextButton("Fechar", on_click=self.fechar_modal_uso_consumo)
            ],
            actions_alignment=ft.MainAxisAlignment.END,
        )
        
        try: 
            self.page_instance.open(self.dialog_uso_consumo)
        except Exception:
            self.page_instance.overlay.append(self.dialog_uso_consumo)
            self.dialog_uso_consumo.open = True
            self.page_instance.update()