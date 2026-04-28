import flet as ft
import os
from datetime import datetime, date
import math
import subprocess

try:
    import openpyxl
    from openpyxl.styles import PatternFill, Font, Alignment, Border, Side
except ImportError:
    print("ERRO: 'openpyxl' não instalado. Instale com: pip install openpyxl")
    openpyxl = None

COR_ESCURA = "#326b9b"
COR_MEDIA_1 = "#74a4cc"
COR_MEDIA_2 = "#74acd4"
COR_CLARA = "#a7d2eb"
COR_FUNDO = "#f4f8fb" 
COR_SOMBRA = "#1A326b9b"

DOC_LABELS = {
    "certificado_digital": "Certificado Digital",
    "alvara_bombeiro": "Alvará Bombeiros",
    "alvara_localizacao": "Licença Localização",
    "alvara_sanitario": "Alvará Sanitário",
    "tll": "TLL",
    "tlp": "TLP",
    "tff": "TFF",
    "compete": "COMPETE",
    "termo_st": "Termo ST",
    "invest": "INVEST"
}

def export_companies_to_excel(companies_list, filename):
    if not openpyxl:
        return False, "Erro: Biblioteca 'openpyxl' não instalada."

    try:
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "Controle de Legalização"

        headers = ["CNPJ", "Razão Social", "E-mail Cliente"] + list(DOC_LABELS.values())
        ws.append(headers)

        header_font = Font(bold=True, color="FFFFFF")
        header_fill = PatternFill(start_color="333333", end_color="333333", fill_type="solid")
        
        red_fill = PatternFill(start_color="FF9999", end_color="FF9999", fill_type="solid")
        yellow_fill = PatternFill(start_color="FFFF99", end_color="FFFF99", fill_type="solid")
        
        for cell in ws[1]:
            cell.font = header_font
            cell.fill = header_fill
            cell.alignment = Alignment(horizontal="center")

        today = date.today()

        for comp in companies_list:
            row_data = [comp.get('cnpj', ''), comp.get('razao_social', ''), comp.get('email_cliente', '')]
            
            cells_to_color = []
            
            current_col_idx = 4

            for key in DOC_LABELS.keys():
                date_str = comp.get(f"{key}_date")
                status = comp.get(f"{key}_status")
                
                cell_value = ""
                fill_to_apply = None

                if status == "Dispensado":
                    cell_value = "DISPENSADO"
                elif date_str:
                    try:
                        dt = datetime.strptime(date_str, "%Y-%m-%d").date()
                        cell_value = dt.strftime("%d/%m/%Y")
                        
                        days_diff = (dt - today).days
                        
                        if days_diff <= 30:
                            fill_to_apply = red_fill  
                        elif days_diff <= 60:
                            fill_to_apply = yellow_fill 
                    except:
                        cell_value = date_str
                else:
                    cell_value = "-"

                row_data.append(cell_value)
                
                if fill_to_apply:
                    cells_to_color.append((current_col_idx, fill_to_apply))
                
                current_col_idx += 1

            ws.append(row_data)

            current_row_idx = ws.max_row
            for col_idx, fill in cells_to_color:
                cell = ws.cell(row=current_row_idx, column=col_idx)
                cell.fill = fill

        for col in ws.columns:
            max_length = 0
            column = col[0].column_letter
            for cell in col:
                try:
                    if len(str(cell.value)) > max_length:
                        max_length = len(str(cell.value))
                except: pass
            adjusted_width = (max_length + 2)
            ws.column_dimensions[column].width = adjusted_width

        wb.save(filename)
        return True, "Relatório exportado com sucesso (Cores aplicadas)!"

    except Exception as e:
        return False, f"Erro ao exportar: {str(e)}"

try:
    from src.utils.legal_database import (
        init_legal_db, add_company, get_all_companies, 
        update_doc_status, update_doc_date, delete_company, update_company
    )
except ImportError:
    def init_legal_db(): pass
    def add_company(d): return True, "Simulação: Salvo"
    def get_all_companies(): return [] 
    def update_doc_status(a,b,c): pass
    def update_doc_date(a,b,c): pass
    def delete_company(a): pass
    def update_company(a,b,c,d): pass 


