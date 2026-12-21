
import sqlite3
import hashlib
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATABASE_DIR = BASE_DIR / "database"
DATABASE_DIR.mkdir(exist_ok=True)

DATABASE_PATH = DATABASE_DIR / "mediassist.db"


def get_connection():
    connection = sqlite3.connect(DATABASE_PATH)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def hash_password(password):
    return hashlib.sha256(password.encode()).hexdigest()


def init_db():

    connection = get_connection()

    connection.execute("""
        CREATE TABLE IF NOT EXISTS patients (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nom TEXT NOT NULL,
            prenom TEXT NOT NULL,
            date_naissance TEXT,
            telephone TEXT,
            email TEXT,
            adresse TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    connection.execute("""
        CREATE TABLE IF NOT EXISTS appointments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            patient_id INTEGER NOT NULL,
            date_rendez_vous TEXT NOT NULL,
            heure_rendez_vous TEXT NOT NULL,
            statut TEXT NOT NULL DEFAULT 'Confirme',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (patient_id) REFERENCES patients(id)
            ON DELETE CASCADE
        )
    """)

    connection.execute("""
        CREATE TABLE IF NOT EXISTS rappels (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            appointment_id INTEGER NOT NULL UNIQUE,
            statut TEXT NOT NULL DEFAULT 'En attente',
            date_envoi TIMESTAMP,
            erreur TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (appointment_id) REFERENCES appointments(id)
            ON DELETE CASCADE
        )
    """)


    connection.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL
        )
    """)

    # =====================================
    # SESSIONS UTILISATEURS
    # =====================================

    connection.execute("""
        CREATE TABLE IF NOT EXISTS user_sessions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            token_hash TEXT NOT NULL UNIQUE,
            expires_at TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id)
            ON DELETE CASCADE
        )
    """)


    connection.execute("""
        CREATE TABLE IF NOT EXISTS notes_consultation (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            patient_id INTEGER NOT NULL,
            date_consultation TEXT NOT NULL,
            observations TEXT NOT NULL,
            delai_controle TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (patient_id) REFERENCES patients(id)
            ON DELETE CASCADE
        )
    """)

   
    colonnes = connection.execute(
        "PRAGMA table_info(notes_consultation)"
    ).fetchall()

    noms_colonnes = [colonne["name"] for colonne in colonnes]

    if "date_controle_prevue" not in noms_colonnes:
        connection.execute("""
            ALTER TABLE notes_consultation
            ADD COLUMN date_controle_prevue TEXT
        """)
        # Migration : relier les rendez-vous aux notes de consultation
    colonnes_rdv = connection.execute(
        "PRAGMA table_info(appointments)"
    ).fetchall()

    noms_colonnes_rdv = [
        colonne["name"] for colonne in colonnes_rdv
    ]

    if "note_id" not in noms_colonnes_rdv:
        connection.execute("""
            ALTER TABLE appointments
            ADD COLUMN note_id INTEGER
            REFERENCES notes_consultation(id)
            ON DELETE SET NULL
        """)    

    # Creation automatique des deux comptes
    utilisateurs = [
        ("secretaire", "123", "secretaire"),
        ("admin", "123", "medecin")
    ]

    for username, password, role in utilisateurs:
        connection.execute("""
            INSERT OR IGNORE INTO users
            (username, password_hash, role)
            VALUES (?, ?, ?)
        """, (username, hash_password(password), role))

    connection.commit()
    connection.close()
