import flet as ft

def main(page: ft.Page):
    
    page.title = "VmHub - Sistema Contabilidade"
    page.theme_mode = ft.ThemeMode.LIGHT
    
    page.window_width = 1200
    page.window_height = 800
    page.padding = 0 
    
    try:
        page.window_icon = "logo.png"
    except Exception:
        pass

    loading_view = ft.Container(
        content=ft.Column(
            [
                ft.ProgressRing(width=50, height=50, stroke_width=5),
                ft.Text("Iniciando o VmHub...", size=20, weight="bold")
            ],
            alignment=ft.MainAxisAlignment.CENTER,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        ),
        expand=True,
        alignment=ft.alignment.center 
    )
    page.add(loading_view)
    page.update()

    try:
        from src.utils.database import init_db 
        init_db() 
    except Exception as e:
        print(f"Erro ao iniciar banco: {e}")
        page.clean()
        page.add(ft.Text(f"Erro fatal ao conectar no banco de dados:\n{e}", color=ft.Colors.RED_600, weight="bold"))
        page.update()
        return

    def logout():
        from src.utils.logger import log_action
        from src.views.login_view import LoginView 
        
        try:
            log_action("Logout realizado.")
        except Exception:
            pass
            
        page.clean()
        page.session.clear() 
        page.add(LoginView(page, on_login_success))
        page.update()

    def on_login_success(user_data):
        from src.utils.logger import log_action
        from src.views.dashboard_view import DashboardView 
        
        username = user_data.get('username', 'Desconhecido')
        try:
            log_action(f"Login efetuado: {username}")
        except Exception:
            pass
        
        for key, value in user_data.items():
            page.session.set(key, value)
            
        page.clean()
        page.add(DashboardView(page, user_data, logout))
        page.update()
        
    page.clean()
    from src.views.login_view import LoginView
    page.add(LoginView(page, on_login_success))
    page.update()

if __name__ == "__main__":
    ft.app(target=main, assets_dir="assets")