class SmartDocField(ft.Container):
    def __init__(self, page, doc_key, doc_label):
        super().__init__()
        self.page_ref = page 
        self.doc_key = doc_key
        self.doc_label = doc_label
        self.value = None 

        self.date_picker = ft.DatePicker(
            on_change=self.on_date_change,
            cancel_text="Cancelar",
            confirm_text="Confirmar",
            help_text=f"Vencimento: {doc_label}"
        )
        
        self.txt_display = ft.TextField(
            label=doc_label,
            read_only=True,
            expand=True,          
            height=45,            
            text_size=13,
            content_padding=15,
            bgcolor=ft.Colors.WHITE,
            border_color=COR_CLARA,
            border_radius=8,
            cursor_color=COR_ESCURA,
            focused_border_color=COR_ESCURA
        )

        self.btn_calendar = ft.IconButton(
            icon=ft.Icons.CALENDAR_MONTH, tooltip="Selecionar Data",
            icon_color=COR_ESCURA, icon_size=20, on_click=self.open_calendar
        )
        self.btn_dispensar = ft.IconButton(
            icon=ft.Icons.BLOCK, tooltip="Marcar como Dispensado",
            icon_color=ft.Colors.RED_400, icon_size=20, on_click=self.mark_dispensado
        )
        self.btn_clear = ft.IconButton(
            icon=ft.Icons.CLEAR, tooltip="Limpar",
            icon_color=ft.Colors.GREY_400, icon_size=18, on_click=self.clear_field
        )

        self.content = ft.Column([
            ft.Row([
                self.txt_display,
                ft.Row([self.btn_calendar, self.btn_dispensar, self.btn_clear], spacing=0) 
            ], spacing=5, vertical_alignment=ft.CrossAxisAlignment.CENTER)
        ], spacing=2)
        
        self.bgcolor = ft.Colors.TRANSPARENT
        self.padding = 0

    def open_calendar(self, e):
        self.page_ref.open(self.date_picker)

    def on_date_change(self, e):
        if self.date_picker.value:
            self.value = self.date_picker.value.strftime("%Y-%m-%d")
            self.txt_display.value = self.date_picker.value.strftime("%d/%m/%Y")
            self.txt_display.update()

    def mark_dispensado(self, e):
        self.value = "Dispensado"
        self.txt_display.value = "DISPENSADO"
        self.txt_display.update()

    def clear_field(self, e):
        self.value = None
        self.txt_display.value = ""
        self.txt_display.update()


