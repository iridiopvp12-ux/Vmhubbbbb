import os
import datetime

current_session_file = None

def start_session_log(username):
    """
    Inicia uma nova sessão de log para o usuário.
    Cria arquivo em 'logs/' com formato session_{username}_{timestamp}.txt
    """
    global current_session_file
    
    log_dir = "logs"
    if not os.path.exists(log_dir):
        os.makedirs(log_dir)

    timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    
    safe_username = "".join(c for c in username if c.isalnum() or c in ('-', '_'))
    if not safe_username: safe_username = "Usuario"
    
    filename = f"session_{safe_username}_{timestamp}.txt"
    current_session_file = os.path.join(log_dir, filename)

    try:
        with open(current_session_file, "w", encoding="utf-8") as f:
            f.write(f"Sessão iniciada para: {username} em {datetime.datetime.now()}\n")
            f.write("-" * 50 + "\n")
    except Exception as e:
        print(f"Erro crítico ao criar log: {e}")

def log_action(message):
    """
    Grava uma ação no arquivo atual.
    Se não houver arquivo definido, cria um temporário como 'Sistema'.
    """
    global current_session_file
    

    if not current_session_file:
        start_session_log("Sistema")

    if current_session_file:
        timestamp = datetime.datetime.now().strftime("%H:%M:%S")
        try:
            with open(current_session_file, "a", encoding="utf-8") as f:
                f.write(f"[{timestamp}] {message}\n")
        except Exception as e:
            print(f"Erro ao escrever no log: {e}")