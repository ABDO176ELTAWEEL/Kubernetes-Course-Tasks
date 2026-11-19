import os
import socket
import time

import pymysql
from fastapi import FastAPI
from pydantic import BaseModel

app = FastAPI(title="Guestbook")


def get_conn():
    return pymysql.connect(
        host=os.getenv("MYSQL_HOST", "mysql-service"),
        user=os.getenv("MYSQL_USER"),
        password=os.getenv("MYSQL_PASSWORD"),
        database=os.getenv("MYSQL_DATABASE"),
        cursorclass=pymysql.cursors.DictCursor,
        autocommit=True,
    )


@app.on_event("startup")
def init_db():
    for _ in range(40):
        try:
            conn = get_conn()
            with conn.cursor() as c:
                c.execute(
                    "CREATE TABLE IF NOT EXISTS messages ("
                    "id INT AUTO_INCREMENT PRIMARY KEY, "
                    "author VARCHAR(100), content TEXT, "
                    "created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)"
                )
            conn.close()
            return
        except Exception as e:
            print("waiting for mysql:", e, flush=True)
            time.sleep(3)


class Message(BaseModel):
    author: str
    content: str


@app.get("/api/info")
def info():
    return {
        "app_title": os.getenv("APP_TITLE", "Guestbook"),
        "mysql_host": os.getenv("MYSQL_HOST"),
        "served_by_pod": socket.gethostname(),
    }


@app.get("/api/messages")
def list_messages():
    conn = get_conn()
    with conn.cursor() as c:
        c.execute("SELECT id, author, content, created_at FROM messages ORDER BY id")
        rows = c.fetchall()
    conn.close()
    return rows


@app.post("/api/messages")
def add_message(m: Message):
    conn = get_conn()
    with conn.cursor() as c:
        c.execute("INSERT INTO messages (author, content) VALUES (%s, %s)", (m.author, m.content))
    conn.close()
    return {"status": "saved"}
