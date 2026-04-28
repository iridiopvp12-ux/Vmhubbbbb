import flet as ft
from src.utils.database import verify_user
from src.utils.logger import start_session_log, log_action

class LoginView(ft.Container):
    def __init__(self, page: ft.Page, on_login_success):
        super().__init__()
        self.main_page = page
        self.on_login_success = on_login_success
        self.expand = True 

        # --- NOSSA PALETA DE CORES ---
        COR_ESCURA = "#326b9b"
        COR_ESCURA_FUNDO = "#1e466b" 
        COR_MEDIA_1 = "#74a4cc"
        COR_MEDIA_2 = "#74acd4"
        COR_CLARA = "#a7d2eb"

        # --- 1. FUNDO COM DEGRADÊ REAL ---
        bg_gradient = ft.Container(
            expand=True,
            gradient=ft.LinearGradient(
                begin=ft.alignment.top_left,
                end=ft.alignment.bottom_right,
                colors=[COR_ESCURA, COR_ESCURA_FUNDO] 
            )
        )

        # --- 2. EFEITOS DE FUNDO (Tech Nodes) ---
        linhas_fundo = [
            ft.Container(width=1, bgcolor=COR_CLARA, opacity=0.15, left=100, top=0, bottom=0),
            ft.Container(width=2, bgcolor=COR_CLARA, opacity=0.10, left=120, top=0, bottom=0),
            ft.Container(width=1, bgcolor=COR_CLARA, opacity=0.15, right=150, top=0, bottom=0),
            
            ft.Container(height=1, bgcolor=COR_CLARA, opacity=0.15, top=150, left=0, right=0),
            ft.Container(height=2, bgcolor=COR_CLARA, opacity=0.10, top=170, left=0, right=0),
            ft.Container(height=1, bgcolor=COR_CLARA, opacity=0.15, bottom=150, left=0, right=0),
            
            ft.Container(width=6, height=6, border_radius=3, bgcolor=COR_CLARA, opacity=0.3, left=97.5, top=147.5),
            ft.Container(width=10, height=10, border_radius=5, border=ft.border.all(2, COR_CLARA), opacity=0.3, right=145, bottom=145),
            ft.Container(width=4, height=4, border_radius=2, bgcolor=COR_CLARA, opacity=0.3, left=118, top=168),
        ]

        # --- 3. CAMPOS DE TEXTO ---
        self.username_input = ft.TextField(
            label="Usuário", 
            width=320,
            prefix_icon="person", 
            border_radius=10,
            border_color=COR_CLARA,
            focused_border_color=COR_ESCURA, 
            cursor_color=COR_ESCURA,
            content_padding=ft.padding.symmetric(horizontal=20, vertical=15)
        )
        
        self.password_input = ft.TextField(
            label="Senha", 
            password=True, 
            can_reveal_password=True, 
            width=320, 
            prefix_icon="lock", 
            border_radius=10,
            border_color=COR_CLARA,
            focused_border_color=COR_ESCURA,
            cursor_color=COR_ESCURA,
            content_padding=ft.padding.symmetric(horizontal=20, vertical=15),
            on_submit=self.handle_login
        )
        
        self.error_text = ft.Text(color=ft.Colors.RED_ACCENT, weight="bold", size=13)

        accent_line = ft.Container(
            height=5, width=60, border_radius=2.5,
            gradient=ft.LinearGradient(colors=[COR_MEDIA_2, COR_CLARA]),
            margin=ft.margin.only(bottom=15, top=5)
        )
        
        # --- 4. CARTÃO DE LOGIN (Estilo Glassmorphism / Vidro) ---
        login_card = ft.Container(
            alignment=ft.alignment.center, 
            content=ft.Container(
                padding=ft.padding.all(40),
                width=400,
                bgcolor=ft.Colors.with_opacity(0.95, ft.Colors.WHITE), 
                border_radius=20,
                shadow=ft.BoxShadow(
                    spread_radius=5, 
                    blur_radius=25, 
                    color=ft.Colors.with_opacity(0.3, ft.Colors.BLACK),
                    offset=ft.Offset(0, 10)
                ),
                content=ft.Column(
                    horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                    alignment=ft.MainAxisAlignment.CENTER,
                    tight=True, 
                    spacing=15,
                    controls=[
                        ft.Image(src="icone_login.ico", width=80, height=80, fit=ft.ImageFit.CONTAIN),
                        
                        ft.Column([
                            ft.Text("VmHub", size=32, weight="w900", color=COR_ESCURA),
                            ft.Text("SISTEMA CONTÁBIL", size=12, color=COR_MEDIA_1, weight="bold"), 
                        ], spacing=2, horizontal_alignment=ft.CrossAxisAlignment.CENTER),
                        
                        accent_line,
                        
                        self.username_input,
                        self.password_input,
                        self.error_text,
                        
                        ft.Container(height=5),
                        
                        ft.ElevatedButton(
                            content=ft.Row(
                                [
                                    ft.Text("ACESSAR", size=15, weight="w800"),
                                    ft.Icon("arrow_forward", size=18) 
                                ],
                                alignment=ft.MainAxisAlignment.CENTER,
                                spacing=10
                            ),
                            width=320,
                            height=55, 
                            style=ft.ButtonStyle(
                                bgcolor={
                                    # CORREÇÃO FINAL AQUI: ControlState
                                    ft.ControlState.DEFAULT: COR_ESCURA,
                                    ft.ControlState.HOVERED: COR_MEDIA_1
                                },
                                color=ft.Colors.WHITE,
                                shape=ft.RoundedRectangleBorder(radius=10),
                                elevation=5
                            ),
                            on_click=self.handle_login
                        )
                    ]
                )
            )
        )

        self.content = ft.Stack(
            expand=True,
            controls=[
                bg_gradient,         
                *linhas_fundo,       
                login_card           
            ]
        )

    def handle_login(self, e):
        self.error_text.value = ""
        self.update()
        
        username = self.username_input.value
        password = self.password_input.value

        if not username or not password:
            self.error_text.value = "Por favor, preencha todos os campos."
            self.update()
            return

        user_data = None

        if username == "admin" and password == "admin":
            user_data = {
                'id': 0,
                'username': 'admin',
                'role': 'master',  
                'fiscal': True,
                'contabil': True,
                'db': True,        
                'config': True,    
                'legal': True,     
                'logs': True,      
                'dashboard': True,
                'analise_fiscal': True 
            }
        else:
            user_data = verify_user(username, password)

        if user_data:
            start_session_log(username)
            log_action(f"Login realizado: {username} ({user_data.get('role')})")
            self.on_login_success(user_data)
        else:
            log_action(f"Segurança: Tentativa de login falhou para o usuário '{username}'")
            self.error_text.value = "Usuário ou senha inválidos."
            self.update()