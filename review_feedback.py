import os
import sqlite3
from contextlib import closing

DB_PATH = os.environ.get("DB_PATH", "data/app.db")

COUNTS = "SELECT rating, COUNT(*) FROM feedback GROUP BY rating"

THUMBS_DOWN = """
SELECT answer.conversation_id, answer.id, answer.content, feedback.comment
FROM feedback
JOIN messages AS answer ON answer.id = feedback.message_id
WHERE feedback.rating = 'down'
ORDER BY answer.id
"""

EARLIER = "SELECT role, content FROM messages WHERE conversation_id = ? AND id < ? ORDER BY id"

with closing(sqlite3.connect(DB_PATH)) as db:
    print("Ratings:", dict(db.execute(COUNTS).fetchall()))

    for conversation_id, answer_id, answer, comment in db.execute(THUMBS_DOWN).fetchall():
        print("\n" + "=" * 60)
        for role, content in db.execute(EARLIER, (conversation_id, answer_id)):
            print(f"{role}: {content}")
        print(f"\nTHUMBS DOWN: {answer}")
        print(f"COMMENT: {comment or '(none)'}")
