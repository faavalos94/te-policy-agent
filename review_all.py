import os
import sqlite3
from contextlib import closing

DB_PATH = os.environ.get("DB_PATH", "data/app.db")

QUERY = """
SELECT messages.conversation_id, messages.role, messages.content, feedback.rating, feedback.comment
FROM messages
LEFT JOIN feedback ON feedback.message_id = messages.id
ORDER BY messages.conversation_id, messages.id
"""

with closing(sqlite3.connect(DB_PATH)) as db:
    rows = db.execute(QUERY).fetchall()

current = None
for conversation_id, role, content, rating, comment in rows:
    if conversation_id != current:
        print("\n" + "=" * 60)
        current = conversation_id
    print(f"\n{role.upper()}: {content}")
    if role == "assistant":
        print(f"[rating: {rating or 'none'}] {comment or ''}")

questions = sum(1 for row in rows if row[1] == "user")
print(f"\n{questions} questions in {len({row[0] for row in rows})} conversations")
