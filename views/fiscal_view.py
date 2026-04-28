import flet as ft
import os
import threading
import time
from datetime import datetime
import google.generativeai as genai

from src.utils.sped_parser import process_sped_file
from src.utils.report_generator import generate_fiscal_report
from src.utils.sped_filter_logic import SpedFilterLogic
from src.utils.keys_extractor_logic import KeysExtractorLogic
from src.utils.sieg_manager import SiegManager
from src.utils.difal_logic import DifalLogic
from src.utils.logger import log_action
from src.utils.nfse_logic import NfseLogic
from src.utils.gerador_planilha_fiscal import GeradorPlanilhaFiscal
from src.utils.conferencia_notas_logic import auditar_notas
from src.utils.auditoria_ia_logic import extrair_dados_nfse_com_ia, gerar_txt_importacao, gerar_excel_auditoria
from src.api.super_tools import SuperTools 

try:
    from src.teste_sieg import run_sieg_automation
except ImportError:
    run_sieg_automation = None

COR_ESCURA = "#326b9b"
COR_MEDIA_1 = "#74a4cc"
COR_MEDIA_2 = "#74acd4"
COR_CLARA = "#a7d2eb"
COR_FUNDO = "#f4f8fb" 
COR_SOMBRA = "#1A326b9b"