class LegalizacaoView(ft.Column):
    def __init__(self, page):
        super().__init__()
        self.page = page
        self.expand = True
        self.spacing = 0
        
        try:
            init_legal_db()
        except Exception as e:
            print(f"Erro ao iniciar banco legal: {e}")

        self.file_picker = ft.FilePicker(on_result=self.on_file_picked)
        self.save_file_picker = ft.FilePicker(on_result=self.on_save_file_result)

        self.doc_controls = {} 
        self.all_companies_cache = [] 
        self.current_filtered_data = [] 
        self.current_filter = "all" 
        
        self.current_page = 1
        self.items_per_page = 25 
        self.total_pages = 1
        
        self.lbl_page = ft.Text("Página 1 de 1", weight="bold", color=COR_ESCURA)
        self.btn_prev = ft.IconButton(icon=ft.Icons.CHEVRON_LEFT, icon_color=COR_ESCURA, on_click=lambda e: self.change_page(-1), disabled=True)
        self.btn_next = ft.IconButton(icon=ft.Icons.CHEVRON_RIGHT, icon_color=COR_ESCURA, on_click=lambda e: self.change_page(1), disabled=True)

        self.pagination_controls = ft.Container(
            content=ft.Row([self.btn_prev, self.lbl_page, self.btn_next], alignment=ft.MainAxisAlignment.CENTER),
            padding=5, bgcolor=ft.Colors.WHITE, border_radius=8,
            border=ft.border.all(1, ft.Colors.GREY_200)
        )

        self.search_field = ft.TextField(
            label="Pesquisar Empresa ou CNPJ...",
            prefix_icon=ft.Icons.SEARCH,
            height=45, text_size=14, content_padding=15,
            border_radius=8, border_color=COR_CLARA,
            focused_border_color=COR_ESCURA, cursor_color=COR_ESCURA,
            expand=True, on_change=self.filter_table
        )

        self.filter_doc_dropdown = ft.Dropdown(
            label="Filtrar por Documento...",
            options=[ft.dropdown.Option("todos", "Qualquer Documento")] + 
                    [ft.dropdown.Option(k, v) for k, v in DOC_LABELS.items()],
            value="todos", on_change=self.filter_table, width=220,
            content_padding=15, text_size=13, border_radius=8,
            border_color=COR_CLARA, focused_border_color=COR_ESCURA
        )

        self.kpi_total = self.build_kpi_card("all", "Total Empresas", "0", ft.Icons.BUSINESS, COR_ESCURA)
        self.kpi_critical = self.build_kpi_card("critical", "Docs Vencidos", "0", ft.Icons.WARNING, ft.Colors.RED)
        self.kpi_warning = self.build_kpi_card("warning", "Vencem em 30 dias", "0", ft.Icons.ACCESS_ALARM, ft.Colors.ORANGE)
        self.update_kpi_ui(should_update=False)

        self.data_table = ft.DataTable(
            sort_column_index=0, sort_ascending=True,
            columns=[
                ft.DataColumn(ft.Text("Empresa", weight="bold", color=COR_ESCURA), on_sort=self.sort_data),
            ] + [
                ft.DataColumn(ft.Text(label, size=11, weight="bold", color=COR_ESCURA), on_sort=self.sort_data) 
                for label in DOC_LABELS.values()
            ] + [
                ft.DataColumn(ft.Text("Ações", weight="bold", color=COR_ESCURA))
            ],
            rows=[],
            border=ft.border.all(1, ft.Colors.TRANSPARENT),
            vertical_lines=ft.border.BorderSide(1, ft.Colors.TRANSPARENT),
            horizontal_lines=ft.border.BorderSide(1, ft.Colors.GREY_100),
            heading_row_color=COR_CLARA,
            heading_row_height=50,
            column_spacing=25,
            data_row_min_height=65, 
            data_row_max_height=65,
        )

        self.tabs = ft.Tabs(
            selected_index=0,
            animation_duration=300,
            indicator_color=COR_ESCURA,
            label_color=COR_ESCURA,
            unselected_label_color=ft.Colors.GREY_500,
            tabs=[
                ft.Tab(text="Painel de Controle", icon=ft.Icons.DASHBOARD_CUSTOMIZE),
                ft.Tab(text="Novo Cadastro", icon=ft.Icons.ADD_BUSINESS),
            ],
            expand=False,
            on_change=self.on_tab_change
        )

        self.content_area = ft.Container(expand=True, padding=20, bgcolor=COR_FUNDO)

        self.controls = [
            ft.Container(
                padding=ft.padding.only(left=30, top=20, right=30), 
                content=ft.Column([
                    ft.Row([
                        ft.Icon(ft.Icons.ASSIGNMENT_IND, size=32, color=COR_ESCURA),
                        ft.Text("Gestão de Legalização e Alvarás", size=28, weight="w900", color=COR_ESCURA)
                    ], spacing=10),
                    self.get_accent_line()
                ], spacing=0)
            ),
            ft.Container(
                content=self.tabs,
                padding=ft.padding.symmetric(horizontal=30),
                border=ft.border.only(bottom=ft.border.BorderSide(1, ft.Colors.GREY_300))
            ),
            self.content_area,
            self.file_picker,
            self.save_file_picker 
        ]

    def get_accent_line(self):
        return ft.Container(
            height=4, width=60, border_radius=2,
            gradient=ft.LinearGradient(colors=[COR_MEDIA_2, COR_CLARA]),
            margin=ft.margin.only(top=5, bottom=10)
        )

    def get_btn_style(self, is_primary=True):
        bg = COR_ESCURA if is_primary else ft.Colors.WHITE
        fg = ft.Colors.WHITE if is_primary else COR_ESCURA
        border = ft.border.BorderSide(1, COR_ESCURA) if not is_primary else None
        return ft.ButtonStyle(
            bgcolor=bg, color=fg, shape=ft.RoundedRectangleBorder(radius=8),
            elevation=3 if is_primary else 0, side=border,
            padding=ft.padding.symmetric(horizontal=20, vertical=15)
        )

    def did_mount(self):
        self.refresh_data()

    def on_tab_change(self, e):
        self.render_view()

    def render_view(self):
        if self.tabs.selected_index == 0:
            self.content_area.content = self.build_dashboard_tab()
        else:
            self.content_area.content = self.build_register_form()
        self.content_area.update()

    def on_file_picked(self, e: ft.FilePickerResultEvent):
        if e.files and len(e.files) > 0:
            file_path = e.files[0].path
            self.page.open(ft.SnackBar(ft.Text("Lendo planilha... aguarde."), bgcolor=COR_ESCURA))
            self.page.update()

            try:
                from src.utils.legal_database import import_companies_from_excel_fixed_cols
                success, msg, errors = import_companies_from_excel_fixed_cols(file_path)
                
                bg = ft.Colors.GREEN if success else ft.Colors.RED
                self.page.open(ft.SnackBar(ft.Text(msg), bgcolor=bg))
                
                if errors: print("Erros durante importação:", errors)
                self.refresh_data()
                
            except ImportError:
                self.page.open(ft.SnackBar(ft.Text("Erro: Função de importação não encontrada no banco."), bgcolor=ft.Colors.RED))
            except Exception as ex:
                self.page.open(ft.SnackBar(ft.Text(f"Erro crítico: {ex}"), bgcolor=ft.Colors.RED))

    def on_save_file_result(self, e: ft.FilePickerResultEvent):
        if e.path:
            file_path = e.path if e.path.endswith(".xlsx") else e.path + ".xlsx"
            self.page.open(ft.SnackBar(ft.Text("Gerando planilha..."), bgcolor=COR_ESCURA))
            self.page.update()
            
            try:
                success, msg = export_companies_to_excel(self.current_filtered_data, file_path)
                bg = ft.Colors.GREEN if success else ft.Colors.RED
                self.page.open(ft.SnackBar(ft.Text(msg), bgcolor=bg))
            except Exception as ex:
                self.page.open(ft.SnackBar(ft.Text(f"Erro Crítico: {ex}"), bgcolor=ft.Colors.RED))

    def change_page(self, delta):
        new_page = self.current_page + delta
        if 1 <= new_page <= self.total_pages:
            self.current_page = new_page
            self.filter_table(None, reset_page=False)

    def sort_data(self, e: ft.DataColumnSortEvent):
        self.data_table.sort_ascending = e.ascending
        self.data_table.sort_column_index = e.column_index
        column_index = e.column_index
        ascending = e.ascending

        def get_sort_key(comp):
            if column_index == 0: return comp['razao_social'].lower()
            try:
                doc_key = list(DOC_LABELS.keys())[column_index - 1]
                date_val = comp.get(f"{doc_key}_date")
                status_val = comp.get(f"{doc_key}_status")

                if status_val == "Dispensado": return "9999-12-31" 
                if not date_val: return "9999-12-30" 
                return date_val 
            except IndexError: return ""

        self.all_companies_cache.sort(key=get_sort_key, reverse=not ascending)
        self.filter_table(None, reset_page=False)

    def build_kpi_card(self, filter_id, title, value, icon, color):
        return ft.Container(
            data=filter_id, on_click=self.on_kpi_click, 
            width=230, padding=20,
            bgcolor=ft.Colors.WHITE, border_radius=15,
            border=ft.border.all(1, ft.Colors.GREY_200),
            shadow=ft.BoxShadow(spread_radius=1, blur_radius=10, color=COR_SOMBRA),
            content=ft.Row([
                ft.Icon(icon, color=color, size=35),
                ft.Column([
                    ft.Text(title, size=13, color=ft.Colors.GREY_600, weight="bold"),
                    ft.Text(value, size=24, weight="w900", color=COR_ESCURA)
                ], spacing=2)
            ], alignment=ft.MainAxisAlignment.START)
        )

    def on_kpi_click(self, e):
        self.current_filter = e.control.data
        self.update_kpi_ui(should_update=True)
        self.filter_table(None)

    def update_kpi_ui(self, should_update=True):
        self.kpi_total.border = ft.border.all(2, COR_ESCURA) if self.current_filter == "all" else ft.border.all(1, ft.Colors.GREY_200)
        self.kpi_critical.border = ft.border.all(2, ft.Colors.RED) if self.current_filter == "critical" else ft.border.all(1, ft.Colors.GREY_200)
        self.kpi_warning.border = ft.border.all(2, ft.Colors.ORANGE) if self.current_filter == "warning" else ft.border.all(1, ft.Colors.GREY_200)
        
        if should_update:
            self.kpi_total.update()
            self.kpi_critical.update()
            self.kpi_warning.update()

    def build_dashboard_tab(self):
        return ft.Column([
            ft.Row([
                self.kpi_total, self.kpi_critical, self.kpi_warning,
                ft.Text("← Clique nos cards para filtrar!", size=12, color=ft.Colors.GREY_500, italic=True)
            ], wrap=True, spacing=20, vertical_alignment=ft.CrossAxisAlignment.CENTER),
            
            ft.Divider(height=20, color=ft.Colors.TRANSPARENT),

            ft.Row([
                self.search_field,
                self.filter_doc_dropdown, 
                ft.ElevatedButton("Exportar", icon=ft.Icons.DOWNLOAD, style=self.get_btn_style(), height=45,
                    on_click=lambda _: self.save_file_picker.save_file(dialog_title="Salvar Planilha", file_name="legalizacao.xlsx")
                ),
                ft.ElevatedButton("Importar", icon=ft.Icons.UPLOAD_FILE, style=self.get_btn_style(is_primary=False), height=45,
                    on_click=lambda _: self.file_picker.pick_files(allowed_extensions=["xlsx", "xls"])
                ),
                ft.IconButton(ft.Icons.REFRESH, on_click=lambda e: self.refresh_data(), tooltip="Recarregar Tela", icon_color=COR_MEDIA_1)
            ]),

            ft.Container(height=10),

            ft.Container(
                content=ft.Row(
                    [ft.Column([self.data_table], scroll=ft.ScrollMode.ALWAYS)], 
                    scroll=ft.ScrollMode.ALWAYS, vertical_alignment=ft.CrossAxisAlignment.START
                ), 
                border=ft.border.all(1, ft.Colors.GREY_200), border_radius=15,
                bgcolor=ft.Colors.WHITE, expand=True, padding=0,
                shadow=ft.BoxShadow(spread_radius=1, blur_radius=10, color=COR_SOMBRA)
            ),
            self.pagination_controls
        ], expand=True)

    def build_register_form(self):
        self.doc_controls = {}
        
        self.txt_cnpj = ft.TextField(label="CNPJ", col={"md": 4}, border_radius=8, border_color=COR_CLARA, focused_border_color=COR_ESCURA, cursor_color=COR_ESCURA)
        self.txt_razao = ft.TextField(label="Razão Social", col={"md": 8}, border_radius=8, border_color=COR_CLARA, focused_border_color=COR_ESCURA, cursor_color=COR_ESCURA)
        
        self.txt_email = ft.TextField(label="E-mail do Cliente", col={"md": 12}, border_radius=8, border_color=COR_CLARA, focused_border_color=COR_ESCURA, cursor_color=COR_ESCURA)
        
        company_card = ft.Card(
            elevation=10, surface_tint_color=ft.Colors.TRANSPARENT,
            content=ft.Container(
                padding=25, bgcolor=ft.Colors.WHITE, border_radius=15, border=ft.border.all(1, ft.Colors.GREY_200),
                content=ft.Column([
                    ft.Row([ft.Icon(ft.Icons.BUSINESS, color=COR_ESCURA), ft.Text("Dados da Empresa", size=18, weight="bold", color=COR_ESCURA)]),
                    ft.Divider(color=ft.Colors.GREY_200),
                    ft.ResponsiveRow([self.txt_cnpj, self.txt_razao, self.txt_email], vertical_alignment=ft.CrossAxisAlignment.END)
                ])
            )
        )

        docs_responsive = ft.ResponsiveRow(spacing=20, run_spacing=20)
        for key, label in DOC_LABELS.items():
            field = SmartDocField(self.page, key, label)
            field.col = {"xs": 12, "lg": 6, "xl": 4}
            self.doc_controls[key] = field
            docs_responsive.controls.append(field)

        docs_card = ft.Card(
            elevation=10, surface_tint_color=ft.Colors.TRANSPARENT,
            content=ft.Container(
                padding=25, bgcolor=ft.Colors.WHITE, border_radius=15, border=ft.border.all(1, ft.Colors.GREY_200),
                content=ft.Column([
                    ft.Row([ft.Icon(ft.Icons.DATE_RANGE, color=COR_ESCURA), ft.Text("Gestão de Vencimentos", size=18, weight="bold", color=COR_ESCURA)]),
                    ft.Text("Defina as datas ou dispense documentos que não se aplicam.", size=13, color=ft.Colors.GREY_600),
                    ft.Divider(color=ft.Colors.GREY_200),
                    docs_responsive
                ])
            )
        )

        return ft.Container(
            padding=10,
            content=ft.Column([
                company_card, docs_card,
                ft.Row([
                    ft.ElevatedButton("Salvar Cadastro", icon=ft.Icons.SAVE, on_click=self.save_company, style=self.get_btn_style(), height=50, width=250)
                ], alignment=ft.MainAxisAlignment.END)
            ], scroll=ft.ScrollMode.AUTO)
        )

    def refresh_data(self):
        try:
            self.all_companies_cache = get_all_companies()
            self.filter_table(None) 
        except Exception as ex:
            print(f"Erro ao buscar: {ex}")
            self.page.open(ft.SnackBar(ft.Text(f"Erro ao carregar dados: {ex}"), bgcolor=ft.Colors.RED))

    def filter_table(self, e, reset_page=True):
        if reset_page: self.current_page = 1
        search_term = self.search_field.value.lower() if self.search_field.value else ""
        doc_filter = self.filter_doc_dropdown.value
        filtered_data = []
        
        count_total, count_critical, count_warning = 0, 0, 0
        today = date.today()

        for comp in self.all_companies_cache:
            if search_term and search_term not in comp['razao_social'].lower() and search_term not in comp['cnpj']:
                continue

            has_critical, has_warning = False, False
            docs_to_evaluate = [doc_filter] if doc_filter != "todos" and doc_filter is not None else DOC_LABELS.keys()

            for doc_key in docs_to_evaluate:
                d_str = comp.get(f"{doc_key}_date")
                status = comp.get(f"{doc_key}_status")
                if status != "Dispensado" and d_str:
                    try:
                        dt_venc = datetime.strptime(d_str, "%Y-%m-%d").date()
                        days = (dt_venc - today).days
                        if days < 0: has_critical = True
                        elif 0 <= days <= 30: has_warning = True
                    except: pass

            count_total += 1
            if has_critical: count_critical += 1
            if has_warning: count_warning += 1

            if self.current_filter == "critical" and not has_critical: continue
            if self.current_filter == "warning" and not has_warning: continue
            filtered_data.append(comp)

        self.current_filtered_data = filtered_data
        self.kpi_total.content.controls[1].controls[1].value = str(count_total)
        self.kpi_critical.content.controls[1].controls[1].value = str(count_critical)
        self.kpi_warning.content.controls[1].controls[1].value = str(count_warning)
        
        self.total_pages = math.ceil(len(filtered_data) / self.items_per_page)
        if self.total_pages == 0: self.total_pages = 1
        if self.current_page > self.total_pages: self.current_page = self.total_pages

        start_idx = (self.current_page - 1) * self.items_per_page
        end_idx = start_idx + self.items_per_page
        
        self.lbl_page.value = f"Página {self.current_page} de {self.total_pages}"
        self.btn_prev.disabled = self.current_page == 1
        self.btn_next.disabled = self.current_page == self.total_pages

        self.populate_table_rows(filtered_data[start_idx:end_idx])
        self.update()

    def populate_table_rows(self, companies):
        self.data_table.rows = []
        for comp in companies:
            cells = [
                ft.DataCell(ft.Container(
                    content=ft.Column([
                        ft.Text(comp['razao_social'][:28], weight="w800", size=13, color=COR_ESCURA, overflow=ft.TextOverflow.ELLIPSIS),
                        ft.Text(comp['cnpj'], size=11, color=ft.Colors.GREY_600),
                        ft.Text(comp.get('email_cliente', ''), size=10, color=ft.Colors.GREY_400, italic=True) 
                    ], spacing=2, alignment=ft.MainAxisAlignment.CENTER, horizontal_alignment=ft.CrossAxisAlignment.START),
                    width=200, height=65, alignment=ft.alignment.center_left 
                ))
            ]

            for doc_key in DOC_LABELS.keys():
                cells.append(self.create_status_cell(comp, doc_key))

            actions_cell = ft.DataCell(
                ft.Row([
                    ft.IconButton(icon=ft.Icons.EDIT, icon_color=COR_ESCURA, tooltip="Editar Empresa", on_click=lambda e, c=comp: self.open_edit_dialog(c)),
                    ft.IconButton(icon=ft.Icons.DELETE, icon_color=ft.Colors.RED_400, tooltip="Excluir Empresa", on_click=lambda e, c=comp: self.open_delete_dialog(c)),
                ], spacing=0)
            )
            cells.append(actions_cell)
            self.data_table.rows.append(ft.DataRow(cells=cells))

    def open_edit_dialog(self, comp):
        edit_cnpj = ft.TextField(label="CNPJ", value=comp['cnpj'], border_radius=8, border_color=COR_CLARA, focused_border_color=COR_ESCURA)
        edit_razao = ft.TextField(label="Razão Social", value=comp['razao_social'], border_radius=8, border_color=COR_CLARA, focused_border_color=COR_ESCURA)
        
        edit_email = ft.TextField(label="E-mail do Cliente", value=comp.get('email_cliente', ''), border_radius=8, border_color=COR_CLARA, focused_border_color=COR_ESCURA)

        def save_edit(e):
            if not edit_cnpj.value or not edit_razao.value:
                self.page.open(ft.SnackBar(ft.Text("Preencha CNPJ e Razão Social!"), bgcolor=ft.Colors.RED))
                return
            try:
                from src.utils.legal_database import update_company
                update_company(comp['id'], edit_cnpj.value, edit_razao.value, edit_email.value)
                self.page.close(dlg)
                self.refresh_data()
                self.page.open(ft.SnackBar(ft.Text("Empresa atualizada!"), bgcolor=ft.Colors.GREEN))
            except Exception as ex:
                self.page.open(ft.SnackBar(ft.Text(f"Erro ao atualizar: {ex}"), bgcolor=ft.Colors.RED))
                self.page.close(dlg)

        dlg = ft.AlertDialog(
            shape=ft.RoundedRectangleBorder(radius=15), bgcolor=ft.Colors.WHITE,
            title=ft.Text("Editar Cadastro", color=COR_ESCURA, weight="bold"),
            content=ft.Column([edit_cnpj, edit_razao, edit_email], tight=True, spacing=15),
            actions=[
                ft.TextButton("Cancelar", on_click=lambda e: self.page.close(dlg), style=ft.ButtonStyle(color=ft.Colors.GREY_700)),
                ft.ElevatedButton("Salvar", on_click=save_edit, style=self.get_btn_style()),
            ]
        )
        self.page.open(dlg)

    def open_delete_dialog(self, comp):
        def confirm_delete(e):
            try:
                from src.utils.legal_database import delete_company
                delete_company(comp['id'])
                self.page.close(dlg)
                self.refresh_data()
                self.page.open(ft.SnackBar(ft.Text("Empresa excluída!"), bgcolor=ft.Colors.GREEN))
            except Exception as ex:
                self.page.open(ft.SnackBar(ft.Text("Erro ao excluir"), bgcolor=ft.Colors.RED))
                self.page.close(dlg)

        dlg = ft.AlertDialog(
            shape=ft.RoundedRectangleBorder(radius=15), bgcolor=ft.Colors.WHITE,
            title=ft.Text("Excluir Empresa", color=ft.Colors.RED, weight="bold"),
            content=ft.Text(f"Deseja realmente excluir a empresa '{comp['razao_social']}'?\nEsta ação não pode ser desfeita."),
            actions=[
                ft.TextButton("Cancelar", on_click=lambda e: self.page.close(dlg), style=ft.ButtonStyle(color=ft.Colors.GREY_700)),
                ft.ElevatedButton("Excluir", on_click=confirm_delete, style=ft.ButtonStyle(bgcolor=ft.Colors.RED, color=ft.Colors.WHITE, shape=ft.RoundedRectangleBorder(radius=8))),
            ]
        )
        self.page.open(dlg)

    def create_status_cell(self, comp_data, doc_key):
        date_str = comp_data.get(f"{doc_key}_date")
        status = comp_data.get(f"{doc_key}_status")
        comp_id = comp_data['id']

        bg_color = ft.Colors.TRANSPARENT
        text_color = ft.Colors.BLACK
        display_text = "-"
        icon = None
        tooltip_txt = ""

        if status == "Dispensado":
            bg_color = ft.Colors.GREY_100
            text_color = ft.Colors.GREY_500
            display_text = "DISPENSADO"
            icon = ft.Icons.BLOCK
            
        elif status == "Solicitado":
            bg_color = ft.Colors.BLUE_50
            text_color = COR_ESCURA
            icon = ft.Icons.HOURGLASS_TOP
            if date_str:
                try:
                    dt = datetime.strptime(date_str, "%Y-%m-%d")
                    display_text = f"SOLICITADO\n{dt.strftime('%d/%m')}"
                    tooltip_txt = f"Solicitado. Vencimento era: {dt.strftime('%d/%m/%Y')}"
                except: display_text = "SOLICITADO"
            else:
                display_text = "SOLICITADO"
                
        elif date_str:
            try:
                dt_venc = datetime.strptime(date_str, "%Y-%m-%d").date()
                today = date.today()
                days_diff = (dt_venc - today).days
                display_text = dt_venc.strftime("%d/%m/%Y")
                tooltip_txt = f"Vence dia {display_text}"

                if days_diff < 0:
                    bg_color = ft.Colors.RED_50
                    text_color = ft.Colors.RED_900
                    icon = ft.Icons.WARNING_ROUNDED
                    display_text = f"{display_text}\n(Vencido)"
                elif days_diff <= 30:
                    bg_color = ft.Colors.ORANGE_50
                    text_color = ft.Colors.ORANGE_900
                    icon = ft.Icons.PRIORITY_HIGH_ROUNDED
                elif days_diff <= 60:
                    bg_color = ft.Colors.YELLOW_50
                    text_color = ft.Colors.AMBER_900
                    icon = ft.Icons.INFO_OUTLINE
                else:
                    bg_color = ft.Colors.GREEN_50
                    text_color = ft.Colors.GREEN_800
                    icon = ft.Icons.CHECK_CIRCLE_OUTLINE
            except:
                display_text = "Erro Data"

        content = ft.Container(
            content=ft.Row([
                ft.Icon(icon, size=14, color=text_color) if icon else ft.Container(),
                ft.Text(display_text, size=11, color=text_color, text_align=ft.TextAlign.CENTER, weight="bold")
            ], alignment=ft.MainAxisAlignment.CENTER, vertical_alignment=ft.CrossAxisAlignment.CENTER, spacing=4), 
            padding=5, border_radius=8, bgcolor=bg_color,
            width=120, height=45, alignment=ft.alignment.center, 
            tooltip=tooltip_txt,
            on_click=lambda e: self.open_action_dialog(comp_id, doc_key, display_text)
        )
        return ft.DataCell(content)

    def open_action_dialog(self, comp_id, doc_key, current_text):
        import urllib.parse
        
        comp = next((c for c in self.all_companies_cache if c['id'] == comp_id), None)
        razao_social = comp['razao_social'] if comp else "Empresa"
        date_str = comp.get(f"{doc_key}_date") if comp else None
        
        email_destino = comp.get('email_cliente', '') if comp else ""

        data_formatada = "[DATA]"
        if date_str:
            try:
                dt = datetime.strptime(date_str, "%Y-%m-%d")
                data_formatada = dt.strftime("%d/%m/%Y")
            except: data_formatada = date_str

        def disparar_email(e):
            caminhos_possiveis = [
                r"C:\Program Files\Mozilla Thunderbird\thunderbird.exe",
                r"C:\Program Files (x86)\Mozilla Thunderbird\thunderbird.exe",
                os.path.expanduser(r"~\AppData\Local\Programs\Mozilla Thunderbird\thunderbird.exe")
            ]
            tb_path = next((c for c in caminhos_possiveis if os.path.exists(c)), None)
            
            if not tb_path:
                self.page.open(ft.SnackBar(ft.Text("Erro: Thunderbird não encontrado no sistema."), bgcolor=ft.Colors.RED))
                self.page.close(dlg)
                return
            
            nome_doc = DOC_LABELS[doc_key]
            assunto = f"{nome_doc.upper()} - {razao_social}"
            texto_orientacao = "renovação do certificado digital e-CNPJ A1, na empresa Digital Norte Sul." if doc_key == "certificado_digital" else f"renovação do {nome_doc}, para mantermos a regularidade da empresa."
            corpo = (
                "Boa tarde!\nTudo bem?\n\n"
                f"Informamos que o {nome_doc.lower()} da empresa {razao_social.upper()} vencerá no próximo dia {data_formatada}.\n\n"
                f"Estamos orientando aos clientes a fazer {texto_orientacao}\n\n"
                "Por gentileza, entrar em contato com Franciele no telefone (27) 3264-1715 ou (27) 9 9890-7619, e agendar a renovação conforme disponibilidade.\n\n"
                "Após agendamento nos comunique o dia e horário escolhido, pois disponibilizaremos os documentos necessários da empresa para a validação.\n\n"
                "Atenciosamente,"
            )
            
            compose_args = f"mailto:{email_destino}?subject={urllib.parse.quote(assunto)}&body={urllib.parse.quote(corpo)}"
            try:
                subprocess.Popen([tb_path, "-compose", compose_args])
                self.page.close(dlg)
            except Exception as ex:
                self.page.open(ft.SnackBar(ft.Text(f"Erro ao abrir e-mail: {ex}"), bgcolor=ft.Colors.RED))
                self.page.close(dlg)

        def action_click(action):
            try:
                update_doc_status(comp_id, doc_key, action)
                self.page.close(dlg)
                self.refresh_data() 
            except Exception as e:
                self.page.open(ft.SnackBar(ft.Text("Erro ao atualizar status"), bgcolor=ft.Colors.RED))

        def on_date_picked(e):
            if e.control.value:
                new_date = e.control.value.strftime("%Y-%m-%d")
                try:
                    update_doc_date(comp_id, doc_key, new_date)
                    self.page.close(dlg)
                    self.refresh_data()
                    self.page.open(ft.SnackBar(ft.Text("Data atualizada com sucesso!"), bgcolor=ft.Colors.GREEN))
                except Exception:
                    self.page.open(ft.SnackBar(ft.Text("Erro ao salvar a data."), bgcolor=ft.Colors.RED))

        def open_picker(e):
            picker = ft.DatePicker(on_change=on_date_picked, cancel_text="Cancelar", confirm_text="Confirmar", help_text="Nova data")
            self.page.open(picker)

        dlg = ft.AlertDialog(
            shape=ft.RoundedRectangleBorder(radius=15), bgcolor=ft.Colors.WHITE,
            title=ft.Text(f"Gerenciar: {DOC_LABELS[doc_key]}", color=COR_ESCURA, weight="bold"),
            content=ft.Column([
                ft.Text("Situação Atual:", weight="bold", color=ft.Colors.GREY_700),
                ft.Text(current_text, size=16, color=COR_ESCURA),
                ft.Divider(color=ft.Colors.GREY_200),
                ft.Text("Selecione uma ação:", color=ft.Colors.GREY_700)
            ], height=120, tight=True),
            actions=[
                ft.ElevatedButton("E-mail", icon=ft.Icons.EMAIL, on_click=disparar_email, bgcolor=ft.Colors.DEEP_PURPLE_500, color="white"),
                ft.ElevatedButton("Nova Data", icon=ft.Icons.CALENDAR_MONTH, on_click=open_picker, bgcolor=ft.Colors.TEAL_600, color="white"),
                ft.ElevatedButton("Renovar", icon=ft.Icons.UPDATE, on_click=lambda e: action_click("solicitado"), style=self.get_btn_style()),
                ft.ElevatedButton("Dispensar", icon=ft.Icons.BLOCK, on_click=lambda e: action_click("dispensado"), bgcolor=ft.Colors.GREY_300, color="black"),
                ft.TextButton("Fechar", on_click=lambda e: self.page.close(dlg), style=ft.ButtonStyle(color=ft.Colors.GREY_700)),
            ],
            actions_alignment=ft.MainAxisAlignment.CENTER
        )
        self.page.open(dlg)

    def save_company(self, e):
        data = {
            "cnpj": self.txt_cnpj.value, 
            "razao_social": self.txt_razao.value,
            "email_cliente": self.txt_email.value
        }
        
        if not data["cnpj"] or not data["razao_social"]:
            self.page.open(ft.SnackBar(ft.Text("Preencha CNPJ e Razão Social!"), bgcolor=ft.Colors.RED))
            return

        for key, field in self.doc_controls.items():
            if field.value: 
                if field.value == "Dispensado":
                    data[f"{key}_status"] = "Dispensado"
                    data[f"{key}_date"] = None 
                else:
                    data[f"{key}_date"] = field.value
        
        success, msg = add_company(data)
        color = ft.Colors.GREEN if success else ft.Colors.RED
        self.page.open(ft.SnackBar(ft.Text(msg), bgcolor=color))
        
        if success:
            self.txt_cnpj.value = ""
            self.txt_razao.value = ""
            self.txt_email.value = "" 
            for field in self.doc_controls.values():
                field.clear_field(None)
            self.tabs.selected_index = 0
            self.render_view()
            self.refresh_data()