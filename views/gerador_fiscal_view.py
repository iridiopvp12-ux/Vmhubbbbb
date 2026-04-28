import flet as ft
import os
from src.utils.gerador_planilha_fiscal import GeradorPlanilhaFiscal

class GeradorFiscalView(ft.Container):
    def __init__(self, page: ft.Page):
        super().__init__()
        self.page_instance = page
        self.logic = GeradorPlanilhaFiscal()
        
        self.xml_path = None
        
        self.file_picker = ft.FilePicker()
        self.file_picker.on_result = self.on_xml_selected
        
        self.save_picker = ft.FilePicker()
        self.save_picker.on_result = self.on_save_selected
        
        if self.file_picker not in self.page_instance.overlay:
            self.page_instance.overlay.extend([self.file_picker, self.save_picker])
            self.page_instance.update()
            
        self.text_titulo = ft.Text("Apuração Fiscal - Regra 14.01", size=24, weight=ft.FontWeight.BOLD)
        self.text_selected_file = ft.Text("Nenhum ficheiro XML selecionado", color=ft.Colors.RED_400, italic=True)
        
        self.btn_pick_xml = ft.ElevatedButton(
            "1. Selecionar XML (Lote)",
            icon=ft.Icons.FOLDER_OPEN,
            on_click=lambda _: self.file_picker.pick_files(
                allow_multiple=False,
                allowed_extensions=["xml"]
            )
        )
        
        self.btn_processar = ft.ElevatedButton(
            "2. Processar e Gerar Planilha",
            icon=ft.Icons.TABLE_VIEW,
            on_click=self.processar_dados,
            disabled=True,
            bgcolor=ft.Colors.BLUE_700,
            color=ft.Colors.WHITE
        )
        
        self.content = ft.Column([
            self.text_titulo,
            ft.Divider(),
            ft.Text("Selecione um ficheiro XML contendo um lote de notas para aplicar a regra de tributação 14.01 e gerar a base de ICMS.", size=14),
            ft.Container(height=20),
            ft.Row([
                self.btn_pick_xml,
                self.text_selected_file
            ], alignment=ft.MainAxisAlignment.START),
            ft.Container(height=20),
            self.btn_processar
        ], expand=True, alignment=ft.MainAxisAlignment.START)

    def on_xml_selected(self, e: ft.FilePickerResultEvent):
        if e.files and len(e.files) > 0:
            self.xml_path = e.files[0].path
            self.text_selected_file.value = f"Ficheiro pronto: {os.path.basename(self.xml_path)}"
            self.text_selected_file.color = ft.Colors.GREEN_400
            self.btn_processar.disabled = False
        else:
            self.xml_path = None
            self.text_selected_file.value = "Nenhum ficheiro XML selecionado"
            self.text_selected_file.color = ft.Colors.RED_400
            self.btn_processar.disabled = True
            
        self.update()

    def processar_dados(self, e):
        if not self.xml_path:
            return
            
        self.save_picker.save_file(
            dialog_title="Guardar Planilha Fiscal Como...",
            file_name="Apuracao_Fiscal_1401.xlsx",
            allowed_extensions=["xlsx"]
        )

    def on_save_selected(self, e: ft.FilePickerResultEvent):
        if e.path:
            caminho_saida = e.path
            
            sucesso_leitura, msg_leitura = self.logic.processar_lote_xml(self.xml_path)
            
            if sucesso_leitura:
                sucesso_excel, msg_excel = self.logic.exportar_para_excel(caminho_saida)
                
                if sucesso_excel:
                    self._mostrar_alerta(f"Sucesso: Planilha guardada em {caminho_saida}", ft.Colors.GREEN_700)
                else:
                    self._mostrar_alerta(f"Erro ao gerar Excel: {msg_excel}", ft.Colors.RED_700)
            else:
                self._mostrar_alerta(f"Erro ao processar XML: {msg_leitura}", ft.Colors.RED_700)

    def _mostrar_alerta(self, mensagem, cor):
        sb = ft.SnackBar(
            content=ft.Text(mensagem, color=ft.Colors.WHITE),
            bgcolor=cor,
            action="OK"
        )
        try:
            self.page_instance.open(sb)
        except AttributeError:
            self.page_instance.snack_bar = sb
            self.page_instance.snack_bar.open = True
            self.page_instance.update()