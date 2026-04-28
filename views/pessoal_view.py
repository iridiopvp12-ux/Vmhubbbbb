import flet as ft
import os
from src.utils.logger import log_action

class PessoalView(ft.Column):
    def __init__(self, page: ft.Page):
        super().__init__()
        self.page_instance = page
        self.expand = True
        self.scroll = ft.ScrollMode.AUTO
        self.spacing = 20

        self.paths = {"movimentos": None, "sistema": None}

        cor_fundo_card = ft.Colors.WHITE
        cor_texto_principal = ft.Colors.BLACK87
        cor_texto_secundario = ft.Colors.BLACK54
        cor_botao = "#326b9b"

        self.picker_mov = ft.FilePicker()
        self.picker_sis = ft.FilePicker()
        self.save_dialog = ft.FilePicker()

        self.picker_mov.on_result = self.pick_mov_result
        self.picker_sis.on_result = self.pick_sis_result
        self.save_dialog.on_result = self.save_result

        if self.picker_mov not in self.page_instance.overlay:
            self.page_instance.overlay.append(self.picker_mov)
        if self.picker_sis not in self.page_instance.overlay:
            self.page_instance.overlay.append(self.picker_sis)
        if self.save_dialog not in self.page_instance.overlay:
            self.page_instance.overlay.append(self.save_dialog)
            
        self.page_instance.update() 
         
        titulo = ft.Text("Departamento Pessoal - Conciliação", size=28, weight="w900", color=cor_botao)
        subtitulo = ft.Text("Cruze a planilha (Domínio) com a do Sistema para encontrar as divergências.", size=14, color=cor_texto_secundario)
        
        self.txt_path_mov = ft.Text("Nenhum arquivo selecionado", italic=True, color=ft.Colors.RED_400, width=300, no_wrap=True)
        self.txt_path_sis = ft.Text("Nenhum arquivo selecionado", italic=True, color=ft.Colors.RED_400, width=300, no_wrap=True)
        self.status_text = ft.Text("", size=16, weight=ft.FontWeight.W_500)
        self.progress_bar = ft.ProgressBar(width=400, color=cor_botao, bgcolor=ft.Colors.GREY_200, visible=False)

        self.input_col_nome_mov = ft.TextField(label="Letra Col. Nome", value="D", width=130, text_align=ft.TextAlign.CENTER, capitalization=ft.TextCapitalization.CHARACTERS, bgcolor=cor_fundo_card, color=cor_texto_principal, border_radius=8)
        self.input_col_val_mov = ft.TextField(label="Letra Col. Valor", value="R", width=130, text_align=ft.TextAlign.CENTER, capitalization=ft.TextCapitalization.CHARACTERS, bgcolor=cor_fundo_card, color=cor_texto_principal, border_radius=8)
        
        self.input_col_nome_sis = ft.TextField(label="Letra Col. Nome", value="I", width=130, text_align=ft.TextAlign.CENTER, capitalization=ft.TextCapitalization.CHARACTERS, bgcolor=cor_fundo_card, color=cor_texto_principal, border_radius=8)
        self.input_col_val_sis = ft.TextField(label="Letra Col. Valor", value="P", width=130, text_align=ft.TextAlign.CENTER, capitalization=ft.TextCapitalization.CHARACTERS, bgcolor=cor_fundo_card, color=cor_texto_principal, border_radius=8)

        card_mov = ft.Container(
            bgcolor=cor_fundo_card, padding=20, border_radius=15,
            border=ft.border.all(1, ft.Colors.GREY_200),
            shadow=ft.BoxShadow(spread_radius=1, blur_radius=10, color="#1A326b9b"),
            content=ft.Column([
                ft.Text("1. Planilha Domínio", weight="bold", color=cor_texto_principal),
                ft.Row([
                    ft.ElevatedButton("Anexar Arquivo", icon=ft.Icons.UPLOAD_FILE, bgcolor=cor_botao, color=ft.Colors.WHITE, on_click=self.handle_upload_mov), 
                    self.txt_path_mov
                ]),
                ft.Divider(height=10, color="transparent"),
                ft.Row([ft.Text("Mapear Colunas:", weight="w500", color=cor_texto_principal), self.input_col_nome_mov, self.input_col_val_mov])
            ])
        )

        card_sis = ft.Container(
            bgcolor=cor_fundo_card, padding=20, border_radius=15,
            border=ft.border.all(1, ft.Colors.GREY_200),
            shadow=ft.BoxShadow(spread_radius=1, blur_radius=10, color="#1A326b9b"),
            content=ft.Column([
                ft.Text("2. Planilha Sistema ", weight="bold", color=cor_texto_principal),
                ft.Row([
                    ft.ElevatedButton("Anexar Arquivo", icon=ft.Icons.UPLOAD_FILE, bgcolor=cor_botao, color=ft.Colors.WHITE, on_click=self.handle_upload_sis), 
                    self.txt_path_sis
                ]),
                ft.Divider(height=10, color="transparent"),
                ft.Row([ft.Text("Mapear Colunas:", weight="w500", color=cor_texto_principal), self.input_col_nome_sis, self.input_col_val_sis])
            ])
        )

        self.btn_processar = ft.FilledButton("Gerar Relatório de Divergências", icon=ft.Icons.COMPARE_ARROWS, bgcolor=cor_botao, color=ft.Colors.WHITE, on_click=self.click_processar, width=400, height=50)
        
        self.controls = [
            ft.Row([
                ft.Column([
                    titulo,
                    ft.Container(height=4, width=60, border_radius=2, gradient=ft.LinearGradient(colors=["#74acd4", "#a7d2eb"]), margin=ft.margin.only(top=5, bottom=5)),
                    subtitulo
                ], spacing=5)
            ]),
            ft.Divider(height=10, color="transparent"),
            card_mov, 
            card_sis, 
            ft.Divider(height=10, color="transparent"),
            ft.Row([self.btn_processar], alignment=ft.MainAxisAlignment.CENTER),
            ft.Row([self.progress_bar], alignment=ft.MainAxisAlignment.CENTER),
            ft.Row([self.status_text], alignment=ft.MainAxisAlignment.CENTER)
        ]

    def handle_upload_mov(self, e):
        self.picker_mov.pick_files(allowed_extensions=["xlsx", "csv", "xls"])

    def handle_upload_sis(self, e):
        self.picker_sis.pick_files(allowed_extensions=["xlsx", "csv", "xls"])

    def handle_save_report(self):
        self.save_dialog.save_file(dialog_title="Salvar como...", file_name="Relatorio_Divergencias.xlsx", allowed_extensions=["xlsx"])

    def pick_mov_result(self, e: ft.FilePickerResultEvent):
        if e.files:
            self.paths["movimentos"] = e.files[0].path
            self.txt_path_mov.value = e.files[0].name
            self.txt_path_mov.color = ft.Colors.GREEN_600
            self.update()

    def pick_sis_result(self, e: ft.FilePickerResultEvent):
        if e.files:
            self.paths["sistema"] = e.files[0].path
            self.txt_path_sis.value = e.files[0].name
            self.txt_path_sis.color = ft.Colors.GREEN_600
            self.update()

    def click_processar(self, e):
        if not self.paths["movimentos"] or not self.paths["sistema"]:
            self.status_text.value = "⚠️ Anexe os dois arquivos antes de processar."
            self.status_text.color = ft.Colors.RED_600
            self.update()
            return
        
        self.handle_save_report()

    def save_result(self, e: ft.FilePickerResultEvent):
        if e.path:
            self.progress_bar.visible = True
            self.btn_processar.disabled = True
            self.status_text.value = "Analisando dados e gerando relatório..."
            self.status_text.color = ft.Colors.ORANGE_600
            self.update()

            path_saida = e.path if e.path.endswith('.xlsx') else e.path + '.xlsx'

            from src.utils.conciliacao_pessoal_logic import processar_conciliacao

            sucesso, msg = processar_conciliacao(
                self.paths["movimentos"], self.input_col_nome_mov.value, self.input_col_val_mov.value,
                self.paths["sistema"], self.input_col_nome_sis.value, self.input_col_val_sis.value,
                path_saida
            )

            self.progress_bar.visible = False
            self.btn_processar.disabled = False
            
            usuario_logado = self.page_instance.session.get('username') or 'Desconhecido'
            
            if sucesso:
                self.status_text.value = f"✅ Sucesso! Relatório salvo em:\n{path_saida}"
                self.status_text.color = ft.Colors.GREEN_600
                log_action(f"DP [Sessão: {usuario_logado}]:Relatório Gerado com Sucesso")
            else:
                self.status_text.value = f"❌ Erro:\n{msg}"
                self.status_text.color = ft.Colors.RED_600
                log_action(f"DP [Sessão: {usuario_logado}]: Erro ao gerar conciliação: {msg}")
            
            self.update()