class FiscalView(ft.Column):
    def __init__(self, page: ft.Page):
        super().__init__()
        self.page_instance = page
        self.expand = True
        self.spacing = 0

        self.file_picker = ft.FilePicker(on_result=self.on_file_picker_result)
        self.page_instance.overlay.append(self.file_picker)
        self.page_instance.update()

        self.chat_session = None
        self.ai_selected_file = None
        self.setup_ai()

        self.filter_logic = SpedFilterLogic()
        self.keys_logic = KeysExtractorLogic()
        self.sieg_manager = SiegManager()
        self.difal_logic = DifalLogic()
        self.nfse_logic = NfseLogic()
        self.gerador_1401_logic = GeradorPlanilhaFiscal()

        self.current_action = None
        self.pending_input_path = None
        self.pending_filter_dates = None
        self.keys_found_list = []
        
        self.sieg_output_folder = None
        self.simple_download_folder = None

        self.difal_data_summary = []
        self.difal_data_details = []
        self.difal_errors_list = []
        
        self.active_tab_label = "Menu"
        self.open_tabs = ["Menu"]
        self.tab_contents = {}

        self.tabs_row = ft.Row(scroll=ft.ScrollMode.AUTO, spacing=5)
        self.content_area = ft.Container(expand=True, padding=30, bgcolor=ft.Colors.TRANSPARENT)

        self.controls = [
            ft.Container(
                content=self.tabs_row,
                padding=ft.padding.only(left=20, top=10, right=20),
                border=ft.border.only(bottom=ft.border.BorderSide(1, ft.Colors.GREY_300)),
                bgcolor=ft.Colors.TRANSPARENT
            ),
            self.content_area
        ]

        self.init_menu()
        self.render_tabs(initial=True)
        self.set_content("Menu", initial=True)

    def setup_ai(self):
        try:
            api_key = "AIzaSyBCOfYsxp7bjARJfhvhPvSTRv5Fpi0y96Q"
            if api_key:
                genai.configure(api_key=api_key)
                tools_list = [
                    SuperTools.executar_sql, SuperTools.ler_arquivo, SuperTools.filtrar_sped,
                    SuperTools.extrair_chaves_sped, SuperTools.baixar_xml_sieg,
                    SuperTools.analisar_sped_resumo, SuperTools.consultar_dados_cnpj,
                    SuperTools.verificar_mudancas_banco, SuperTools.gerar_excel_sped,
                    SuperTools.gerar_planilha_dinamica, 
                    SuperTools.listar_empresas_legalizacao, SuperTools.adicionar_empresa_legalizacao,
                    SuperTools.atualizar_status_documento_legalizacao, SuperTools.deletar_empresa_legalizacao,
                    SuperTools.iniciar_conciliacao_contabil, SuperTools.resumo_conciliacao_contabil
                ]

                model = genai.GenerativeModel(
                    model_name="gemini-2.5-pro",
                    tools=tools_list,
                    system_instruction="""
                    ATUAÇÃO: Você é a IA Central do Sistema VmHub. Você tem permissões de ROOT no sistema inteiro.
                    CAPACIDADES:
                    1. FISCAL: Ler arquivos, rodar SQL, filtrar SPEDs, baixar notas XML/PDF via Sieg.
                    2. LEGALIZAÇÃO: Adicionar empresas, listar cadastros, atualizar status de documentos.
                    3. CONTÁBIL: Iniciar conciliação contábil automatizada e consultar os resumos.
                    DIRETRIZES DE RELATÓRIOS E CONSULTA DE CNPJ:
                    - Para consultar APENAS UM CNPJ rapidamente, use a ferramenta 'consultar_dados_cnpj'.
                    - Se o usuário enviar uma LISTA DE CNPJs, pedir para filtrar empresas (ex: "apenas empresas do Simples", ou por CNAE), ou pedir colunas específicas (ex: "quero só a Razão Social"), você OBRIGATORIAMENTE deve usar a ferramenta 'gerar_planilha_dinamica'.
                    - Ao usar 'gerar_planilha_dinamica', preencha os parâmetros de forma inteligente baseando-se no pedido do usuário para gerar um único arquivo em lote.
                    - Você está integrada no painel Fiscal, mas DEVE responder a comandos de Legalização e Contábil.
                    - Seja técnico, direto e proativo.
                    """
                )
                self.chat_session = model.start_chat(enable_automatic_function_calling=True)
            else:
                print("AVISO: Chave de API não configurada.")
        except Exception as e:
            print(f"Erro ao configurar IA: {e}")

    def get_tf_style(self):
        return {
            "border_radius": 8,
            "border_color": COR_CLARA,
            "focused_border_color": COR_ESCURA,
            "cursor_color": COR_ESCURA,
            "content_padding": 15
        }

    def get_btn_style(self, is_primary=True):
        bg = COR_ESCURA if is_primary else ft.Colors.WHITE
        fg = ft.Colors.WHITE if is_primary else COR_ESCURA
        border = ft.border.BorderSide(1, COR_ESCURA) if not is_primary else None
        return ft.ButtonStyle(
            bgcolor=bg, color=fg,
            shape=ft.RoundedRectangleBorder(radius=8),
            elevation=3 if is_primary else 0,
            side=border,
            padding=ft.padding.symmetric(horizontal=20, vertical=15)
        )

    def get_accent_line(self):
        return ft.Container(
            height=4, width=60, border_radius=2,
            gradient=ft.LinearGradient(colors=[COR_MEDIA_2, COR_CLARA]),
            margin=ft.margin.only(top=5, bottom=15)
        )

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
        
        if label == "Assistente IA": icon = ft.Icons.AUTO_AWESOME
        elif label == "Menu": icon = ft.Icons.GRID_VIEW
        else: icon = ft.Icons.DESCRIPTION
        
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
            on_click=lambda e: self.switch_tab(label),
            ink=True,
            content=ft.Row([
                ft.Icon(icon, size=16, color=color),
                ft.Text(label, color=color, weight=ft.FontWeight.BOLD if is_active else ft.FontWeight.NORMAL),
                ft.IconButton(
                    ft.Icons.CLOSE, icon_size=14, icon_color=ft.Colors.GREY_400,
                    on_click=lambda e, l=label: self.close_tab(l),
                    visible=(label != "Menu")
                )
            ], alignment=ft.MainAxisAlignment.CENTER)
        )

    def close_tab(self, label):
        if label in self.open_tabs:
            self.open_tabs.remove(label)
            if label in self.tab_contents:
                del self.tab_contents[label]
            if self.active_tab_label == label:
                self.switch_tab("Menu")
            else:
                self.render_tabs()

    def switch_tab(self, label):
        if label != self.active_tab_label:
            log_action(f"Navegação: Usuário abriu a aba '{label}'")
            self.active_tab_label = label
            self.render_tabs()
            self.set_content(label)

    def set_content(self, label, initial=False):
        if label in self.tab_contents:
            self.content_area.content = self.tab_contents[label]
            if not initial:
                self.content_area.update()

    def init_menu(self):
        self.tab_contents["Menu"] = ft.Column(
            scroll=ft.ScrollMode.AUTO,
            controls=[
                ft.Text("Ferramentas Fiscais", size=32, weight="bold", color=COR_ESCURA),
                self.get_accent_line(),
                ft.Text("Selecione um módulo para iniciar sua operação:", color=ft.Colors.GREY_600, size=16),
                ft.Container(height=20),
                ft.Row(wrap=True, spacing=20, run_spacing=20, controls=[
                    self.create_card("Assistente IA", ft.Icons.AUTO_AWESOME, "Automação e Análise com IA VmHub.", self.open_ai_tab, is_ai=True),
                    self.create_card("Download Avulso", ft.Icons.DOWNLOAD_FOR_OFFLINE, "Baixar XML/PDF individual por Chave de Acesso.", self.open_sieg_simple_tab),
                    self.create_card("SIEG em Lote", ft.Icons.CLOUD_DOWNLOAD, "Baixar notas em massa de múltiplas empresas.", self.open_sieg_mass_tab),
                    self.create_card("SPED Contribuições", ft.Icons.TABLE_CHART, "Processar arquivo e gerar planilha fiscal.", self.open_contrib_tab),
                    self.create_card("Filtro por Data", ft.Icons.DATE_RANGE, "Filtrar período do SPED de forma rápida.", self.open_filter_tab),
                    self.create_card("Extrator de Chaves", ft.Icons.VPN_KEY, "Extrair chaves do SPED e Baixar XMLs.", self.open_keys_tab),
                    self.create_card("Relatório DIFAL", ft.Icons.MONETIZATION_ON, "Extrair e calcular totais de DIFAL/FCP.", self.open_difal_tab),
                    self.create_card("Relatório NFSe", ft.Icons.PICTURE_AS_PDF, "Gerar PDF padronizado de notas de serviço.", self.open_nfse_tab),
                    self.create_card("Apuração 14.01", ft.Icons.RECEIPT_LONG, "Gerar base de ICMS para notas XML (Regra 14.01).", self.open_gerador_1401_tab),
                    self.create_card("Conferência de Notas", ft.Icons.FACT_CHECK, "Cruzar planilha Excel com valores de PDF.", self.open_conferencia_tab),
                    self.create_card("Auditoria IA PDF", ft.Icons.DOCUMENT_SCANNER, "Auditar notas do PDF e gerar Excel usando Gemini.", self.open_auditoria_ia_tab, is_ai=True),
                ])
            ]
        )

    def create_card(self, title, icon, desc, on_click, is_ai=False):
        cor_destaque = "#8E24AA" if is_ai else COR_ESCURA 
        return ft.Card(
            elevation=10,
            content=ft.Container(
                width=280, height=190, padding=25, ink=True, on_click=on_click,
                bgcolor=ft.Colors.WHITE,
                border_radius=15,
                border=ft.border.only(top=ft.border.BorderSide(4, cor_destaque)),
                shadow=ft.BoxShadow(spread_radius=1, blur_radius=10, color=COR_SOMBRA),
                content=ft.Column([
                    ft.Container(
                        content=ft.Icon(icon, size=35, color=cor_destaque), 
                        padding=12, 
                        bgcolor=ft.Colors.PURPLE_50 if is_ai else COR_FUNDO, 
                        border_radius=50
                    ),
                    ft.Text(title, size=16, weight="w900", color=COR_ESCURA, text_align="center"),
                    ft.Text(desc, size=13, color=ft.Colors.GREY_600, text_align="center"),
                ], alignment="center", horizontal_alignment="center")
            )
        )

    def on_file_picker_result(self, e: ft.FilePickerResultEvent):
        if e.files and len(e.files) > 0:
            if self.current_action == 'ai_file':
                self.on_ai_file_result(e.files)
            else:
                self.on_open_file_result(e.files)
        elif e.path:
            if str(self.current_action).startswith('save_'):
                self.on_save_file_result(e.path)
            else:
                self.on_folder_result(e.path)

    def request_open_file(self, action_type, extensions=None):
        self.current_action = action_type
        exts = extensions if extensions else ["txt"]
        self.file_picker.pick_files(allow_multiple=False, allowed_extensions=exts)

    def on_open_file_result(self, files):
        if not files: return
        file_path = files[0].path
        log_action(f"Arquivo Selecionado para '{self.current_action}': {file_path}")
        
        if self.current_action == 'contrib':
            self.contrib_path_input.value = file_path
            self.contrib_path_input.update()
        elif self.current_action == 'filter':
            self.filter_path_input.value = file_path
            self.filter_path_input.update()
        elif self.current_action == 'keys':
            self.keys_path_input.value = file_path
            self.keys_path_input.update()
        elif self.current_action == 'gerador_1401_xml':
            self.gerador_1401_path_input.value = file_path
            self.gerador_1401_path_input.update()
        elif self.current_action == 'conf_excel':
            self.conf_excel_input.value = file_path
            self.conf_excel_input.update()
        elif self.current_action == 'conf_pdf':
            self.conf_pdf_input.value = file_path
            self.conf_pdf_input.update()
        elif self.current_action == 'auditoria_ia_pdf':
            self.auditoria_ia_pdf_input.value = file_path
            self.auditoria_ia_pdf_input.update()

    def request_folder_simple(self):
        self.current_action = 'sieg_simple_output'
        self.file_picker.get_directory_path()

    def request_folder_sieg(self):
        self.current_action = 'sieg_output'
        self.file_picker.get_directory_path()

    def request_download_folder(self, e):
        self.current_action = 'download_xml'
        self.file_picker.get_directory_path()

    def request_folder_difal(self):
        self.current_action = 'difal_folder'
        self.file_picker.get_directory_path()

    def request_folder_nfse(self):
        self.current_action = 'nfse_folder'
        self.file_picker.get_directory_path()

    def on_folder_result(self, path):
        if not path: return
        log_action(f"Pasta Selecionada para '{self.current_action}': {path}")

        if self.current_action == 'download_xml':
            self.run_download_thread(path)
        elif self.current_action == 'difal_folder':
            self.difal_folder_input.value = path
            self.difal_folder_input.update()
        elif self.current_action == 'nfse_folder':
            self.nfse_folder_input.value = path
            self.nfse_folder_input.update()
        elif self.current_action == 'sieg_output':
            self.sieg_output_folder = path
            self.sieg_output_field.value = path
            self.sieg_output_field.update()
        elif self.current_action == 'sieg_simple_output':
            self.simple_download_folder = path
            self.simple_download_field.value = path
            self.simple_download_field.update()

    def on_save_file_result(self, output_path):
        if not output_path: return
        log_action(f"Salvando arquivo de saída ({self.current_action}) em: {output_path}")

        if self.current_action == 'save_filter':
            self.run_filter_logic_thread(output_path)
        elif self.current_action == 'save_keys':
            self.run_keys_logic_thread(output_path)
        elif self.current_action == 'save_difal':
            sucesso, msg = self.difal_logic.gerar_excel(
                self.difal_data_summary, self.difal_data_details, 
                output_path, self.chk_detailed_report.value
            )
            self.difal_status.value = f"Salvo: {msg}" if sucesso else f"Erro: {msg}"
            self.difal_status.color = "green" if sucesso else "red"
            self.difal_status.update()
        elif self.current_action == 'save_gerador_1401':
            self.run_gerador_1401_thread(output_path)
        elif self.current_action == 'save_conferencia':
            self.run_conferencia_thread(output_path)
        elif self.current_action == 'save_auditoria_ia':
            self.run_auditoria_ia_thread(output_path)

    def open_ai_tab(self, e):
        label = "Assistente IA"
        if label not in self.open_tabs:
            self.open_tabs.append(label)
            self.chat_history_view = ft.Column(scroll=ft.ScrollMode.AUTO, expand=True, spacing=15)
            initial_bubble = ft.Container(
                content=ft.Text("Olá! Sou a IA do VmHub. Como posso te ajudar a agilizar seu trabalho hoje?", color=COR_ESCURA, selectable=True),
                bgcolor=COR_CLARA,
                padding=15, border_radius=ft.border_radius.only(top_left=15, top_right=15, bottom_right=15),
                alignment=ft.alignment.center_left,
                margin=ft.margin.only(right=80)
            )
            self.chat_history_view.controls.append(ft.Row([initial_bubble], alignment=ft.MainAxisAlignment.START))

            self.ai_input_field = ft.TextField(
                hint_text="Digite sua solicitação ou dúvida...", 
                expand=True, multiline=True, shift_enter=True,
                on_submit=self.send_ai_message,
                **self.get_tf_style()
            )
            self.ai_file_label = ft.Text("Nenhum arquivo", size=12, color=ft.Colors.GREY)
            self.ai_loading = ft.ProgressBar(visible=False, color=COR_ESCURA, bgcolor=COR_CLARA)
            
            self.tab_contents[label] = ft.Column([
                ft.Container(
                    content=ft.Row([
                        ft.Icon(ft.Icons.AUTO_AWESOME, color="#8E24AA", size=30), 
                        ft.Column([
                            ft.Text("IA Controladora (Gemini)", weight="w900", size=20, color=COR_ESCURA),
                            ft.Text("Análises avançadas e execuções automáticas.", size=12, color=COR_MEDIA_1)
                        ], spacing=2)
                    ]), 
                    padding=15, bgcolor=ft.Colors.WHITE, border_radius=10, border=ft.border.all(1, ft.Colors.GREY_200)
                ),
                ft.Container(
                    content=self.chat_history_view, 
                    expand=True, padding=20, 
                    bgcolor=ft.Colors.WHITE,
                    border=ft.border.all(1, ft.Colors.GREY_200), border_radius=10
                ),
                self.ai_loading,
                ft.Container(
                    content=ft.Column([
                        ft.Row([ft.Icon(ft.Icons.ATTACH_FILE, size=14, color=COR_MEDIA_1), self.ai_file_label]),
                        ft.Row([
                            ft.IconButton(ft.Icons.ATTACH_FILE, icon_color=COR_MEDIA_1, on_click=self.pick_ai_file), 
                            self.ai_input_field, 
                            ft.FloatingActionButton(icon=ft.Icons.SEND, bgcolor=COR_ESCURA, shape=ft.CircleBorder(), on_click=self.send_ai_message)
                        ])
                    ]), 
                    padding=10, bgcolor=ft.Colors.WHITE, border_radius=10, border=ft.border.all(1, ft.Colors.GREY_200)
                )
            ])
        self.switch_tab(label)

    def pick_ai_file(self, e):
        self.current_action = 'ai_file'
        self.file_picker.pick_files()

    def on_ai_file_result(self, files):
        if files:
            self.ai_selected_file = files[0].path
            self.ai_file_label.value = f"Anexado: {files[0].name}"
            self.ai_file_label.color = COR_ESCURA
            self.ai_file_label.weight = "bold"
            self.ai_file_label.update()

    def add_chat_bubble(self, text, is_user):
        bubble = ft.Container(
            content=ft.Text(text, color=ft.Colors.WHITE if is_user else COR_ESCURA, selectable=True),
            bgcolor=COR_ESCURA if is_user else COR_FUNDO,
            border=ft.border.all(1, COR_CLARA) if not is_user else None,
            padding=15, 
            border_radius=ft.border_radius.only(
                top_left=15, top_right=15, 
                bottom_left=15 if is_user else 0, 
                bottom_right=0 if is_user else 15
            ),
            alignment=ft.alignment.center_right if is_user else ft.alignment.center_left,
            margin=ft.margin.only(left=80 if is_user else 0, right=0 if is_user else 80)
        )
        self.chat_history_view.controls.append(
            ft.Row([bubble], alignment=ft.MainAxisAlignment.END if is_user else ft.MainAxisAlignment.START)
        )
        if self.chat_history_view.page:
            self.chat_history_view.update()
            self.chat_history_view.scroll_to(offset=-1, duration=300)

    def send_ai_message(self, e):
        text = self.ai_input_field.value
        if not text: return
        self.add_chat_bubble(text, is_user=True)
        self.ai_input_field.value = ""
        self.ai_input_field.update()
        self.ai_loading.visible = True
        self.ai_loading.update()

        def task():
            try:
                if not self.chat_session: self.setup_ai()
                prompt = text
                if self.ai_selected_file:
                    prompt += f"\n\n[SISTEMA] Arquivo anexo: {self.ai_selected_file}"
                    self.ai_selected_file = None
                    self.ai_file_label.value = "Nenhum arquivo"
                    try: self.ai_file_label.update()
                    except: pass
                
                response = self.chat_session.send_message(prompt)
                self.add_chat_bubble(response.text, is_user=False)
            except Exception as ex:
                self.add_chat_bubble(f"Erro de Comunicação: {str(ex)}", is_user=False)
            finally:
                self.ai_loading.visible = False
                try: self.ai_loading.update()
                except: pass
        threading.Thread(target=task).start()

    def build_tool_container(self, label, description, content_controls):
        return ft.Column([
            ft.Text(label, size=28, weight="w900", color=COR_ESCURA),
            self.get_accent_line(),
            ft.Text(description, color=ft.Colors.GREY_600, size=14),
            ft.Container(height=10),
            ft.Container(
                content=ft.Column(content_controls, spacing=15, scroll=ft.ScrollMode.AUTO),
                padding=30, bgcolor=ft.Colors.WHITE, border_radius=15,
                border=ft.border.all(1, ft.Colors.GREY_200),
                shadow=ft.BoxShadow(spread_radius=1, blur_radius=10, color=COR_SOMBRA),
                expand=True
            )
        ], expand=True, scroll=ft.ScrollMode.AUTO)

    def open_sieg_simple_tab(self, e):
        label = "Download Avulso"
        if label not in self.open_tabs:
            self.open_tabs.append(label)
            self.simple_keys_input = ft.TextField(
                label="Chaves de Acesso (uma por linha)", 
                multiline=True, min_lines=5, max_lines=10, 
                hint_text="352309111...", **self.get_tf_style()
            )
            self.simple_download_field = ft.TextField(label="Pasta de Destino", expand=True, read_only=True, **self.get_tf_style())
            self.simple_chk_xml = ft.Checkbox(label="Baixar XML (Nota)", value=True, fill_color=COR_ESCURA)
            self.simple_chk_pdf = ft.Checkbox(label="Baixar PDF (Danfe)", value=True, fill_color=COR_ESCURA)
            
            self.simple_status = ft.Text("Aguardando...", color=ft.Colors.GREY, weight="bold")
            self.simple_progress = ft.ProgressBar(value=0, color=COR_ESCURA, bgcolor=COR_CLARA)
            
            self.btn_simple_run = ft.ElevatedButton("Baixar Notas", icon=ft.Icons.DOWNLOAD, on_click=self.run_sieg_simple, style=self.get_btn_style())

            controls = [
                self.simple_keys_input,
                ft.Row([
                    self.simple_download_field,
                    ft.IconButton(ft.Icons.FOLDER_OPEN, icon_color=COR_ESCURA, on_click=lambda _: self.request_folder_simple())
                ]),
                ft.Row([self.simple_chk_xml, self.simple_chk_pdf]),
                ft.Divider(color=ft.Colors.GREY_200),
                ft.Row([self.btn_simple_run], alignment=ft.MainAxisAlignment.END),
                ft.Container(height=5),
                self.simple_progress,
                self.simple_status
            ]
            self.tab_contents[label] = self.build_tool_container(label, "Baixe notas de forma manual inserindo a chave de acesso.", controls)
        self.switch_tab(label)

    def run_sieg_simple(self, e):
        log_action("Ação: Iniciou Download Avulso (SIEG)")
        keys_text = self.simple_keys_input.value
        dest_folder = self.simple_download_field.value
        want_xml = self.simple_chk_xml.value
        want_pdf = self.simple_chk_pdf.value

        if not keys_text or not keys_text.strip():
            self.simple_status.value = "Erro: Cole pelo menos uma chave."
            self.simple_status.update()
            return
        if not dest_folder:
            self.simple_status.value = "Erro: Selecione a pasta de destino."
            self.simple_status.update()
            return

        keys_list = [k.strip() for k in keys_text.split('\n') if len(k.strip()) == 44 and k.strip().isdigit()]
        
        if not keys_list:
            self.simple_status.value = "Erro: Nenhuma chave válida (44 dígitos) encontrada."
            self.simple_status.update()
            return

        self.btn_simple_run.disabled = True
        self.btn_simple_run.update()
        self.simple_status.value = f"Iniciando download de {len(keys_list)} notas..."
        self.simple_progress.value = 0
        self.simple_status.update()
        self.simple_progress.update()

        def task():
            suc, err = 0, 0
            total = len(keys_list)
            for i, chave in enumerate(keys_list):
                ok, msg = self.sieg_manager.download_flexible(chave, dest_folder, save_xml=want_xml, save_pdf=want_pdf)
                if ok: suc += 1
                else: err += 1
                
                if i % 2 == 0:
                    self.simple_progress.value = (i + 1) / total
                    self.simple_status.value = f"Processando {i+1}/{total} (Ok: {suc}, Erro: {err})"
                    self.simple_status.update()
                    self.simple_progress.update()
                if i > 0 and i % 10 == 0: time.sleep(0.5)

            self.simple_status.value = f"Finalizado! Sucesso: {suc} | Falhas: {err}"
            self.simple_status.color = "green" if err == 0 else "orange"
            self.simple_progress.value = 1
            self.btn_simple_run.disabled = False
            
            self.simple_status.update()
            self.simple_progress.update()
            self.btn_simple_run.update()

        threading.Thread(target=task).start()

    def open_sieg_mass_tab(self, e):
        label = "SIEG em Lote"
        if label not in self.open_tabs:
            self.open_tabs.append(label)
            hoje = datetime.now()
            primeiro_dia = hoje.replace(day=1).strftime('%d/%m/%Y')
            ultimo_dia = hoje.strftime('%d/%m/%Y')
            
            self.sieg_input_text = ft.TextField(
                label="Lista de Empresas (Nome/Razão;CNPJ por linha)",
                multiline=True, min_lines=6, max_lines=10, 
                hint_text="Exemplo:\nVm Contadores;12345678000199\nAutomax;98765432000188", **self.get_tf_style()
            )
            self.sieg_output_field = ft.TextField(label="Pasta de Destino Raiz", expand=True, read_only=True, **self.get_tf_style())
            self.sieg_start_date = ft.TextField(label="Data Início", value=primeiro_dia, width=180, **self.get_tf_style())
            self.sieg_end_date = ft.TextField(label="Data Fim", value=ultimo_dia, width=180, **self.get_tf_style())
            self.sieg_console = ft.Column(scroll=ft.ScrollMode.AUTO, height=150)
            self.sieg_progress_ring = ft.ProgressRing(visible=False, color=COR_ESCURA)
            self.btn_run_sieg = ft.ElevatedButton("Iniciar Download", icon=ft.Icons.CLOUD_DOWNLOAD, on_click=self.run_sieg_mass_process, style=self.get_btn_style())

            controls = [
                ft.Row([self.sieg_start_date, self.sieg_end_date]),
                self.sieg_input_text,
                ft.Row([
                    self.sieg_output_field, 
                    ft.IconButton(ft.Icons.FOLDER_OPEN, icon_color=COR_ESCURA, on_click=lambda _: self.request_folder_sieg())
                ]),
                ft.Row([self.btn_run_sieg, self.sieg_progress_ring]),
                ft.Divider(color=ft.Colors.GREY_200),
                ft.Container(content=self.sieg_console, bgcolor=COR_FUNDO, padding=15, border_radius=8, border=ft.border.all(1, ft.Colors.GREY_200))
            ]
            self.tab_contents[label] = self.build_tool_container(label, "Download automatizado de múltiplas empresas organizadas em pastas.", controls)
        self.switch_tab(label)

    def log_sieg(self, msg):
        self.sieg_console.controls.append(ft.Text(f"> {msg}", font_family="Consolas", size=12, color=COR_ESCURA))
        self.sieg_console.update()

    def run_sieg_mass_process(self, e):
        log_action("Ação: Iniciou SIEG em Lote")
        raw_text = self.sieg_input_text.value
        output_folder = self.sieg_output_field.value
        str_ini = self.sieg_start_date.value
        str_fim = self.sieg_end_date.value
        
        if not raw_text or not raw_text.strip():
            self.log_sieg("Erro: A lista de empresas está vazia.")
            return
        if not output_folder:
            self.log_sieg("Erro: Selecione uma pasta de destino.")
            return

        try:
            d_ini_obj = datetime.strptime(str_ini, "%d/%m/%Y")
            d_fim_obj = datetime.strptime(str_fim, "%d/%m/%Y")
            api_date_start = d_ini_obj.strftime("%Y-%m-%d")
            api_date_end = d_fim_obj.strftime("%Y-%m-%d")
        except ValueError:
            self.log_sieg("Erro: Data inválida. Use DD/MM/AAAA.")
            return

        company_list = []
        for line in raw_text.split('\n'):
            if ';' in line:
                parts = line.split(';')
                if len(parts) >= 2:
                    company_list.append({'name': parts[0].strip(), 'cnpj': parts[1].strip()})
        
        if not company_list:
            self.log_sieg("Erro: Nenhuma empresa válida (Razão;CNPJ) encontrada.")
            return

        self.btn_run_sieg.disabled = True
        self.sieg_progress_ring.visible = True
        self.btn_run_sieg.update()
        self.sieg_progress_ring.update()
        self.sieg_console.controls.clear()

        def task():
            if run_sieg_automation:
                run_sieg_automation(company_list, output_folder, api_date_start, api_date_end, log_callback=self.log_sieg)
            else:
                self.log_sieg("Erro: Automação base não encontrada.")
            self.btn_run_sieg.disabled = False
            self.sieg_progress_ring.visible = False
            self.btn_run_sieg.update()
            self.sieg_progress_ring.update()
        threading.Thread(target=task).start()

    def open_filter_tab(self, e):
        label = "Filtro por Data"
        if label not in self.open_tabs:
            self.open_tabs.append(label)
            self.filter_path_input = ft.TextField(label="Arquivo SPED Original", expand=True, **self.get_tf_style())
            self.start_date_input = ft.TextField(label="Data Inicial (DDMMAAAA)", width=200, hint_text="01012025", **self.get_tf_style())
            self.end_date_input = ft.TextField(label="Data Final (DDMMAAAA)", width=200, hint_text="31012025", **self.get_tf_style())
            self.filter_status = ft.Text("Pronto.", color=ft.Colors.GREY)
            self.filter_progress = ft.ProgressBar(value=0, color=COR_ESCURA, bgcolor=COR_CLARA)
            
            controls = [
                ft.Row([
                    self.filter_path_input, 
                    ft.IconButton(ft.Icons.FOLDER_OPEN, icon_color=COR_ESCURA, on_click=lambda _: self.request_open_file('filter'))
                ]),
                ft.Row([self.start_date_input, self.end_date_input]),
                ft.Row([ft.ElevatedButton("Filtrar e Salvar Como...", icon=ft.Icons.SAVE, on_click=self.pre_process_filter, style=self.get_btn_style())]),
                ft.Divider(color=ft.Colors.GREY_200), 
                self.filter_progress, self.filter_status 
            ]
            self.tab_contents[label] = self.build_tool_container(label, "Reduza o tamanho do SPED mantendo apenas notas de um período.", controls)
        self.switch_tab(label)

    def pre_process_filter(self, e):
        log_action("Ação: Iniciou Filtro de SPED por Data")
        if not self.filter_path_input.value: return
        try:
            d_ini = datetime.strptime(self.start_date_input.value, "%d%m%Y").date()
            d_fim = datetime.strptime(self.end_date_input.value, "%d%m%Y").date()
            self.pending_filter_dates = (d_ini, d_fim)
            self.pending_input_path = self.filter_path_input.value
            
            self.current_action = 'save_filter'
            self.file_picker.save_file(dialog_title="Salvar SPED Filtrado", file_name="SPED_FILTRADO.txt")
                
        except: 
            self.filter_status.value = "Data inválida."
            self.filter_status.update()

    def run_filter_logic_thread(self, output_path):
        d_ini, d_fim = self.pending_filter_dates
        def task():
            self.filter_progress.value = None
            self.filter_status.value = "Filtrando SPED..."
            self.filter_status.update()
            self.filter_progress.update()
            
            success = self.filter_logic.filter_sped_by_date(self.pending_input_path, output_path, d_ini, d_fim)
            
            self.filter_progress.value = 1
            if success:
                self.filter_status.value = "Filtro concluído com sucesso!"
                self.filter_status.color = "green"
            else:
                self.filter_status.value = "Ocorreu um erro ao filtrar o arquivo."
                self.filter_status.color = "red"
                
            self.filter_status.update()
            self.filter_progress.update()
        threading.Thread(target=task).start()

    def open_contrib_tab(self, e):
        label = "SPED Contribuições"
        if label not in self.open_tabs:
            self.open_tabs.append(label)
            self.contrib_status = ft.Text("Pronto.", color=ft.Colors.GREY)
            self.contrib_path_input = ft.TextField(label="Arquivo SPED Original (.txt)", expand=True, **self.get_tf_style())
            
            controls = [
                ft.Row([
                    self.contrib_path_input, 
                    ft.IconButton(ft.Icons.FOLDER_OPEN, icon_color=COR_ESCURA, on_click=lambda _: self.request_open_file('contrib'))
                ]),
                ft.Row([ft.ElevatedButton("Processar SPED e Gerar Excel", icon=ft.Icons.ANALYTICS, on_click=self.process_contrib, style=self.get_btn_style())]),
                ft.Divider(color=ft.Colors.GREY_200),
                self.contrib_status
            ]
            self.tab_contents[label] = self.build_tool_container(label, "Transforme o SPED EFD Contribuições em uma planilha gerencial clara.", controls)
        self.switch_tab(label)

    def process_contrib(self, e):
        log_action("Ação: Iniciou Processamento SPED Contribuições")
        fp = self.contrib_path_input.value
        if not fp: return
        self.contrib_status.value = "Processando arquivo e extraindo blocos... Aguarde."
        self.contrib_status.color = COR_ESCURA
        self.contrib_status.update()
        def task():
            try:
                df = process_sped_file(fp)
                out = os.path.join(os.path.dirname(fp), f"RELATORIO_{os.path.basename(fp)}.xlsx")
                generate_fiscal_report(df, out)
                self.contrib_status.value = f"Sucesso! Salvo em: {out}"
                self.contrib_status.color = "green"
            except Exception as ex:
                self.contrib_status.value = f"Erro ao processar: {ex}"
                self.contrib_status.color = "red"
            self.contrib_status.update()
        threading.Thread(target=task).start()

    def open_keys_tab(self, e):
        label = "Extrator de Chaves"
        if label not in self.open_tabs:
            self.open_tabs.append(label)
            self.keys_path_input = ft.TextField(label="Arquivo SPED Origem", expand=True, **self.get_tf_style())
            self.keys_status = ft.Text("Pronto.", color=ft.Colors.GREY)
            self.keys_progress = ft.ProgressBar(value=0, color=COR_ESCURA, bgcolor=COR_CLARA)
            self.btn_download_sieg = ft.ElevatedButton("Baixar XMLs das Chaves (Sieg)", on_click=self.request_download_folder, disabled=True, style=self.get_btn_style(is_primary=False))
            
            controls = [
                ft.Row([
                    self.keys_path_input, 
                    ft.IconButton(ft.Icons.FOLDER_OPEN, icon_color=COR_ESCURA, on_click=lambda _: self.request_open_file('keys'))
                ]),
                ft.Row([
                    ft.ElevatedButton("Extrair Chaves (.txt)", icon=ft.Icons.KEY, on_click=self.pre_process_keys, style=self.get_btn_style()), 
                    self.btn_download_sieg
                ]),
                ft.Divider(color=ft.Colors.GREY_200), 
                self.keys_progress, self.keys_status
            ]
            self.tab_contents[label] = self.build_tool_container(label, "Leia um SPED e retire a lista limpa de chaves de acesso para usar.", controls)
        self.switch_tab(label)

    def pre_process_keys(self, e):
        log_action("Ação: Iniciou Extração de Chaves")
        if not self.keys_path_input.value: return
        self.pending_input_path = self.keys_path_input.value
        self.current_action = 'save_keys'
        self.file_picker.save_file(dialog_title="Salvar Chaves", file_name="CHAVES.txt")

    def run_keys_logic_thread(self, output_path):
        def task():
            self.keys_progress.value = None
            self.keys_status.value = "Lendo blocos do SPED..."
            self.keys_status.update()
            self.keys_progress.update()

            success, msg, keys = self.keys_logic.extract_keys(self.pending_input_path, output_path)
            
            self.keys_status.value = msg
            self.keys_progress.value = 1
            if success:
                self.keys_status.color = "green"
                self.keys_found_list = keys 
                self.btn_download_sieg.disabled = False
                self.btn_download_sieg.update()
            else:
                self.keys_status.color = "red"
            self.keys_status.update()
            self.keys_progress.update()
        threading.Thread(target=task).start()

    def run_download_thread(self, download_dir):
        log_action("Ação: Iniciou Download XML por Chaves Extraídas")
        def task():
            self.keys_progress.value = 0
            self.keys_status.value = "Iniciando download no Sieg..."
            self.keys_status.update()
            self.keys_progress.update()
            
            suc, err = 0, 0
            total = len(self.keys_found_list)
            for i, k in enumerate(self.keys_found_list):
                ok, _ = self.sieg_manager.download_flexible(k, download_dir, save_xml=True, save_pdf=True)
                if ok: suc += 1
                else: err += 1
                
                if i % 2 == 0:
                    self.keys_progress.value = (i+1)/total
                    self.keys_status.value = f"Baixando: {i+1}/{total} (OK: {suc}, Erro: {err})"
                    self.keys_status.update()
                    self.keys_progress.update()

            self.keys_status.value = f"Finalizado. Sucesso: {suc}, Erros: {err}"
            self.keys_progress.value = 1
            self.keys_status.update()
            self.keys_progress.update()
        threading.Thread(target=task).start()

    def open_difal_tab(self, e):
        label = "Relatório DIFAL"
        if label not in self.open_tabs:
            self.open_tabs.append(label)
            self.difal_folder_input = ft.TextField(label="Pasta dos XMLs (NFe/CTe)", expand=True, **self.get_tf_style())
            self.difal_status = ft.Text("Selecione a pasta", color=ft.Colors.GREY)
            self.chk_detailed_report = ft.Checkbox(label="Incluir aba com dados detalhados (CFe)", value=False, fill_color=COR_ESCURA)
            
            self.btn_save_difal = ft.ElevatedButton("Salvar Excel", icon=ft.Icons.SAVE_ALT, on_click=self.request_save_difal, disabled=True, style=self.get_btn_style(is_primary=False))
            
            self.difal_table = ft.DataTable(
                columns=[
                    ft.DataColumn(ft.Text("UF", color=COR_ESCURA, weight="bold")), 
                    ft.DataColumn(ft.Text("DIFAL (R$)", color=COR_ESCURA, weight="bold")), 
                    ft.DataColumn(ft.Text("FCP (R$)", color=COR_ESCURA, weight="bold"))
                ],
                heading_row_color=COR_CLARA,
                vertical_lines=ft.border.BorderSide(1, ft.Colors.TRANSPARENT),
                horizontal_lines=ft.border.BorderSide(1, ft.Colors.GREY_100)
            )
            
            controls = [
                ft.Row([
                    self.difal_folder_input, 
                    ft.IconButton(ft.Icons.FOLDER, icon_color=COR_ESCURA, on_click=lambda _: self.request_folder_difal())
                ]),
                ft.Row([
                    ft.ElevatedButton("Calcular Totais", icon=ft.Icons.CALCULATE, on_click=self.process_difal, style=self.get_btn_style()),
                    self.chk_detailed_report
                ]),
                ft.Row([self.btn_save_difal, self.difal_status]),
                ft.Divider(color=ft.Colors.GREY_200),
                ft.Container(
                    content=ft.Column([self.difal_table], scroll=ft.ScrollMode.AUTO), 
                    height=250, border=ft.border.all(1, ft.Colors.GREY_200), border_radius=8
                )
            ]
            self.tab_contents[label] = self.build_tool_container(label, "Analise uma pasta cheia de XMLs e some o DIFAL/FCP devido por estado.", controls)
        self.switch_tab(label)

    def process_difal(self, e):
        log_action("Ação: Iniciou Cálculo de DIFAL")
        if not self.difal_folder_input.value: return
        self.difal_status.value = "Analisando XMLs e Somando impostos..."
        self.difal_status.color = COR_ESCURA
        self.difal_status.update()
        
        def task():
            suc, msg, res, det, err = self.difal_logic.calcular_difal_por_pasta(self.difal_folder_input.value)
            if suc:
                self.difal_data_summary = res
                self.difal_data_details = det
                self.difal_table.rows.clear()
                for i in res:
                    self.difal_table.rows.append(
                        ft.DataRow(cells=[
                            ft.DataCell(ft.Text(i['UF'], weight="bold")), 
                            ft.DataCell(ft.Text(f"{i['DIFAL']:.2f}".replace('.',','))), 
                            ft.DataCell(ft.Text(f"{i['FCP']:.2f}".replace('.',',')))
                        ])
                    )
                self.btn_save_difal.disabled = False
                self.btn_save_difal.update()
                self.difal_table.update()
                self.difal_status.value = "Cálculo concluído com Sucesso!"
                self.difal_status.color = "green"
            else:
                self.difal_status.value = f"Erro: {msg}"
                self.difal_status.color = "red"
            self.difal_status.update()
        threading.Thread(target=task).start()

    def request_save_difal(self, e):
        self.current_action = 'save_difal'
        self.file_picker.save_file(dialog_title="Salvar Tabela DIFAL", file_name="RELATORIO_DIFAL.xlsx")

    def open_nfse_tab(self, e):
        label = "Relatório NFSe"
        if label not in self.open_tabs:
            self.open_tabs.append(label)
            self.nfse_folder_input = ft.TextField(label="Pasta contendo XMLs Padrão SPED", expand=True, read_only=True, **self.get_tf_style())
            self.nfse_status = ft.Text("Selecione a pasta", color=ft.Colors.GREY)
            self.nfse_progress = ft.ProgressBar(value=0, visible=False, color=COR_ESCURA, bgcolor=COR_CLARA)
            
            self.btn_run_nfse = ft.ElevatedButton("Gerar Relatório PDF", icon=ft.Icons.PICTURE_AS_PDF, on_click=self.process_nfse_pdf, style=self.get_btn_style())
            
            controls = [
                ft.Row([
                    self.nfse_folder_input, 
                    ft.IconButton(ft.Icons.FOLDER_OPEN, icon_color=COR_ESCURA, on_click=lambda _: self.request_folder_nfse())
                ]),
                ft.Row([self.btn_run_nfse], alignment=ft.MainAxisAlignment.START),
                ft.Divider(color=ft.Colors.GREY_200),
                self.nfse_progress, self.nfse_status
            ]
            self.tab_contents[label] = self.build_tool_container(label, "Gere o PDF das Notas Fiscais de Serviço (Padrão SPED).", controls)
        self.switch_tab(label)

    def process_nfse_pdf(self, e):
        log_action("Ação: Iniciou Geração de Relatório NFSe")
        input_folder = self.nfse_folder_input.value
        if not input_folder:
            self.nfse_status.value = "Erro: Selecione uma pasta."
            self.nfse_status.update()
            return

        self.btn_run_nfse.disabled = True
        self.nfse_progress.visible = True
        self.nfse_status.value = "Processando XMLs e compilando PDF..."
        self.nfse_status.color = COR_ESCURA
        self.update()

        def task():
            try:
                success, message = self.nfse_logic.generate_pdf_report(input_folder)
                if success:
                    self.nfse_status.value = f"Sucesso: {message}"
                    self.nfse_status.color = "green"
                else:
                    self.nfse_status.value = f"Erro: {message}"
                    self.nfse_status.color = "red"
            except Exception as ex:
                self.nfse_status.value = f"Erro crítico: {ex}"
                self.nfse_status.color = "red"
            
            self.btn_run_nfse.disabled = False
            self.nfse_progress.visible = False
            self.update()

        threading.Thread(target=task).start()

    def open_gerador_1401_tab(self, e):
        label = "Apuração 14.01"
        if label not in self.open_tabs:
            self.open_tabs.append(label)
            
            self.gerador_1401_path_input = ft.TextField(label="Arquivo XML (Lote)", expand=True, **self.get_tf_style())
            self.gerador_1401_status = ft.Text("Pronto.", color=ft.Colors.GREY)
            self.gerador_1401_progress = ft.ProgressBar(value=0, color=COR_ESCURA, bgcolor=COR_CLARA)
            
            controls = [
                ft.Row([
                    self.gerador_1401_path_input, 
                    ft.IconButton(ft.Icons.FOLDER_OPEN, icon_color=COR_ESCURA, on_click=lambda _: self.request_open_file('gerador_1401_xml', ['xml']))
                ]),
                ft.Row([
                    ft.ElevatedButton("Processar e Gerar Planilha", icon=ft.Icons.SAVE, on_click=self.request_save_gerador_1401, style=self.get_btn_style())
                ]),
                ft.Divider(color=ft.Colors.GREY_200), 
                self.gerador_1401_progress, 
                self.gerador_1401_status 
            ]
            self.tab_contents[label] = self.build_tool_container(label, "Processar lote XML de serviço e aplicar regra de tributação 14.01 para Base de ICMS.", controls)
        self.switch_tab(label)

    def request_save_gerador_1401(self, e):
        if not self.gerador_1401_path_input.value:
            self.gerador_1401_status.value = "Erro: Selecione o XML de entrada primeiro."
            self.gerador_1401_status.color = "red"
            self.gerador_1401_status.update()
            return
        
        self.current_action = 'save_gerador_1401'
        self.file_picker.save_file(dialog_title="Salvar Planilha de Apuração 14.01", file_name="Apuracao_Fiscal_1401.xlsx", allowed_extensions=["xlsx"])

    def run_gerador_1401_thread(self, output_path):
        xml_path = self.gerador_1401_path_input.value
        log_action("Ação: Iniciou Apuração 14.01")
        
        def task():
            self.gerador_1401_progress.value = None
            self.gerador_1401_status.value = "Lendo notas do XML..."
            self.gerador_1401_status.color = COR_ESCURA
            self.gerador_1401_status.update()
            self.gerador_1401_progress.update()
            
            sucesso_leitura, msg_leitura = self.gerador_1401_logic.processar_lote_xml(xml_path)
            
            if sucesso_leitura:
                self.gerador_1401_status.value = "Gerando arquivo Excel..."
                self.gerador_1401_status.update()
                
                sucesso_excel, msg_excel = self.gerador_1401_logic.exportar_para_excel(output_path)
                
                if sucesso_excel:
                    self.gerador_1401_status.value = f"Sucesso: Planilha salva em {output_path}"
                    self.gerador_1401_status.color = "green"
                else:
                    self.gerador_1401_status.value = f"Erro ao salvar: {msg_excel}"
                    self.gerador_1401_status.color = "red"
            else:
                self.gerador_1401_status.value = f"Erro no Processamento: {msg_leitura}"
                self.gerador_1401_status.color = "red"
                
            self.gerador_1401_progress.value = 1
            self.gerador_1401_status.update()
            self.gerador_1401_progress.update()
            
        threading.Thread(target=task).start()

    def open_conferencia_tab(self, e):
        label = "Conferência de Notas"
        if label not in self.open_tabs:
            self.open_tabs.append(label)
            
            self.conf_excel_input = ft.TextField(label="Planilha do Sistema (.xlsx / .xls)", expand=True, **self.get_tf_style())
            self.conf_pdf_input = ft.TextField(label="PDF Consolidado (Notas)", expand=True, **self.get_tf_style())
            
            self.conf_status = ft.Text("Pronto.", color=ft.Colors.GREY)
            self.conf_progress = ft.ProgressBar(value=0, color=COR_ESCURA, bgcolor=COR_CLARA)
            
            controls = [
                ft.Row([
                    self.conf_excel_input, 
                    ft.IconButton(ft.Icons.FOLDER_OPEN, icon_color=COR_ESCURA, on_click=lambda _: self.request_open_file('conf_excel', ['xlsx', 'xls']))
                ]),
                ft.Row([
                    self.conf_pdf_input, 
                    ft.IconButton(ft.Icons.FOLDER_OPEN, icon_color=COR_ESCURA, on_click=lambda _: self.request_open_file('conf_pdf', ['pdf']))
                ]),
                ft.Row([
                    ft.ElevatedButton("Iniciar Conferência", icon=ft.Icons.PLAY_ARROW, on_click=self.request_save_conferencia, style=self.get_btn_style())
                ]),
                ft.Divider(color=ft.Colors.GREY_200), 
                self.conf_progress, 
                self.conf_status 
            ]
            self.tab_contents[label] = self.build_tool_container(label, "Valide se as notas lançadas no sistema batem com o documento PDF gerado.", controls)
        self.switch_tab(label)

    def request_save_conferencia(self, e):
        if not self.conf_excel_input.value or not self.conf_pdf_input.value:
            self.conf_status.value = "Erro: Selecione a planilha e o PDF primeiro."
            self.conf_status.color = "red"
            self.conf_status.update()
            return
        
        self.current_action = 'save_conferencia'
        self.file_picker.save_file(dialog_title="Salvar Relatório de Conferência", file_name="Relatorio_Auditoria_Fiscal.xlsx", allowed_extensions=["xlsx"])

    def run_conferencia_thread(self, output_path):
        excel_path = self.conf_excel_input.value
        pdf_path = self.conf_pdf_input.value
        log_action("Ação: Iniciou Conferência de Notas")
        
        def task():
            self.conf_progress.value = None
            self.conf_status.value = "A ler PDF e a cruzar dados com a folha de cálculo..."
            self.conf_status.color = COR_ESCURA
            self.conf_status.update()
            self.conf_progress.update()
            
            try:
                resultado = auditar_notas(excel_path, pdf_path, output_path)
                
                if "sucesso" in resultado.lower():
                    self.conf_status.value = resultado
                    self.conf_status.color = "green"
                else:
                    self.conf_status.value = resultado
                    self.conf_status.color = "orange"
            except Exception as ex:
                self.conf_status.value = f"Erro na operação: {ex}"
                self.conf_status.color = "red"
                
            self.conf_progress.value = 1
            self.conf_status.update()
            self.conf_progress.update()
            
        threading.Thread(target=task).start()

    def open_auditoria_ia_tab(self, e=None):
        label = "Auditoria IA PDF"
        if label not in self.open_tabs:
            self.open_tabs.append(label)
            
        self.auditoria_ia_pdf_input = ft.TextField(label="Relatório PDF (Resumo + Notas)", expand=True, **self.get_tf_style())
        self.auditoria_ia_status = ft.Text("Selecione o PDF e clique em Auditar.", color=ft.Colors.GREY)
        self.auditoria_ia_progress = ft.ProgressBar(value=0, color=COR_ESCURA, bgcolor=COR_CLARA)
        
        self.auditoria_ia_log_view = ft.ListView(expand=True, spacing=4, auto_scroll=True)
        self.caixa_log_ia = ft.Container(
            content=self.auditoria_ia_log_view, bgcolor="#1E1E1E", border_radius=8,
            padding=15, height=200, border=ft.border.all(1, ft.Colors.GREY_800)
        )
        
        controls = [
            ft.Row([
                self.auditoria_ia_pdf_input, 
                ft.IconButton(ft.Icons.FOLDER_OPEN, icon_color=COR_ESCURA, on_click=lambda _: self.request_open_file('auditoria_ia_pdf', ['pdf']))
            ]),
            ft.Row([
                ft.ElevatedButton("Analisar PDF com Inteligência Artificial", icon=ft.Icons.AUTO_AWESOME, on_click=self.request_save_auditoria_ia, style=self.get_btn_style())
            ]),
            ft.Divider(color=ft.Colors.GREY_200), 
            self.auditoria_ia_progress, 
            self.auditoria_ia_status,
            ft.Text("Monitor de Atividades (Logs da IA):", weight="bold", color=COR_ESCURA),
            self.caixa_log_ia
        ]
        
        self.tab_contents[label] = self.build_tool_container(label, "Audite notas fiscais de serviço direto do PDF usando IA Gemini.", controls)
        self.switch_tab(label)

    def print_log_ia(self, mensagem, cor_nome):
        cores_map = {
            "blue": ft.Colors.BLUE_300, "orange": ft.Colors.AMBER_400, 
            "red": ft.Colors.RED_400, "green": ft.Colors.GREEN_400, "grey": ft.Colors.GREY_500
        }
        cor_flet = cores_map.get(cor_nome, ft.Colors.WHITE)
        self.auditoria_ia_log_view.controls.append(ft.Text(mensagem, size=13, color=cor_flet, font_family="Consolas"))
        if self.auditoria_ia_log_view.page:
            self.auditoria_ia_log_view.update()

    def request_save_auditoria_ia(self, e):
        if not self.auditoria_ia_pdf_input.value:
            self.auditoria_ia_status.value = "Erro: Selecione o PDF primeiro."
            self.auditoria_ia_status.color = "red"
            self.auditoria_ia_status.update()
            return
        
        self.current_action = 'save_auditoria_ia'
        self.file_picker.save_file(dialog_title="Salvar Pasta de Exportação", file_name="Auditoria_Notas.xlsx", allowed_extensions=["xlsx"])

    def run_auditoria_ia_thread(self, output_path):
        pdf_path = self.auditoria_ia_pdf_input.value
        diretorio_saida = os.path.dirname(output_path)
        log_action("Ação: Iniciou Extração IA de Notas NFSe")
        
        def task():
            self.auditoria_ia_progress.value = None
            self.auditoria_ia_status.value = "Enviando arquivo para o Gemini... Aguarde."
            self.auditoria_ia_status.color = COR_ESCURA
            self.auditoria_ia_status.update()
            self.auditoria_ia_progress.update()
            self.print_log_ia("▶ INICIANDO EXTRAÇÃO GEMINI 2.5 PRO", "orange")
            
            dados = extrair_dados_nfse_com_ia(pdf_path, self.print_log_ia)
            
            if not dados:
                self.auditoria_ia_status.value = "❌ Falha na extração de dados com IA."
                self.auditoria_ia_status.color = "red"
                self.auditoria_ia_progress.value = 1
                self.auditoria_ia_status.update()
                self.auditoria_ia_progress.update()
                return

            validadas_ia = dados.get("notas_validadas", [])
            divergencias_ia = dados.get("divergencias", [])

            if divergencias_ia:
                self.print_log_ia("[SISTEMA] Divergências encontradas. Abrindo painel de correção...", "orange")
                self.build_auditoria_dashboard(divergencias_ia, validadas_ia, diretorio_saida)
                self.page_instance.update()
            else:
                self.print_log_ia("[SISTEMA] 100% de precisão. Nenhuma divergência. Gerando arquivos...", "green")
                self.finalizar_arquivos_ia(validadas_ia, [], diretorio_saida, fechar_dashboard=False)

        threading.Thread(target=task).start()

    def build_auditoria_dashboard(self, divergencias_iniciais, notas_validadas_iniciais, diretorio_saida):
        label = "Auditoria IA PDF"
        estado = {
            "validadas": notas_validadas_iniciais.copy(),
            "divergencias": divergencias_iniciais.copy(),
            "idx_edicao": 0
        }

        txt_cnpj = ft.TextField(label="CNPJ (apenas números)")
        txt_fornecedor = ft.TextField(label="Fornecedor")
        txt_nota = ft.TextField(label="Nº da Nota")
        txt_valor = ft.TextField(label="Valor (R$)", prefix_text="R$ ")
        txt_emissao = ft.TextField(label="Data Emissão (DD/MM/AAAA)")

        tabela = ft.DataTable(
            columns=[
                ft.DataColumn(ft.Text("Nº Nota", weight="bold")),
                ft.DataColumn(ft.Text("Fornecedor", weight="bold")),
                ft.DataColumn(ft.Text("Valor", weight="bold")),
                ft.DataColumn(ft.Text("Motivo IA", weight="bold")),
                ft.DataColumn(ft.Text("Ação", weight="bold")),
            ],
            rows=[], expand=True
        )

        def atualizar_tabela():
            tabela.rows.clear()
            for i, div in enumerate(estado["divergencias"]):
                tabela.rows.append(
                    ft.DataRow(cells=[
                        ft.DataCell(ft.Text(div.get("num_nota", "N/A"))),
                        ft.DataCell(ft.Text(div.get("fornecedor", ""))),
                        ft.DataCell(ft.Text(f"{div.get('valor', 0.0):.2f}")),
                        ft.DataCell(ft.Text(div.get("motivo", ""), color="red")),
                        ft.DataCell(
                            ft.IconButton(
                                icon=ft.Icons.EDIT, icon_color="blue", tooltip="Corrigir",
                                on_click=lambda e, idx=i: abrir_modal(idx)
                            )
                        ),
                    ])
                )
            if self.page_instance:
                self.page_instance.update()

        def abrir_modal(idx):
            estado["idx_edicao"] = idx
            item = estado["divergencias"][idx]
            
            txt_cnpj.value = item.get("cnpj", "")
            txt_fornecedor.value = item.get("fornecedor", "")
            txt_nota.value = item.get("num_nota", "")
            txt_valor.value = str(item.get("valor", 0.0))
            txt_emissao.value = item.get("data_emissao", "")
            
            try: 
                self.page_instance.open(modal_edicao)
            except Exception:
                if modal_edicao not in self.page_instance.overlay:
                    self.page_instance.overlay.append(modal_edicao)
                modal_edicao.open = True
                self.page_instance.update()

        def fechar_modal(e):
            try: 
                self.page_instance.close(modal_edicao)
            except Exception:
                modal_edicao.open = False
                self.page_instance.update()

        def salvar_correcao(e):
            idx = estado["idx_edicao"]
            
            nota_corrigida = {
                "cnpj": txt_cnpj.value,
                "fornecedor": txt_fornecedor.value,
                "num_nota": txt_nota.value,
                "valor": float(txt_valor.value.replace(',', '.') or 0),
                "data_emissao": txt_emissao.value,
                "data_entrada": txt_emissao.value,
                "cfop_padrao": 1933
            }
            
            estado["divergencias"].pop(idx)
            estado["validadas"].append(nota_corrigida)
            
            fechar_modal(e)
            atualizar_tabela()
            
            self.page_instance.snack_bar = ft.SnackBar(ft.Text("Nota validada com sucesso!", color="white"), bgcolor="green")
            self.page_instance.snack_bar.open = True
            self.page_instance.update()

        modal_edicao = ft.AlertDialog(
            title=ft.Text("Ajustar Divergência"),
            content=ft.Column([txt_cnpj, txt_fornecedor, txt_nota, txt_valor, txt_emissao], tight=True, spacing=10),
            actions=[
                ft.TextButton("Cancelar", on_click=fechar_modal),
                ft.ElevatedButton("Validar Nota", on_click=salvar_correcao, bgcolor="green", color="white")
            ],
            actions_alignment=ft.MainAxisAlignment.END,
        )

        def gerar_final(e):
            self.finalizar_arquivos_ia(estado["validadas"], estado["divergencias"], diretorio_saida, fechar_dashboard=True)

        header = ft.Row([
            ft.Column([
                ft.Text("Dashboard de Correção", size=22, weight="bold", color=COR_ESCURA),
                ft.Text("Corrija os dados inconsistentes antes de exportar o TXT.", size=12, color=ft.Colors.GREY_600)
            ]),
            ft.ElevatedButton(
                "Finalizar e Gerar Arquivos", 
                icon=ft.Icons.CHECK_CIRCLE, color="white", bgcolor="blue",
                on_click=gerar_final
            )
        ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN)

        dashboard_view = ft.Container(
            content=ft.Column([
                header, ft.Divider(height=20),
                ft.Column([tabela], scroll=ft.ScrollMode.ALWAYS, expand=True)
            ]),
            padding=30, bgcolor=ft.Colors.WHITE, border_radius=15,
            border=ft.border.all(1, ft.Colors.GREY_200),
            shadow=ft.BoxShadow(spread_radius=1, blur_radius=10, color=COR_SOMBRA),
            expand=True
        )

        self.tab_contents[label] = dashboard_view
        self.set_content(label)
        atualizar_tabela()
        
        self.content_area.update()
        self.update()
        if self.page_instance:
            self.page_instance.update()

    def finalizar_arquivos_ia(self, notas_validadas, divergencias_restantes, diretorio_saida, fechar_dashboard=False):
        try:
            caminho_txt = os.path.join(diretorio_saida, "ServicoTomados_Exportacao.txt")
            caminho_excel = os.path.join(diretorio_saida, "Auditoria_Notas.xlsx")
            
            gerar_txt_importacao(notas_validadas, caminho_txt)
            gerar_excel_auditoria(notas_validadas, divergencias_restantes, caminho_excel)
            
            self.print_log_ia(f"✅ Arquivos salvos com sucesso na pasta: {diretorio_saida}", "green")
            self.auditoria_ia_status.value = "✅ Processo concluído! Arquivos gerados."
            self.auditoria_ia_status.color = "green"
            self.auditoria_ia_progress.value = 1 
            
            self.page_instance.snack_bar = ft.SnackBar(ft.Text("✅ Arquivos Gerados com Sucesso! TXT e Excel Salvos.", color="white"), bgcolor="green")
            self.page_instance.snack_bar.open = True
            
        except Exception as ex:
            self.print_log_ia(f"❌ Erro ao salvar: {ex}", "red")
            self.auditoria_ia_status.value = "❌ Erro ao salvar arquivos."
            self.auditoria_ia_status.color = "red"
            self.auditoria_ia_progress.value = 1 
            
            self.page_instance.snack_bar = ft.SnackBar(ft.Text(f"❌ Erro ao salvar: {ex}", color="white"), bgcolor="red")
            self.page_instance.snack_bar.open = True
            
        self.auditoria_ia_status.update()
        self.auditoria_ia_progress.update()
        self.page_instance.update()

        if fechar_dashboard:
            time.sleep(1.5)
            self.open_auditoria_ia_tab()
            self.page_instance.update()