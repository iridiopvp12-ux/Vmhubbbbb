import sqlite3
import hashlib
import os

DB_NAME = "contabilidade.db"

def init_db():
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    
    # 1. Criação da tabela com a nova coluna access_pessoal
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'user',
            access_fiscal INTEGER DEFAULT 1,
            access_contabil INTEGER DEFAULT 0,
            access_db INTEGER DEFAULT 0,
            access_config INTEGER DEFAULT 0,
            access_legal INTEGER DEFAULT 0,
            access_logs INTEGER DEFAULT 0,
            access_dashboard INTEGER DEFAULT 1,
            access_analise_fiscal INTEGER DEFAULT 0,
            access_pessoal INTEGER DEFAULT 0
        )
    ''')

    # 2. Rotina de Migração (Atualiza bancos antigos automaticamente)
    cursor.execute("PRAGMA table_info(users)")
    columns_info = cursor.fetchall()
    columns = [info[1] for info in columns_info]
    
    if 'role' not in columns:
        print("Migrando banco de dados: Adicionando coluna 'role'...")
        cursor.execute("ALTER TABLE users ADD COLUMN role TEXT DEFAULT 'user'")
        if 'is_admin' in columns:
            cursor.execute("UPDATE users SET role = 'admin' WHERE is_admin = 1")

    if 'access_fiscal' not in columns:
        cursor.execute("ALTER TABLE users ADD COLUMN access_fiscal INTEGER DEFAULT 1")
    if 'access_contabil' not in columns:
        cursor.execute("ALTER TABLE users ADD COLUMN access_contabil INTEGER DEFAULT 0")
    if 'access_db' not in columns:
        cursor.execute("ALTER TABLE users ADD COLUMN access_db INTEGER DEFAULT 0")
    if 'access_config' not in columns:
        cursor.execute("ALTER TABLE users ADD COLUMN access_config INTEGER DEFAULT 0")
    if 'access_legal' not in columns:
        cursor.execute("ALTER TABLE users ADD COLUMN access_legal INTEGER DEFAULT 0")
    if 'access_logs' not in columns:
        cursor.execute("ALTER TABLE users ADD COLUMN access_logs INTEGER DEFAULT 0")
    if 'access_dashboard' not in columns:
        cursor.execute("ALTER TABLE users ADD COLUMN access_dashboard INTEGER DEFAULT 1")
    if 'access_analise_fiscal' not in columns:
        cursor.execute("ALTER TABLE users ADD COLUMN access_analise_fiscal INTEGER DEFAULT 0")
    if 'access_pessoal' not in columns:
        print("Migrando banco de dados: Adicionando permissão para Pessoal...")
        cursor.execute("ALTER TABLE users ADD COLUMN access_pessoal INTEGER DEFAULT 0")

    # 3. Garante que o Admin padrão existe (com permissão total, inclusive pessoal)
    cursor.execute("SELECT * FROM users WHERE username = 'admin'")
    if not cursor.fetchone():
        pwd_hash = hashlib.sha256("admin".encode()).hexdigest()
        try:
            cursor.execute("""
                INSERT INTO users (
                    username, password, role, 
                    access_fiscal, access_contabil, access_db, access_config,
                    access_legal, access_logs, access_dashboard, access_analise_fiscal, access_pessoal
                ) VALUES (?, ?, ?, 1, 1, 1, 1, 1, 1, 1, 1, 1)
            """, ("admin", pwd_hash, "admin"))
            print("Usuário admin criado (admin/admin).")
        except Exception as e:
            print(f"Aviso ao criar admin: {e}")

    conn.commit()
    conn.close()

def verify_user(username, password):
    """Verifica login e retorna permissões."""
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    pwd_hash = hashlib.sha256(password.encode()).hexdigest()
    
    try:
        cursor.execute("""
            SELECT role, access_fiscal, access_contabil, access_db, access_config,
                   access_legal, access_logs, access_dashboard, access_analise_fiscal, access_pessoal
            FROM users WHERE username = ? AND password = ?
        """, (username, pwd_hash))
        
        result = cursor.fetchone()
        
        if result:
            return {
                "username": username,
                "role": result[0], 
                "fiscal": bool(result[1]), 
                "contabil": bool(result[2]),
                "db": bool(result[3]),
                "config": bool(result[4]),
                "legal": bool(result[5]),
                "logs": bool(result[6]),
                "dashboard": bool(result[7]),
                "analise_fiscal": bool(result[8]),
                "pessoal": bool(result[9])
            }
    except sqlite3.OperationalError as e:
        print(f"Erro no banco de dados: {e}. Tente apagar o arquivo contabilidade.db")
    finally:
        conn.close()
        
    return None

def add_user(username, password, role, fiscal=True, contabil=False, db=False, config=False, legal=False, logs=False, dashboard=True, analise_fiscal=False, pessoal=False):
    """Adiciona novo usuário com permissões específicas."""
    try:
        conn = sqlite3.connect(DB_NAME)
        cursor = conn.cursor()
        pwd_hash = hashlib.sha256(password.encode()).hexdigest()
        
        acc_fis = 1 if fiscal else 0
        acc_con = 1 if contabil else 0
        acc_db = 1 if db else 0
        acc_conf = 1 if config else 0
        acc_leg = 1 if legal else 0
        acc_logs = 1 if logs else 0
        acc_dash = 1 if dashboard else 0
        acc_ana_fis = 1 if analise_fiscal else 0
        acc_pes = 1 if pessoal else 0

        cursor.execute("""
            INSERT INTO users (
                username, password, role, 
                access_fiscal, access_contabil, access_db, access_config,
                access_legal, access_logs, access_dashboard, access_analise_fiscal, access_pessoal
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (username, pwd_hash, role, acc_fis, acc_con, acc_db, acc_conf, acc_leg, acc_logs, acc_dash, acc_ana_fis, acc_pes))
        
        conn.commit()
        conn.close()
        return True, "Usuário criado com sucesso!"
    except sqlite3.IntegrityError:
        return False, "Usuário já existe."
    except Exception as e:
        return False, str(e)

def get_all_users():
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    try:
        cursor.execute("""
            SELECT id, username, role, access_fiscal, access_contabil, 
                   access_db, access_config, access_legal, access_logs, access_dashboard, access_analise_fiscal, access_pessoal 
            FROM users
        """)
        users = cursor.fetchall()
    except Exception:
        users = []
    conn.close()
    return users

def get_total_users():
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    try:
        cursor.execute("SELECT COUNT(*) FROM users")
        count = cursor.fetchone()[0]
    except:
        count = 0
    conn.close()
    return count

def delete_user(user_id):
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute("DELETE FROM users WHERE id = ?", (user_id,))
    conn.commit()
    conn.close()

def update_user_password(user_id, new_password):
    """Atualiza a senha de um usuário existente."""
    try:
        conn = sqlite3.connect(DB_NAME)
        cursor = conn.cursor()
        pwd_hash = hashlib.sha256(new_password.encode()).hexdigest()
        
        cursor.execute("UPDATE users SET password = ? WHERE id = ?", (pwd_hash, user_id))
        conn.commit()
        conn.close()
        return True, "Senha atualizada com sucesso!"
    except Exception as e:
        return False, f"Erro ao atualizar senha: {str(e)}"

def update_user_permissions(user_id, role, fiscal, contabil, db, config, legal, logs, dashboard, analise_fiscal, pessoal):
    """Atualiza as permissões e o tipo de conta de um usuário existente."""
    try:
        conn = sqlite3.connect(DB_NAME)
        cursor = conn.cursor()
        
        acc_fis = 1 if fiscal else 0
        acc_con = 1 if contabil else 0
        acc_db = 1 if db else 0
        acc_conf = 1 if config else 0
        acc_leg = 1 if legal else 0
        acc_logs = 1 if logs else 0
        acc_dash = 1 if dashboard else 0
        acc_ana_fis = 1 if analise_fiscal else 0
        acc_pes = 1 if pessoal else 0

        cursor.execute("""
            UPDATE users 
            SET role = ?, 
                access_fiscal = ?, 
                access_contabil = ?, 
                access_db = ?, 
                access_config = ?,
                access_legal = ?, 
                access_logs = ?, 
                access_dashboard = ?, 
                access_analise_fiscal = ?,
                access_pessoal = ?
            WHERE id = ?
        """, (role, acc_fis, acc_con, acc_db, acc_conf, acc_leg, acc_logs, acc_dash, acc_ana_fis, acc_pes, user_id))
        
        conn.commit()
        conn.close()
        return True, "Permissões atualizadas com sucesso!"
    except Exception as e:
        return False, f"Erro ao atualizar permissões: {str(e)}"