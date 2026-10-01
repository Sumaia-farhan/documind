"""Create every MongoDB index. Safe to re-run. Usage: python -m scripts.init_db"""

from app.database.connection import get_db
from app.database.indexes import INDEXES, create_indexes

if __name__ == "__main__":
    db = get_db()
    create_indexes(db)
    print(f"Indexes ready on '{db.name}' for {len(INDEXES)} collections.")
