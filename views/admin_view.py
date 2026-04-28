import flet as ft
from src.utils.database import add_user, get_all_users, delete_user, update_user_password, update_user_permissions
import os
from glob import glob

COR_ESCURA = "#326b9b"
COR_MEDIA_1 = "#74a4cc"
COR_MEDIA_2 = "#74acd4"
COR_CLARA = "#a7d2eb"
COR_FUNDO = "#f4f8fb" 
COR_SOMBRA = "#1A326b9b"

BASE_DIR = os.path.abspath(os.getcwd())

class AdminView(ft.Column):
    def __init__(self, page: ft.Page, current_user: dict):
        super().__init__()
        
        self.main_page = page
        self.current_user = current_user
        self.expand = True
        self.spacing = 0
        
        self.is_master = self.current_user.get('role') == 'master'
        self.is_admin = self.current_user.get('username') == 'admin' or self.is_master
        
        self.users_data = []
        
        self.tabs = ft.Tabs(
            selected_index=0,
            animation_duration=300,
            indicator_color=COR_ESCURA,
            label_color=COR_ESCURA,
            unselected_label_color=ft.Colors.GREY_500,
            expand=True
        )

        if self.is_admin:
            self.tabs.tabs.append(self.build_dashboard_tab())
            self.tabs.tabs.append(self.build_users_tab())
            
        if self.current_user.get('logs') or self.is_admin:
            self.tabs.tabs.append(self.build_logs_tab())

        if not self.tabs.tabs:
            self.tabs.tabs.append(ft.Tab(text="Acesso Negado", content=ft.Text("Não tem permissões para visualizar este módulo.", color=ft.Colors.RED)))

        self.controls = [self.tabs]

    def build_dashboard_tab(self):
        self.lbl_total_users = ft.Text("0", size=32, weight="bold", color=COR_ESCURA)
        self.lbl_admin_users = ft.Text("0", size=32, weight="bold", color=COR_ESCURA)
        self.lbl_logs_count = ft.Text("0", size=32, weight="bold", color=COR_ESCURA)

        return ft.Tab(
            text="Visão Geral",
            icon=ft.Icons.DASHBOARD,
            content=ft.Container(
                padding=ft.padding.all(30),
                expand=True,
                content=ft.Column([
                    ft.Text("Painel de Controlo do Sistema", size=28, weight="w900", color=COR_ESCURA),
                    self.get_accent_line(),
                    ft.Text("Resumo em tempo real dos acessos e saúde da plataforma.", color=ft.Colors.GREY_600),
                    ft.Container(height=20),
                    
                    ft.Row([
                        self._create_stat_card("Total de Utilizadores", ft.Icons.PEOPLE, self.lbl_total_users, COR_MEDIA_1),
                        self._create_stat_card("Admins Ativos", ft.Icons.ADMIN_PANEL_SETTINGS, self.lbl_admin_users, ft.Colors.RED_400),
                        self._create_stat_card("Ficheiros de Log", ft.Icons.RECEIPT_LONG, self.lbl_logs_count, ft.Colors.ORANGE_400),
                    ], spacing=20, alignment=ft.MainAxisAlignment.START, wrap=True),
                    
                    ft.Container(height=30),
                    
                    ft.Container(
                        padding=20, bgcolor=ft.Colors.WHITE, border_radius=15,
                        border=ft.border.all(1, ft.Colors.GREY_200),
                        shadow=ft.BoxShadow(spread_radius=1, blur_radius=10, color=COR_SOMBRA),
                        content=ft.Row([
                            ft.Icon(ft.Icons.SECURITY, color=ft.Colors.GREEN_600, size=40),
                            ft.Column([
                                ft.Text("Sistema Operacional e Seguro", weight="bold", size=16),
                                ft.Text(f"Sessão atual iniciada por: {self.current_user.get('username').upper()}", color=ft.Colors.GREY_600)
                            ], spacing=2)
                        ])
                    )
                ])
            )
        )

    def build_users_tab(self):
        self.users_table = ft.DataTable(
            columns=[
                ft.DataColumn(ft.Text("ID", color=COR_ESCURA, weight="bold")),
                ft.DataColumn(ft.Text("Utilizador", color=COR_ESCURA, weight="bold")),
                ft.DataColumn(ft.Text("Tipo", color=COR_ESCURA, weight="bold")),
                ft.DataColumn(ft.Text("Permissões Ativas", color=COR_ESCURA, weight="bold")),
                ft.DataColumn(ft.Text("Ações", color=COR_ESCURA, weight="bold")),
            ],
            rows=[], heading_row_color=COR_CLARA,
            vertical_lines=ft.border.BorderSide(1, ft.Colors.TRANSPARENT),
            horizontal_lines=ft.border.BorderSide(1, ft.Colors.GREY_100),
        )

        return ft.Tab(
            text="Gerir Utilizadores",
            icon=ft.Icons.MANAGE_ACCOUNTS,
            content=ft.Container(
                padding=ft.padding.symmetric(horizontal=30, vertical=20),
                expand=True,
                content=ft.Column([
                    ft.Row([
                        ft.Column([
                            ft.Text("Controlo de Acessos", size=28, weight="w900", color=COR_ESCURA),
                            self.get_accent_line()
                        ], spacing=0),
                        ft.Row([
                            ft.IconButton(ft.Icons.REFRESH, icon_color=COR_MEDIA_1, on_click=self.refresh_users, tooltip="Atualizar Lista"),
                            ft.ElevatedButton("Novo Utilizador", icon=ft.Icons.ADD, on_click=self.open_create_dialog, style=self.get_btn_style()),
                        ])
                    ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
                    
                    ft.Container(
                        content=ft.Row([
                            ft.Column([self.users_table], scroll=ft.ScrollMode.AUTO)
                        ], scroll=ft.ScrollMode.AUTO, expand=True),
                        expand=True, border=ft.border.all(1, ft.Colors.GREY_200),
                        border_radius=15, bgcolor=ft.Colors.WHITE,
                        shadow=ft.BoxShadow(spread_radius=1, blur_radius=10, color=COR_SOMBRA),
                        padding=0
                    )
                ])
            )
        )

    def build_logs_tab(self):
        self.logs_list = ft.ListView(expand=True, spacing=5, padding=10, auto_scroll=False)
        self.log_filter_text = ft.Text("A carregar registos...", italic=True, color=ft.Colors.GREY_600)

        return ft.Tab(
            text="Auditoria de Logs",
            icon=ft.Icons.RECEIPT_LONG,
            content=ft.Container(
                padding=ft.padding.symmetric(horizontal=30, vertical=20),
                expand=True,
                content=ft.Column([
                    ft.Row([
                        ft.Column([
                            ft.Text("Registos do Sistema", size=28, weight="w900", color=COR_ESCURA),
                            self.get_accent_line()
                        ], spacing=0),
                        ft.Row([
                            ft.IconButton(ft.Icons.DELETE_SWEEP, icon_color=ft.Colors.RED_500, tooltip="Limpar Pasta de Logs", on_click=self.clear_logs_file, visible=self.is_admin),
                            ft.IconButton(ft.Icons.REFRESH, icon_color=COR_MEDIA_1, on_click=self.load_logs, tooltip="Atualizar Logs")
                        ])
                    ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
                    
                    self.log_filter_text,
                    ft.Container(height=5),
                    
                    ft.Container(
                        content=self.logs_list,
                        expand=True, border=ft.border.all(1, ft.Colors.GREY_200),
                        border_radius=15, bgcolor=ft.Colors.WHITE,
                        shadow=ft.BoxShadow(spread_radius=1, blur_radius=10, color=COR_SOMBRA),
                        padding=10
                    )
                ])
            )
        )

    def did_mount(self):
        if self.is_admin:
            self.refresh_users(None)
        if self.current_user.get('logs') or self.is_admin:
            self.load_logs(None)

    def force_check_update(self, e):
        e.control.update()

    def refresh_users(self, e):
        try:
            self.users_data = get_all_users()
            self.users_table.rows = []
            
            total_admins = 0
            
            for r in self.users_data:
                if r[2] in ["master", "admin"]:
                    total_admins += 1

                perms = []
                if r[3]: perms.append("Fisc")
                if r[4]: perms.append("Cont")
                if r[7]: perms.append("Leg")
                if r[9]: perms.append("Dash")
                if r[5]: perms.append("BD")
                if r[6]: perms.append("Cfg")
                if r[8]: perms.append("Logs")
                if len(r) > 10 and r[10]: perms.append("AnaFisc") 
                if len(r) > 11 and r[11]: perms.append("DP") 

                perms_str = " • ".join(perms) if perms else "Sem acessos"

                self.users_table.rows.append(
                    ft.DataRow(cells=[
                        ft.DataCell(ft.Text(str(r[0]))),
                        ft.DataCell(ft.Text(r[1], weight="bold")),
                        ft.DataCell(ft.Container(
                            content=ft.Text(r[2].upper(), size=12, weight="bold", color=ft.Colors.WHITE),
                            bgcolor=ft.Colors.RED_400 if r[2] in ["master", "admin"] else COR_MEDIA_1,
                            padding=ft.padding.symmetric(horizontal=10, vertical=4),
                            border_radius=10
                        )),
                        ft.DataCell(ft.Text(perms_str, color=ft.Colors.GREY_700, size=11)),
                        ft.DataCell(
                            ft.Row([
                                ft.IconButton(
                                    ft.Icons.TUNE, 
                                    icon_color=COR_MEDIA_2, 
                                    tooltip="Editar Permissões", 
                                    on_click=lambda e, user_data=r: self.open_edit_permissions_dialog(user_data)
                                ),
                                ft.IconButton(
                                    ft.Icons.PASSWORD, 
                                    icon_color=COR_ESCURA, 
                                    tooltip="Alterar Senha", 
                                    on_click=lambda e, uid=r[0], uname=r[1]: self.open_edit_password_dialog(uid, uname)
                                ),
                                ft.IconButton(
                                    ft.Icons.DELETE, 
                                    icon_color=ft.Colors.RED_400, 
                                    tooltip="Eliminar Utilizador", 
                                    disabled=(r[1] == 'admin'),
                                    on_click=lambda e, uid=r[0], uname=r[1]: self.confirm_delete_user(uid, uname)
                                )
                            ])
                        ),
                    ])
                )
            
            if hasattr(self, 'lbl_total_users'):
                self.lbl_total_users.value = str(len(self.users_data))
                self.lbl_admin_users.value = str(total_admins)
            
            self.update() 
        except Exception as ex:
            print(f"Erro ao tentar preencher a tabela de utilizadores: {ex}")

    def load_logs(self, e):
        self.logs_list.controls.clear()
        
        can_see_fiscal = self.current_user.get('fiscal', False)
        can_see_contabil = self.current_user.get('contabil', False)
        can_see_pessoal = self.current_user.get('pessoal', False)

        info_text = "Filtro Ativo: "  
        if self.is_admin: info_text += "Visualização Global"
        elif can_see_fiscal and can_see_contabil: info_text += "Fiscal & Contábil"
        elif can_see_fiscal: info_text += "Apenas Fiscal"
        elif can_see_contabil: info_text += "Apenas Contábil"
        elif can_see_pessoal: info_text += "Apenas Pessoal"
        
        self.log_filter_text.value = info_text

        try:
            logs_dir = os.path.join(BASE_DIR, "logs")
            log_files = []
            
            if os.path.exists(logs_dir):
                log_files = sorted(glob(os.path.join(logs_dir, "*.txt")), key=os.path.getmtime, reverse=True)
            
            if not log_files:
                self.logs_list.controls.append(ft.Text("A pasta de logs está vazia no momento.", color=ft.Colors.GREY_500))
                if hasattr(self, 'lbl_logs_count'): self.lbl_logs_count.value = "0"
                self.update()
                return

            if hasattr(self, 'lbl_logs_count'): 
                self.lbl_logs_count.value = str(len(log_files))

            all_lines = []
            for file_path in log_files[:5]:
                with open(file_path, "r", encoding="utf-8") as f:
                    all_lines.extend(f.readlines())

            for line in reversed(all_lines): 
                line_lower = line.lower()
                show_line = False

                if self.is_admin:
                    show_line = True
                else:
                    if can_see_fiscal and any(x in line_lower for x in ['fiscal', 'nfe', 'xml', 'tribut', 'sieg']): show_line = True
                    if can_see_contabil and any(x in line_lower for x in ['contabil', 'sped', 'balancete']): show_line = True
                    if can_see_pessoal and any(x in line_lower for x in ['pessoal', 'consignado', 'dp']): show_line = True
                    if self.current_user['username'].lower() in line_lower: show_line = True

                if show_line:
                    cor_texto = ft.Colors.BLACK87
                    if "erro" in line_lower or "falha" in line_lower: cor_texto = ft.Colors.RED_700
                    elif "sucesso" in line_lower: cor_texto = ft.Colors.GREEN_700
                    
                    self.logs_list.controls.append(
                        ft.Container(
                            content=ft.Text(line.strip(), size=12, color=cor_texto, font_family="Consolas"),
                            border=ft.border.only(bottom=ft.border.BorderSide(1, ft.Colors.GREY_100)),
                            padding=ft.padding.symmetric(vertical=8, horizontal=5)
                        )
                    )
            self.update()

        except Exception as ex:
            self.logs_list.controls.append(ft.Text(f"Erro ao ler os logs: {ex}", color=ft.Colors.RED))
            self.update()

    def clear_logs_file(self, e):
        try:
            logs_dir = os.path.join(BASE_DIR, "logs")
            if os.path.exists(logs_dir):
                for f in os.listdir(logs_dir):
                    if f.endswith(".txt"):
                        os.remove(os.path.join(logs_dir, f))
                self.load_logs(None)
                self._show_snack("Pasta de logs esvaziada com sucesso!", ft.Colors.GREEN)
        except Exception as ex:
            self._show_snack(f"Erro ao limpar logs: {ex}", ft.Colors.RED)

    def open_create_dialog(self, e):
        self.new_username = ft.TextField(label="Nome de Utilizador", **self.get_tf_style())
        self.new_password = ft.TextField(label="Senha", password=True, can_reveal_password=True, **self.get_tf_style())
        
        self.role_dropdown = ft.Dropdown(
            label="Tipo de Conta",
            options=[ft.dropdown.Option("user", "Utilizador Comum"), ft.dropdown.Option("admin", "Admin Setorial")],
            value="user", **self.get_dropdown_style()
        )
        
        self.chk_dashboard = ft.Checkbox(label="Dashboard", value=True, fill_color=COR_ESCURA, on_change=self.force_check_update)
        self.chk_fiscal = ft.Checkbox(label="Fiscal", value=True, fill_color=COR_ESCURA, on_change=self.force_check_update)
        self.chk_analise_fiscal = ft.Checkbox(label="Análise Fiscal", value=False, fill_color=COR_ESCURA, on_change=self.force_check_update) 
        self.chk_contabil = ft.Checkbox(label="Contábil", value=False, fill_color=COR_ESCURA, on_change=self.force_check_update)
        self.chk_legal = ft.Checkbox(label="Legalização", value=False, fill_color=COR_ESCURA, on_change=self.force_check_update)
        self.chk_pessoal = ft.Checkbox(label="Pessoal (DP)", value=False, fill_color=COR_ESCURA, on_change=self.force_check_update)
        
        self.chk_db = ft.Checkbox(label="Base de Dados", value=False, fill_color=COR_ESCURA, on_change=self.force_check_update)
        self.chk_config = ft.Checkbox(label="Configurações", value=False, fill_color=COR_ESCURA, on_change=self.force_check_update)
        self.chk_logs = ft.Checkbox(label="Admin Logs", value=False, fill_color=COR_ESCURA, on_change=self.force_check_update)

        self.dialog_obj = ft.AlertDialog(
            shape=ft.RoundedRectangleBorder(radius=15), bgcolor=ft.Colors.WHITE,
            title=ft.Text("Novo Utilizador", color=COR_ESCURA, weight="bold"),
            content=ft.Container(
                width=500, 
                content=ft.Column([
                    self.new_username, self.new_password, self.role_dropdown,
                    ft.Divider(color=ft.Colors.GREY_200),
                    
                    ft.Text("Módulos Operacionais:", weight="bold", color=COR_ESCURA),
                    ft.Row([self.chk_dashboard, self.chk_fiscal, self.chk_analise_fiscal, self.chk_contabil, self.chk_legal, self.chk_pessoal], wrap=True),
                    
                    ft.Divider(color=ft.Colors.GREY_200),
                    ft.Text("Módulos Administrativos:", weight="bold", color=COR_ESCURA),
                    ft.Row([self.chk_db, self.chk_config, self.chk_logs], wrap=True)
                ], tight=True, scroll=ft.ScrollMode.AUTO)
            ),
            actions=[
                ft.TextButton("Cancelar", on_click=self.close_dialog, style=ft.ButtonStyle(color=ft.Colors.GREY_700)),
                ft.ElevatedButton("Guardar Utilizador", on_click=self.save_user, style=self.get_btn_style())
            ]
        )
        self.main_page.overlay.append(self.dialog_obj)
        self.dialog_obj.open = True
        self.main_page.update()

    def close_dialog(self, e):
        if hasattr(self, 'dialog_obj'):
            self.dialog_obj.open = False
            self.main_page.update()

    def save_user(self, e):
        if not self.new_username.value or not self.new_password.value:
            self._show_snack("Preencha o utilizador e a senha!", ft.Colors.RED)
            return
        try:
            success, msg = add_user(
                username=self.new_username.value, password=self.new_password.value, role=self.role_dropdown.value,
                fiscal=self.chk_fiscal.value, contabil=self.chk_contabil.value, db=self.chk_db.value,
                config=self.chk_config.value, legal=self.chk_legal.value, logs=self.chk_logs.value,
                dashboard=self.chk_dashboard.value, analise_fiscal=self.chk_analise_fiscal.value,
                pessoal=self.chk_pessoal.value 
            )
            if success:
                self.close_dialog(None)
                self.refresh_users(None)
                self._show_snack("Utilizador criado com sucesso!", ft.Colors.GREEN)
            else:
                self._show_snack(f"Erro ao guardar: {msg}", ft.Colors.RED)
        except Exception as ex:
            print(f"Falha no save_user: {ex}")

    def open_edit_permissions_dialog(self, user_data):
        self.edit_perm_user_id = user_data[0]
        username = user_data[1]
        
        self.edit_role_dropdown = ft.Dropdown(
            label="Tipo de Conta",
            options=[ft.dropdown.Option("user", "Utilizador Comum"), ft.dropdown.Option("admin", "Admin Setorial")],
            value=user_data[2], **self.get_dropdown_style()
        )
        
        self.edit_chk_dashboard = ft.Checkbox(label="Dashboard", value=bool(user_data[9]), fill_color=COR_ESCURA, on_change=self.force_check_update)
        self.edit_chk_fiscal = ft.Checkbox(label="Fiscal", value=bool(user_data[3]), fill_color=COR_ESCURA, on_change=self.force_check_update)
        self.edit_chk_analise_fiscal = ft.Checkbox(label="Análise Fiscal", value=bool(user_data[10]) if len(user_data)>10 else False, fill_color=COR_ESCURA, on_change=self.force_check_update)
        self.edit_chk_contabil = ft.Checkbox(label="Contábil", value=bool(user_data[4]), fill_color=COR_ESCURA, on_change=self.force_check_update)
        self.edit_chk_legal = ft.Checkbox(label="Legalização", value=bool(user_data[7]), fill_color=COR_ESCURA, on_change=self.force_check_update)
        self.edit_chk_pessoal = ft.Checkbox(label="Pessoal (DP)", value=bool(user_data[11]) if len(user_data)>11 else False, fill_color=COR_ESCURA, on_change=self.force_check_update)
        
        self.edit_chk_db = ft.Checkbox(label="Base de Dados", value=bool(user_data[5]), fill_color=COR_ESCURA, on_change=self.force_check_update)
        self.edit_chk_config = ft.Checkbox(label="Configurações", value=bool(user_data[6]), fill_color=COR_ESCURA, on_change=self.force_check_update)
        self.edit_chk_logs = ft.Checkbox(label="Admin Logs", value=bool(user_data[8]), fill_color=COR_ESCURA, on_change=self.force_check_update)

        self.edit_perm_dialog = ft.AlertDialog(
            shape=ft.RoundedRectangleBorder(radius=15), bgcolor=ft.Colors.WHITE,
            title=ft.Text(f"Editar Permissões: {username}", color=COR_ESCURA, weight="bold"),
            content=ft.Container(
                width=500, 
                content=ft.Column([
                    self.edit_role_dropdown,
                    ft.Divider(color=ft.Colors.GREY_200),
                    
                    ft.Text("Módulos Operacionais:", weight="bold", color=COR_ESCURA),
                    ft.Row([self.edit_chk_dashboard, self.edit_chk_fiscal, self.edit_chk_analise_fiscal, self.edit_chk_contabil, self.edit_chk_legal, self.edit_chk_pessoal], wrap=True),
                    
                    ft.Divider(color=ft.Colors.GREY_200),
                    ft.Text("Módulos Administrativos:", weight="bold", color=COR_ESCURA),
                    ft.Row([self.edit_chk_db, self.edit_chk_config, self.edit_chk_logs], wrap=True)
                ], tight=True, scroll=ft.ScrollMode.AUTO)
            ),
            actions=[
                ft.TextButton("Cancelar", on_click=lambda _: self.close_edit_perm_dialog(), style=ft.ButtonStyle(color=ft.Colors.GREY_700)),
                ft.ElevatedButton("Atualizar Permissões", on_click=self.save_edited_permissions, style=self.get_btn_style())
            ]
        )
        self.main_page.overlay.append(self.edit_perm_dialog)
        self.edit_perm_dialog.open = True
        self.main_page.update()

    def close_edit_perm_dialog(self):
        if hasattr(self, 'edit_perm_dialog'):
            self.edit_perm_dialog.open = False
            self.main_page.update()

    def save_edited_permissions(self, e):
        try:
            success, msg = update_user_permissions(
                user_id=self.edit_perm_user_id,
                role=self.edit_role_dropdown.value,
                fiscal=self.edit_chk_fiscal.value,
                contabil=self.edit_chk_contabil.value,
                db=self.edit_chk_db.value,
                config=self.edit_chk_config.value,
                legal=self.edit_chk_legal.value,
                logs=self.edit_chk_logs.value,
                dashboard=self.edit_chk_dashboard.value,
                analise_fiscal=self.edit_chk_analise_fiscal.value,
                pessoal=self.edit_chk_pessoal.value 
            )
            if success:
                self.close_edit_perm_dialog()
                self.refresh_users(None)
                self._show_snack("Permissões atualizadas com sucesso!", ft.Colors.GREEN)
            else:
                self._show_snack(f"Erro ao atualizar: {msg}", ft.Colors.RED)
        except Exception as ex:
            print(f"Falha ao guardar permissões: {ex}")

    def confirm_delete_user(self, uid, username):
        self.delete_dialog = ft.AlertDialog(
            title=ft.Row([ft.Icon(ft.Icons.WARNING, color=ft.Colors.RED_600), ft.Text("Atenção!", color=ft.Colors.RED_600, weight="bold")]),
            content=ft.Text(f"Tem a certeza que deseja eliminar o utilizador '{username}'?\nEsta ação não pode ser desfeita."),
            actions=[
                ft.TextButton("Cancelar", on_click=lambda _: self.close_delete_dialog()),
                ft.ElevatedButton("Eliminar", bgcolor=ft.Colors.RED_600, color=ft.Colors.WHITE, on_click=lambda _: self.execute_delete_user(uid))
            ]
        )
        self.main_page.overlay.append(self.delete_dialog)
        self.delete_dialog.open = True
        self.main_page.update()

    def close_delete_dialog(self):
        if hasattr(self, 'delete_dialog'):
            self.delete_dialog.open = False
            self.main_page.update()

    def execute_delete_user(self, uid):
        try:
            delete_user(uid)
            self.close_delete_dialog()
            self.refresh_users(None)
            self._show_snack("Utilizador removido do sistema!", ft.Colors.GREEN)
        except Exception as ex:
            print(ex)

    def open_edit_password_dialog(self, uid, username):
        self.edit_user_id = uid
        self.edit_password_field = ft.TextField(
            label=f"Nova senha para '{username}'", password=True, can_reveal_password=True, **self.get_tf_style()
        )
        self.edit_dialog_obj = ft.AlertDialog(
            shape=ft.RoundedRectangleBorder(radius=15), bgcolor=ft.Colors.WHITE,
            title=ft.Text("Atualizar Senha", color=COR_ESCURA, weight="bold"),
            content=self.edit_password_field,
            actions=[
                ft.TextButton("Cancelar", on_click=lambda _: self.close_edit_password_dialog(), style=ft.ButtonStyle(color=ft.Colors.GREY_700)),
                ft.ElevatedButton("Guardar Alteração", on_click=self.save_new_password, style=self.get_btn_style())
            ]
        )
        self.main_page.overlay.append(self.edit_dialog_obj)
        self.edit_dialog_obj.open = True
        self.main_page.update()

    def close_edit_password_dialog(self):
        if hasattr(self, 'edit_dialog_obj'):
            self.edit_dialog_obj.open = False
            self.main_page.update()

    def save_new_password(self, e):
        if not self.edit_password_field.value: return
        success, msg = update_user_password(self.edit_user_id, self.edit_password_field.value)
        if success:
            self.close_edit_password_dialog()
            self._show_snack("Senha atualizada com sucesso!", ft.Colors.GREEN)
        else:
            self._show_snack(f"Erro ao alterar senha: {msg}", ft.Colors.RED)

    def _show_snack(self, message, color):
        snack = ft.SnackBar(ft.Text(message, color=ft.Colors.WHITE, weight="bold"), bgcolor=color)
        self.main_page.overlay.append(snack)
        snack.open = True
        self.main_page.update()

    def _create_stat_card(self, title, icon, value_control, color):
        return ft.Container(
            padding=20, width=220, bgcolor=ft.Colors.WHITE,
            border_radius=15, border=ft.border.all(1, ft.Colors.GREY_200),
            shadow=ft.BoxShadow(spread_radius=1, blur_radius=10, color=COR_SOMBRA),
            content=ft.Column([
                ft.Row([ft.Icon(icon, color=color, size=24), ft.Text(title, color=ft.Colors.GREY_600, weight="bold")], spacing=10),
                value_control
            ], spacing=10)
        )

    def get_tf_style(self):
        return {"border_radius": 8, "border_color": COR_CLARA, "focused_border_color": COR_ESCURA, "cursor_color": COR_ESCURA, "content_padding": 15}

    def get_dropdown_style(self):
        return {"border_radius": 8, "border_color": COR_CLARA, "focused_border_color": COR_ESCURA, "content_padding": 15}

    def get_btn_style(self, is_primary=True):
        bg = COR_ESCURA if is_primary else ft.Colors.WHITE
        fg = ft.Colors.WHITE if is_primary else COR_ESCURA
        return ft.ButtonStyle(bgcolor=bg, color=fg, shape=ft.RoundedRectangleBorder(radius=8), padding=ft.padding.symmetric(horizontal=20, vertical=15))

    def get_accent_line(self):
        return ft.Container(height=4, width=60, border_radius=2, gradient=ft.LinearGradient(colors=[COR_MEDIA_2, COR_CLARA]), margin=ft.margin.only(top=5, bottom=15))