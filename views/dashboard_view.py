import flet as ft
import os
import datetime
import glob
import math 
import subprocess
from datetime import date, timedelta

try:
    from src.utils.database import get_total_users
except ImportError:
    def get_total_users(): return 0

# Paleta de cores corporativa
COR_ESCURA = "#326b9b"
COR_MEDIA_1 = "#74a4cc"
COR_MEDIA_2 = "#74acd4"
COR_CLARA = "#a7d2eb"
COR_FUNDO = "#f4f8fb" 
COR_SOMBRA = "#1A326b9b" 


class HomeStatsView(ft.Column):
    def __init__(self, page_instance, user_data):
        super().__init__()
        self.page_instance = page_instance
        self.user_data = user_data  
        self.expand = True 
        self.scroll = ft.ScrollMode.AUTO 

        self.all_logs_data = [] 
        
        self.current_page = 0
        self.items_per_page = 10
        self.total_pages = 1
        
        self.txt_page = ft.Text("Página 1 de 1", size=13, weight="bold", color=COR_ESCURA)
        # CORREÇÃO: Icons com "I" maiúsculo
        self.btn_prev = ft.IconButton(ft.Icons.ARROW_BACK_IOS_NEW_ROUNDED, on_click=self.prev_page, disabled=True, icon_size=16, icon_color=COR_ESCURA)
        self.btn_next = ft.IconButton(ft.Icons.ARROW_FORWARD_IOS_ROUNDED, on_click=self.next_page, disabled=True, icon_size=16, icon_color=COR_ESCURA)

        self.pagination_controls = ft.Container(
            content=ft.Row([self.btn_prev, self.txt_page, self.btn_next], alignment=ft.MainAxisAlignment.CENTER),
            padding=5, bgcolor=COR_FUNDO, border_radius=8, border=ft.border.all(1, ft.Colors.GREY_200)
        )
        
        titulo_dash = "Visão Geral (Master)"
        if self.user_data.get('role') != 'master' and self.user_data.get('role') != 'admin':
            if self.user_data.get('access_fiscal') and not self.user_data.get('access_contabil'):
                titulo_dash = "Dashboard - Fiscal"
            elif self.user_data.get('access_contabil') and not self.user_data.get('access_fiscal'):
                titulo_dash = "Dashboard - Contábil"
            elif self.user_data.get('access_pessoal') or self.user_data.get('pessoal'):
                titulo_dash = "Dashboard - Pessoal"

        self.last_updated = ft.Text("Atualizado: -", size=12, color=ft.Colors.GREY)
        
        accent_line = ft.Container(
            height=4, width=60, border_radius=2,
            # CORREÇÃO: Argumento 'colors' em minúsculo
            gradient=ft.LinearGradient(colors=[COR_MEDIA_2, COR_CLARA]),
            margin=ft.margin.only(top=5, bottom=10)
        )
        
        self.stats_row = ft.Row(wrap=True, spacing=20)
        
        # CORREÇÃO: bar_groups e labels_size (padrão 0.28.3)
        self.chart = ft.BarChart(
            bar_groups=[], 
            bottom_axis=ft.ChartAxis(labels=[]),
            left_axis=ft.ChartAxis(labels_size=40), 
            border=ft.border.all(1, ft.Colors.GREY_200),
            horizontal_grid_lines=ft.ChartGridLines(color=ft.Colors.GREY_100),
            max_y=10, 
            interactive=True,
            expand=True
        )

        self.chart_container = ft.Container(
            content=self.chart,
            padding=20,
            bgcolor=ft.Colors.WHITE,
            border_radius=15,
            border=ft.border.all(1, ft.Colors.GREY_200),
            shadow=ft.BoxShadow(spread_radius=1, blur_radius=10, color=COR_SOMBRA), 
            height=250
        )
        
        self.search_field = ft.TextField(
            label="Pesquisar nos logs...",
            prefix_icon=ft.Icons.SEARCH,
            height=45,
            text_size=14,
            content_padding=10,
            border_radius=8,
            border_color=COR_CLARA,
            focused_border_color=COR_ESCURA,
            cursor_color=COR_ESCURA,
            on_change=self.filter_logs,
            expand=True
        )
        
        self.log_table = ft.DataTable(
            columns=[
                ft.DataColumn(ft.Text("Data/Hora", color=COR_ESCURA, weight="bold")),
                ft.DataColumn(ft.Text("Usuário", color=COR_ESCURA, weight="bold")),
                ft.DataColumn(ft.Text("Atividade", color=COR_ESCURA, weight="bold")),
                ft.DataColumn(ft.Text("Detalhes", color=COR_ESCURA, weight="bold")),
            ],
            rows=[],
            heading_row_color=COR_CLARA, 
            vertical_lines=ft.border.BorderSide(1, ft.Colors.TRANSPARENT), 
            horizontal_lines=ft.border.BorderSide(1, ft.Colors.GREY_100),
            column_spacing=20,
            data_row_max_height=float("inf"),
        )

        self.table_container = ft.Container(
            content=ft.Column(
                [self.log_table], 
                scroll=ft.ScrollMode.AUTO, 
                expand=True
            ),
            border=ft.border.all(1, ft.Colors.GREY_200),
            border_radius=10,
            bgcolor=ft.Colors.WHITE,
            shadow=ft.BoxShadow(spread_radius=1, blur_radius=10, color=COR_SOMBRA),
            padding=0,
            expand=True 
        )
        
        self.controls = [
            ft.Container(padding=10, content=ft.Row([
                ft.Column([
                    ft.Text(titulo_dash, size=28, weight="bold", color=COR_ESCURA),
                    accent_line
                ], spacing=0),
                
                ft.Row([
                    self.last_updated,
                    ft.IconButton(ft.Icons.REFRESH, icon_color=COR_MEDIA_1, on_click=self.refresh_data, tooltip="Recarregar"),
                    ft.Container(
                        content=ft.ElevatedButton(
                            "Limpar Logs", 
                            on_click=self.open_clear_logs_dialog, 
                            bgcolor=ft.Colors.RED_ACCENT, 
                            icon=ft.Icons.DELETE, 
                            color=ft.Colors.WHITE
                        ),
                        visible=(self.user_data.get('role') == 'master' or self.user_data.get('username') == 'admin')
                    )
                ])
            ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN)),
            
            ft.Container(content=self.stats_row, padding=10),

            ft.Container(padding=ft.padding.symmetric(horizontal=10), content=ft.Column([
                ft.Text("Atividades Recentes (Seu Setor)", weight="bold", size=16, color=COR_ESCURA),
                self.chart_container,
            ])),
            
            ft.Container(height=10),

            ft.Container(
                padding=ft.padding.symmetric(horizontal=10), 
                expand=True,
                content=ft.Column([
                    ft.Row([
                        ft.Text("Registro de Atividades", size=18, weight="bold", color=COR_ESCURA),
                        self.pagination_controls
                    ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
                    ft.Row([self.search_field]),
                    self.table_container
                ], expand=True)
            )
        ]

    def did_mount(self):
        self.refresh_data(None)

    def _is_log_relevant(self, log_text):
        is_master = (self.user_data.get('role') == 'master' or self.user_data.get('username') == 'admin')
        can_fiscal = self.user_data.get('access_fiscal') or self.user_data.get('fiscal')
        can_contabil = self.user_data.get('access_contabil') or self.user_data.get('contabil')
        can_pessoal = self.user_data.get('access_pessoal') or self.user_data.get('pessoal')
        text_lower = log_text.lower()
        
        if is_master: return True
        
        keywords_fiscal = ['fiscal', 'nfe', 'xml', 'tribut', 'sieg']
        keywords_contabil = ['contabil', 'contábil', 'sped', 'balancete', 'folha']
        keywords_pessoal = ['pessoal', 'consignado', 'dp', 'concilia']
        
        is_relevant = False
        if can_fiscal and any(k in text_lower for k in keywords_fiscal): is_relevant = True
        if can_contabil and any(k in text_lower for k in keywords_contabil): is_relevant = True
        if can_pessoal and any(k in text_lower for k in keywords_pessoal): is_relevant = True
        if self.user_data['username'].lower() in text_lower: is_relevant = True
            
        return is_relevant

    def refresh_data(self, e):
        self.load_logs_data()
        self.render_table(filter_term=self.search_field.value.lower() if self.search_field.value else "")

        total_logs_visible = len(self.all_logs_data)
        sessions_today = self.count_sessions_today_filtered()
        total_users_db = get_total_users() 
        
        self.stats_row.controls = [
            self.build_stat_card("Total Usuários", str(total_users_db), ft.Icons.PEOPLE, COR_MEDIA_1),
            self.build_stat_card("Atividades Hoje", str(sessions_today), ft.Icons.TRENDING_UP, COR_ESCURA),
            self.build_stat_card("Registros Visíveis", str(total_logs_visible), ft.Icons.LIST_ALT, COR_MEDIA_2),
        ]

        try:
            days, counts = self._sessions_last_7_days_filtered()
            self._update_native_chart(days, counts)
        except Exception as ex:
            print(f"Erro no gráfico: {ex}")

        self.last_updated.value = f"Atualizado: {datetime.datetime.now().strftime('%H:%M:%S')}"
        self.update()

    def _update_native_chart(self, labels, counts):
        if not counts: return
        max_val = max(counts) + 2
        self.chart.max_y = max_val
        new_groups = []
        for i, (label, count) in enumerate(zip(labels, counts)):
            new_groups.append(
                ft.BarChartGroup(
                    x=i,
                    bar_rods=[ 
                        ft.BarChartRod(
                            from_y=0, to_y=count, width=30,
                            color=COR_CLARA if i < 6 else COR_ESCURA,
                            tooltip=f"{label}\n{count} ações",
                            border_radius=ft.border_radius.vertical(top=6, bottom=0),
                        )
                    ]
                )
            )
        self.chart.bar_groups = new_groups 
        self.chart.bottom_axis.labels = [
            ft.ChartAxisLabel(value=i, label=ft.Text(lbl, size=10, weight="bold", color=COR_MEDIA_1)) for i, lbl in enumerate(labels)
        ]
        self.chart.update()

    def load_logs_data(self):
        self.all_logs_data = []
        log_dir = "logs"
        if not os.path.exists(log_dir): return

        files = glob.glob(os.path.join(log_dir, "*.txt"))
        files.sort(key=os.path.getmtime, reverse=True)

        for fpath in files[:150]:
            last_line = ""
            try:
                with open(fpath, 'r', encoding='utf-8') as f:
                    lines = [l.strip() for l in f if l.strip()]
                    if lines:
                        for l in reversed(lines):
                            if "Session started" not in l:
                                last_line = l
                                break
                        if not last_line and lines: last_line = lines[-1]
            except: continue

            if not self._is_log_relevant(last_line): continue

            fname = os.path.basename(fpath)
            user = "Sistema"
            parts = fname.split('_')
            if len(parts) > 1: user = parts[1]

            mtime = os.path.getmtime(fpath)
            dt_str = datetime.datetime.fromtimestamp(mtime).strftime("%d/%m/%Y %H:%M")
            short_desc = (last_line[:60] + '...') if len(last_line) > 60 else last_line

            self.all_logs_data.append({
                "path": fpath, "date": dt_str, "user": user, "action": short_desc, "full_text": last_line 
            })

    def filter_logs(self, e):
        self.current_page = 0
        term = self.search_field.value.lower()
        self.render_table(filter_term=term)

    def prev_page(self, e):
        if self.current_page > 0:
            self.current_page -= 1
            self.render_table(filter_term=self.search_field.value.lower())

    def next_page(self, e):
        if self.current_page < self.total_pages - 1:
            self.current_page += 1
            self.render_table(filter_term=self.search_field.value.lower())

    def render_table(self, filter_term=""):
        self.log_table.rows.clear()
        
        filtered_data = []
        for item in self.all_logs_data:
            search_str = f"{item['date']} {item['user']} {item['full_text']}".lower()
            if filter_term and filter_term not in search_str: continue
            filtered_data.append(item)

        total_items = len(filtered_data)
        self.total_pages = max(1, math.ceil(total_items / self.items_per_page))
        
        if self.current_page >= self.total_pages:
            self.current_page = max(0, self.total_pages - 1)

        start_idx = self.current_page * self.items_per_page
        end_idx = start_idx + self.items_per_page
        page_items = filtered_data[start_idx:end_idx]

        for item in page_items:
            btn_details = ft.IconButton(
                icon=ft.Icons.VISIBILITY,
                icon_color=COR_MEDIA_1,
                tooltip="Ver detalhes",
                on_click=lambda e, p=item['path']: self.show_full_log_dialog(p)
            )

            self.log_table.rows.append(
                ft.DataRow(cells=[
                    ft.DataCell(ft.Text(item['date'], size=12)),
                    ft.DataCell(ft.Text(item['user'].upper(), weight="bold", size=12, color=COR_ESCURA)),
                    ft.DataCell(ft.Text(item['action'], size=12, color=ft.Colors.GREY_800)),
                    ft.DataCell(btn_details),
                ])
            )
            
        self.txt_page.value = f"Página {self.current_page + 1} de {self.total_pages}"
        self.btn_prev.disabled = (self.current_page == 0)
        self.btn_next.disabled = (self.current_page >= self.total_pages - 1)

        self.txt_page.update()
        self.btn_prev.update()
        self.btn_next.update()
        self.log_table.update()

    def show_full_log_dialog(self, file_path):
        content_text = ""
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                content_text = f.read()
        except Exception as ex:
            content_text = f"Erro leitura: {ex}"

        dlg = ft.AlertDialog(
            title=ft.Text("Detalhes do Log", color=COR_ESCURA, weight="bold"),
            content=ft.Container(
                content=ft.Column([
                    ft.Text(content_text, font_family="Consolas", size=12, selectable=True)
                ], scroll=ft.ScrollMode.AUTO),
                width=700, height=500,
                bgcolor=ft.Colors.GREY_100, border_radius=5, padding=10
            ),
            actions=[ft.TextButton("Fechar", on_click=lambda e: self.page_instance.close(dlg), style=ft.ButtonStyle(color=COR_ESCURA))],
        )
        self.page_instance.open(dlg)

    def _sessions_last_7_days_filtered(self):
        today = date.today()
        labels, counts = [], []
        for i in range(6, -1, -1):
            d = today - timedelta(days=i)
            d_str = d.strftime("%d/%m") 
            d_check = d.strftime("%d/%m/%Y") 
            labels.append(d_str)
            cnt = sum(1 for item in self.all_logs_data if item['date'].startswith(d_check))
            counts.append(cnt)
        return labels, counts

    def count_sessions_today_filtered(self):
        today_str = datetime.datetime.now().strftime("%d/%m/%Y")
        return sum(1 for item in self.all_logs_data if item['date'].startswith(today_str))

    def build_stat_card(self, title, value, icon, color):
        return ft.Card(
            elevation=10,
            content=ft.Container(
                width=220, padding=20, 
                bgcolor=ft.Colors.WHITE,
                border_radius=15,
                border=ft.border.only(top=ft.border.BorderSide(4, COR_ESCURA)),
                content=ft.Column([
                    ft.Row([
                        ft.Icon(icon, size=28, color=color), 
                        ft.Text(title, size=13, color=ft.Colors.GREY_600, weight="bold")
                    ]),
                    ft.Text(value, size=32, weight="w900", color=COR_ESCURA)
                ], spacing=10)
            )
        )
    
    def open_clear_logs_dialog(self, e):
        if self.user_data.get('role') != 'master': return
        self.dlg_clear = ft.AlertDialog(
            title=ft.Text("Atenção"),
            content=ft.Text("Isso apagará o histórico. Confirmar?"),
            actions=[
                ft.TextButton("Apagar Tudo", on_click=self._confirm_delete_all, style=ft.ButtonStyle(color=ft.Colors.RED)),
                ft.TextButton("Cancelar", on_click=lambda e: self.page_instance.close(self.dlg_clear))
            ]
        )
        self.page_instance.open(self.dlg_clear)

    def _confirm_delete_all(self, e):
        self.page_instance.close(self.dlg_clear)
        try:
            for f in glob.glob(os.path.join("logs", "*.txt")): os.remove(f)
            self.page_instance.open(ft.SnackBar(ft.Text("Histórico limpo!"), bgcolor="green"))
        except: pass
        self.refresh_data(None)


class DashboardView(ft.Row):
    def __init__(self, page, user_data, logout_callback):
        super().__init__()
        self.page_instance = page
        self.user_data = user_data  
        self.logout_callback = logout_callback
        self.expand = True
        self.spacing = 0 
        
        self.nav_rail = ft.NavigationRail(
            selected_index=0,
            label_type=ft.NavigationRailLabelType.ALL,
            min_width=100,
            min_extended_width=200,
            group_alignment=-0.9,
            destinations=[],
            on_change=self.on_nav_change,
            bgcolor=ft.Colors.WHITE,
            indicator_color=COR_CLARA, 
        )
        
        self.nav_container = ft.Container(
            content=self.nav_rail,
            bgcolor=ft.Colors.WHITE,
            border=ft.border.only(right=ft.border.BorderSide(1, ft.Colors.GREY_200)),
            shadow=ft.BoxShadow(spread_radius=1, blur_radius=10, color=COR_SOMBRA),
        )

        self.menu_mapping = {} 
        self.config_menu()

        self.content_area = ft.Container(
            expand=True, 
            padding=30,
            bgcolor=COR_FUNDO 
        )
        
        self.controls = [
            self.nav_container,
            self.content_area
        ]

    def did_mount(self):
        if self.menu_mapping:
            first_key = self.menu_mapping[0]
            self.navigate_to(first_key)

    def config_menu(self):
        idx = 0
        role = self.user_data.get('role', 'user')
        is_master = (role == 'master' or role == 'admin')
        
        has_fiscal = self.user_data.get('fiscal', False) or self.user_data.get('access_fiscal', False)
        has_contabil = self.user_data.get('contabil', False) or self.user_data.get('access_contabil', False)
        has_legal = self.user_data.get('legal', False) or self.user_data.get('access_legal', False)
        has_pessoal = self.user_data.get('pessoal', False) or self.user_data.get('access_pessoal', False)
        has_dashboard = self.user_data.get('dashboard', False) or self.user_data.get('access_dashboard', False)
        has_logs = self.user_data.get('logs', False) or self.user_data.get('access_logs', False)
        has_config = self.user_data.get('config', False) or self.user_data.get('access_config', False)
        
        if is_master or has_dashboard:
            self.nav_rail.destinations.append(
                ft.NavigationRailDestination(icon=ft.Icons.DASHBOARD, label="Dashboard")
            )
            self.menu_mapping[idx] = "home"
            idx += 1

        if is_master or has_fiscal:
            self.nav_rail.destinations.append(
                ft.NavigationRailDestination(icon=ft.Icons.RECEIPT_LONG, label="Fiscal")
            )
            self.menu_mapping[idx] = "fiscal"
            idx += 1
            
            self.nav_rail.destinations.append(
                ft.NavigationRailDestination(icon=ft.Icons.ANALYTICS, label="Análise Fiscal")
            )
            self.menu_mapping[idx] = "analise_fiscal"
            idx += 1

        if is_master or has_contabil:
            self.nav_rail.destinations.append(
                ft.NavigationRailDestination(icon=ft.Icons.CALCULATE, label="Contábil")
            )
            self.menu_mapping[idx] = "contabil"
            idx += 1

        if is_master or has_legal:
             self.nav_rail.destinations.append(
                ft.NavigationRailDestination(icon=ft.Icons.DOMAIN_VERIFICATION, label="Legalização")
            )
             self.menu_mapping[idx] = "legal"
             idx += 1

        if is_master or has_pessoal:
             self.nav_rail.destinations.append(
                ft.NavigationRailDestination(icon=ft.Icons.PEOPLE_ALT, label="Pessoal")
            )
             self.menu_mapping[idx] = "pessoal"
             idx += 1

        if is_master or has_logs:
            icon_admin = ft.Icons.ADMIN_PANEL_SETTINGS if is_master else ft.Icons.LIST_ALT
            self.nav_rail.destinations.append(
                ft.NavigationRailDestination(icon=icon_admin, label="Admin / Logs")
            )
            self.menu_mapping[idx] = "admin"
            idx += 1
        
        if is_master or has_config:
            self.nav_rail.destinations.append(
                ft.NavigationRailDestination(icon=ft.Icons.SETTINGS, label="Config")
            )
            self.menu_mapping[idx] = "settings"
            idx += 1

        self.nav_rail.destinations.append(
             ft.NavigationRailDestination(icon=ft.Icons.LOGOUT, label="Sair")
        )
        self.menu_mapping[idx] = "logout"

    def on_nav_change(self, e):
        selected_idx = e.control.selected_index
        key = self.menu_mapping.get(selected_idx)
        self.navigate_to(key)

    def navigate_to(self, key):
        self.content_area.content = None 
        
        if key == "logout":
            self.logout_callback()
            return 
        elif key == "home":
            self.content_area.content = HomeStatsView(self.page_instance, self.user_data)
        elif key == "fiscal":
            from src.views.fiscal_view import FiscalView
            self.content_area.content = FiscalView(self.page_instance)
        elif key == "analise_fiscal":
            from src.views.analise_fiscal_view import AnaliseFiscalView
            self.content_area.content = AnaliseFiscalView(self.page_instance)
        elif key == "contabil":
            from src.views.contabil_view import ContabilView
            self.content_area.content = ContabilView(self.page_instance)
        elif key == "legal":
            try:
                from src.views.legal_view import LegalizacaoView
                self.content_area.content = LegalizacaoView(self.page_instance)
            except ImportError:
                self.content_area.content = ft.Text("Erro: Módulo Legalização não carregado.")
        
        elif key == "pessoal":
            try:
                from src.views.pessoal_view import PessoalView
                self.content_area.content = PessoalView(self.page_instance)
            except ImportError:
                try:
                    from src.views.pessoal_view import get_pessoal_view
                    tela = get_pessoal_view(self.page_instance)
                    self.content_area.content = ft.Column(tela.controls, expand=True, scroll=ft.ScrollMode.AUTO)
                except Exception as e:
                    self.content_area.content = ft.Text(f"Erro ao carregar Módulo Pessoal: {e}", color="red")
        
        elif key == "admin":
            from src.views.admin_view import AdminView
            self.content_area.content = AdminView(self.page_instance, self.user_data)
        elif key == "settings":
            from src.views.settings_view import SettingsView
            self.content_area.content = SettingsView(self.page_instance)

        self.content_area.update()