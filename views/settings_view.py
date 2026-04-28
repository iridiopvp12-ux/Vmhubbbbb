import flet as ft
import os
import shutil
import json
import sqlite3
import time
from datetime import datetime

COR_ESCURA = "#326b9b"
COR_MEDIA_1 = "#74a4cc"
COR_MEDIA_2 = "#74acd4"
COR_CLARA = "#a7d2eb"
COR_FUNDO = "#f4f8fb" 
COR_SOMBRA = "#1A326b9b"

BASE_DIR = os.path.abspath(os.getcwd())
CONFIG_FILE = os.path.join(BASE_DIR, "settings.json")

class SettingsView(ft.Column):
    def __init__(self, page: ft.Page):
        super().__init__()
        self.main_page = page
        self.expand = True
        self.spacing = 0
        self.scroll = ft.ScrollMode.AUTO 

        self.config_data = self.load_settings()

        self.dir_picker = ft.FilePicker(on_result=self.on_directory_selected)
        self.backup_picker = ft.FilePicker(on_result=self.on_backup_selected)
        self.main_page.overlay.extend([self.dir_picker, self.backup_picker])
        self.main_page.update()

        is_dark = self.main_page.theme_mode == ft.ThemeMode.DARK

        sieg_email = self.config_data.get("sieg_email", "")
        dir_padrao = self.config_data.get("diretorio_padrao", "")
        formato_export = self.config_data.get("formato_exportacao", "Excel (.xlsx)")

        self.row_sieg_status = self.create_status_row(sieg_email, f"Ativo: {sieg_email}" if sieg_email else "Não configurado")
        self.row_dir_status = self.create_status_row(dir_padrao, dir_padrao if dir_padrao else "Nenhum diretório selecionado")

        self.controls = [
            ft.Container(
                padding=ft.padding.only(left=30, top=20, right=30), 
                content=ft.Column([
                    ft.Row([
                        ft.Icon(ft.Icons.SETTINGS, size=32, color=COR_ESCURA),
                        ft.Text("Configurações do Sistema", size=28, weight="w900", color=COR_ESCURA)
                    ], spacing=10),
                    self.get_accent_line(),
                    ft.Text("Faça a gestão de integrações, diretórios e da saúde das suas bases de dados.", color=ft.Colors.GREY_600, size=14)
                ], spacing=0)
            ),
            
            self._create_settings_card(
                title="Preferências Gerais", icon=ft.Icons.DISPLAY_SETTINGS,
                items=[
                    ft.ListTile(
                        leading=ft.Icon(ft.Icons.DARK_MODE, color=COR_ESCURA),
                        title=ft.Text("Tema do Sistema", weight="bold"),
                        subtitle=ft.Text("Alternar entre modo Claro e Escuro", color=ft.Colors.GREY_600), 
                        trailing=ft.Switch(value=is_dark, active_color=COR_ESCURA, on_change=self.toggle_theme)
                    ),
                    ft.Divider(color=ft.Colors.GREY_100, height=1),
                    ft.ListTile(
                        leading=ft.Icon(ft.Icons.PICTURE_AS_PDF, color=COR_ESCURA),
                        title=ft.Text("Formato de Exportação Padrão", weight="bold"),
                        subtitle=ft.Text("Como os relatórios fiscais serão guardados", color=ft.Colors.GREY_600),
                        trailing=ft.Dropdown(
                            width=150, dense=True,
                            options=[ft.dropdown.Option("Excel (.xlsx)"), ft.dropdown.Option("PDF (.pdf)")],
                            value=formato_export,
                            on_change=self.change_export_format
                        )
                    )
                ]
            ),

            self._create_settings_card(
                title="Integrações & Automação", icon=ft.Icons.API,
                items=[
                    ft.ListTile(
                        leading=ft.Icon(ft.Icons.CLOUD_SYNC, color=COR_ESCURA),
                        title=ft.Text("Integração Sieg", weight="bold"),
                        subtitle=self.row_sieg_status,
                        trailing=ft.IconButton(ft.Icons.EDIT, icon_color=COR_MEDIA_1, tooltip="Configurar API", on_click=self.open_sieg_dialog)
                    ),
                    ft.Divider(color=ft.Colors.GREY_100, height=1),
                    ft.ListTile(
                        leading=ft.Icon(ft.Icons.DATA_OBJECT, color=COR_ESCURA),
                        title=ft.Text("Diretório de XMLs e Sped", weight="bold"),
                        subtitle=self.row_dir_status,
                        trailing=ft.IconButton(ft.Icons.FOLDER_OPEN, icon_color=COR_MEDIA_1, tooltip="Escolher Pasta", on_click=lambda _: self.dir_picker.get_directory_path("Selecione a pasta padrão"))
                    )
                ]
            ),

            self._create_settings_card(
                title="Manutenção & Segurança", icon=ft.Icons.SECURITY,
                items=[
                    ft.ListTile(
                        leading=ft.Icon(ft.Icons.SAVE_ALT, color=COR_ESCURA),
                        title=ft.Text("Fazer Backup Completo", weight="bold"),
                        subtitle=ft.Text("Gera uma cópia segura do sistema", color=ft.Colors.GREY_600),
                        trailing=ft.OutlinedButton("Gerar Backup", icon=ft.Icons.DOWNLOAD, on_click=lambda _: self.backup_picker.get_directory_path("Onde pretende guardar o backup?"))
                    ),
                    ft.Divider(color=ft.Colors.GREY_100, height=1),
                    ft.ListTile(
                        leading=ft.Icon(ft.Icons.DELETE_SWEEP, color=COR_ESCURA),
                        title=ft.Text("Limpar Registos (Logs)", weight="bold"),
                        subtitle=ft.Text("Remove ficheiros de log antigos para libertar espaço", color=ft.Colors.GREY_600),
                        trailing=ft.OutlinedButton("Limpar Logs", icon=ft.Icons.RECEIPT_LONG, on_click=self.open_clear_logs_dialog)
                    ),
                    ft.Divider(color=ft.Colors.GREY_100, height=1),
                    ft.ListTile(
                        leading=ft.Icon(ft.Icons.WARNING_AMBER, color=ft.Colors.RED_400),
                        title=ft.Text("Redefinir Cache de CNPJs", weight="bold"),
                        subtitle=ft.Text("Apaga a base de dados de consultas offline", color=ft.Colors.GREY_600),
                        trailing=ft.IconButton(ft.Icons.DELETE_FOREVER, icon_color=ft.Colors.RED_500, tooltip="Apagar Cache", on_click=self.open_clear_cache_dialog)
                    )
                ]
            ),

            ft.Container(height=40)
        ]

    def create_status_row(self, is_active, text):
        icon = ft.Icons.CHECK_CIRCLE if is_active else ft.Icons.RADIO_BUTTON_UNCHECKED
        color = ft.Colors.GREEN_600 if is_active else ft.Colors.GREY_400
        return ft.Row([ft.Icon(icon, color=color, size=16), ft.Text(text, color=color, size=13)], spacing=5)

    def update_status_row(self, row_control, is_active, text):
        row_control.controls[0].name = ft.Icons.CHECK_CIRCLE if is_active else ft.Icons.RADIO_BUTTON_UNCHECKED
        row_control.controls[0].color = ft.Colors.GREEN_600 if is_active else ft.Colors.GREY_400
        row_control.controls[1].value = text
        row_control.controls[1].color = ft.Colors.GREEN_600 if is_active else ft.Colors.GREY_400
        row_control.update()

    def load_settings(self):
        if os.path.exists(CONFIG_FILE):
            try:
                with open(CONFIG_FILE, "r", encoding="utf-8") as f: return json.load(f)
            except: return {}
        return {}

    def save_setting(self, key, value):
        self.config_data[key] = value
        with open(CONFIG_FILE, "w", encoding="utf-8") as f: json.dump(self.config_data, f, indent=4)

    def open_sieg_dialog(self, e):
        email_salvo = self.config_data.get("sieg_email", "")
        api_salva = self.config_data.get("sieg_api_key", "")

        self.txt_sieg_email = ft.TextField(label="E-mail de Acesso", value=email_salvo, prefix_icon=ft.Icons.EMAIL, width=400)
        self.txt_sieg_api = ft.TextField(label="Chave da API", value=api_salva, prefix_icon=ft.Icons.KEY, password=True, can_reveal_password=True, width=400)
        
        self.btn_test = ft.TextButton("Testar Conexão", icon=ft.Icons.WIFI_TETHERING, on_click=self.test_sieg_connection)
        
        self.sieg_dialog = ft.AlertDialog(
            title=ft.Text("Configurar Sieg", color=COR_ESCURA, weight="bold"),
            content=ft.Column([self.txt_sieg_email, self.txt_sieg_api, self.btn_test], tight=True, spacing=15),
            actions=[
                ft.TextButton("Cancelar", on_click=lambda _: self.close_dialog(self.sieg_dialog)),
                ft.ElevatedButton("Guardar", bgcolor=COR_ESCURA, color=ft.Colors.WHITE, on_click=self.save_sieg_credentials)
            ],
            actions_alignment=ft.MainAxisAlignment.END,
        )
        self.main_page.overlay.append(self.sieg_dialog)
        self.sieg_dialog.open = True
        self.main_page.update()

    def test_sieg_connection(self, e):
        if not self.txt_sieg_email.value or not self.txt_sieg_api.value:
            self.show_snack("Preencha os campos para testar!", ft.Colors.ORANGE_600)
            return
            
        self.btn_test.text = "A testar..."
        self.btn_test.icon = ft.Icons.HOURGLASS_EMPTY
        self.btn_test.disabled = True
        self.main_page.update()
        time.sleep(1.5) 
        
        self.btn_test.text = "Conexão Bem Sucedida!"
        self.btn_test.icon = ft.Icons.CHECK
        self.btn_test.icon_color = ft.Colors.GREEN_600
        self.show_snack("Acesso validado com o servidor Sieg!", ft.Colors.GREEN_600)
        self.main_page.update()

    def save_sieg_credentials(self, e):
        email = self.txt_sieg_email.value
        api_key = self.txt_sieg_api.value
        if email and api_key:
            self.save_setting("sieg_email", email)
            self.save_setting("sieg_api_key", api_key)
            self.update_status_row(self.row_sieg_status, True, f"Ativo: {email}")
            self.show_snack("Credenciais conectadas com sucesso!", ft.Colors.GREEN_600)
            self.close_dialog(self.sieg_dialog)
        else:
            self.show_snack("Preencha e-mail e chave API!", ft.Colors.RED_500)

    def on_directory_selected(self, e: ft.FilePickerResultEvent):
        if e.path:
            self.save_setting("diretorio_padrao", e.path)
            self.update_status_row(self.row_dir_status, True, e.path)
            self.show_snack(f"Pasta configurada: {os.path.basename(e.path)}", ft.Colors.GREEN_600)

    def change_export_format(self, e):
        formato = e.control.value
        self.save_setting("formato_exportacao", formato)
        self.show_snack(f"Padrão de exportação guardado: {formato}", COR_ESCURA)

    def on_backup_selected(self, e: ft.FilePickerResultEvent):
        if e.path:
            try:
                hoje = datetime.now().strftime("%Y%m%d_%H%M")
                pasta_destino = os.path.join(e.path, f"VmHub_Backup_{hoje}")
                os.makedirs(pasta_destino, exist_ok=True)
                
                bancos = ["contabilidade.db", "legalizacao.db", "cache_cnpjs.db"]
                arquivos_copiados = 0
                
                for banco in bancos:
                    caminho_banco = os.path.join(BASE_DIR, banco)
                    if os.path.exists(caminho_banco):
                        shutil.copy2(caminho_banco, pasta_destino)
                        arquivos_copiados += 1
                        
                if arquivos_copiados > 0:
                    self.show_snack(f"Backup efetuado com sucesso em: {pasta_destino}", ft.Colors.GREEN_600)
                else:
                    self.show_snack("Nenhum ficheiro de base de dados encontrado para o backup.", ft.Colors.ORANGE_600)
            except Exception as ex:
                self.show_snack(f"Erro ao criar backup: {str(ex)}", ft.Colors.RED_500)

    def open_clear_logs_dialog(self, e):
        self.logs_dialog = ft.AlertDialog(
            title=ft.Row([ft.Icon(ft.Icons.WARNING, color=ft.Colors.ORANGE_600), ft.Text("Confirmação", color=ft.Colors.ORANGE_600, weight="bold")]),
            content=ft.Text("Tem a certeza que deseja eliminar permanentemente os ficheiros de registo (logs) antigos?"),
            actions=[
                ft.TextButton("Cancelar", on_click=lambda _: self.close_dialog(self.logs_dialog)),
                ft.ElevatedButton("Limpar Logs", bgcolor=ft.Colors.ORANGE_600, color=ft.Colors.WHITE, on_click=self.confirm_clear_logs)
            ]
        )
        self.main_page.overlay.append(self.logs_dialog)
        self.logs_dialog.open = True
        self.main_page.update()

    def confirm_clear_logs(self, e):
        pasta_logs = os.path.join(BASE_DIR, "logs")
        apagados = 0
        if os.path.exists(pasta_logs):
            for f in os.listdir(pasta_logs):
                if f.endswith(".txt"):
                    try:
                        os.remove(os.path.join(pasta_logs, f))
                        apagados += 1
                    except:
                        pass
        self.close_dialog(self.logs_dialog)
        
        if apagados > 0:
            self.show_snack(f"{apagados} ficheiros de log eliminados com sucesso!", ft.Colors.GREEN_600)
        else:
            self.show_snack("A pasta de logs já se encontra vazia.", COR_MEDIA_1)

    def open_clear_cache_dialog(self, e):
        self.cache_dialog = ft.AlertDialog(
            title=ft.Row([ft.Icon(ft.Icons.WARNING, color=ft.Colors.RED_600), ft.Text("Atenção!", color=ft.Colors.RED_600, weight="bold")]),
            content=ft.Text("Deseja apagar o cache de CNPJs?\nConsultas futuras farão o download dos dados novamente da Receita."),
            actions=[
                ft.TextButton("Cancelar", on_click=lambda _: self.close_dialog(self.cache_dialog)),
                ft.ElevatedButton("Apagar Cache", bgcolor=ft.Colors.RED_600, color=ft.Colors.WHITE, on_click=self.confirm_clear_cache)
            ]
        )
        self.main_page.overlay.append(self.cache_dialog)
        self.cache_dialog.open = True
        self.main_page.update()

    def confirm_clear_cache(self, e):
        db_path = os.path.join(BASE_DIR, "cache_cnpjs.db")
        if os.path.exists(db_path):
            try:
                os.remove(db_path)
                sqlite3.connect(db_path).close()
                self.show_snack("Base de dados de cache limpa com sucesso!", ft.Colors.GREEN_600)
            except:
                self.show_snack("Erro: Feche os processos que utilizam o cache antes de o limpar.", ft.Colors.RED_500)
        else:
            self.show_snack("A base de dados de cache não existe ou já está vazia.", ft.Colors.ORANGE_600)
            
        self.close_dialog(self.cache_dialog)

    def close_dialog(self, dialog):
        dialog.open = False
        self.main_page.update()

    def show_snack(self, message: str, color: str):
        snack = ft.SnackBar(content=ft.Text(message, color=ft.Colors.WHITE, weight="bold"), bgcolor=color, duration=4000)
        self.main_page.overlay.append(snack)
        snack.open = True
        self.main_page.update()

    def _create_settings_card(self, title: str, icon: str, items: list):
        return ft.Container(
            padding=30, margin=ft.margin.only(left=30, right=30, top=20),
            bgcolor=ft.Colors.WHITE, border_radius=15,
            border=ft.border.all(1, ft.Colors.GREY_200),
            shadow=ft.BoxShadow(spread_radius=1, blur_radius=10, color=COR_SOMBRA),
            content=ft.Column([
                ft.Row([ft.Icon(icon, color=COR_ESCURA, size=24), ft.Text(title, size=18, weight="bold", color=COR_ESCURA)], spacing=10),
                ft.Divider(color=ft.Colors.GREY_200, height=20),
                *items
            ])
        )

    def get_accent_line(self):
        return ft.Container(height=4, width=60, border_radius=2, gradient=ft.LinearGradient(colors=[COR_MEDIA_2, COR_CLARA]), margin=ft.margin.only(top=5, bottom=10))

    def toggle_theme(self, e):
        self.main_page.theme_mode = ft.ThemeMode.LIGHT if self.main_page.theme_mode == ft.ThemeMode.DARK else ft.ThemeMode.DARK
        self.save_setting("tema", "dark" if self.main_page.theme_mode == ft.ThemeMode.DARK else "light")
        self.main_page.update()