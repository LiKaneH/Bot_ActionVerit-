import sqlite3

db = sqlite3.connect("db_av_parc-a-pup.db")
cursor = db.cursor()

cursor.execute("""
CREATE TABLE IF NOT EXISTS  infoserver (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nomserver TEXT NOT NULL,
    idserver INT NOT NULL,
    idchannel INT NOT NULL,
    idcategorie INT NOT NULL,
    idrole INT NOT NULL,
    statut_aov TEXT NOT NULL,
    joueuractuel TEXT NOT NULL,
    joueurprecedant TEXT NOT NULL
)
""")

cursor.execute("""
CREATE TABLE IF NOT EXISTS  logsgame (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    d_iddiscord INT NOT NULL,
    d_auteur TEXT NOT NULL,
    r_auteur TEXT NOT NULL,
    a_ou_v TEXT NOT NULL,
    statut TEXT NOT NULL,
    date_creation TEXT DEFAULT (datetime('now', 'localtime'))
)
""")