import sqlite3
import random
from pathlib import Path
from datetime import date, timedelta

BASE_DIR = Path(__file__).parent
DB_PATH = BASE_DIR / "questions" / "questions.db"


def get_connection():
    return sqlite3.connect(DB_PATH, timeout=30)


def init_db():
    """创建数据库表，并补上旧版本缺少的字段。"""
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)

    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS questions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            question TEXT NOT NULL,
            category TEXT NOT NULL,
            used INTEGER DEFAULT 0,
            used_at TEXT,
            reserved INTEGER DEFAULT 0
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS daily_posts (
            post_date TEXT PRIMARY KEY,
            question_id INTEGER NOT NULL,
            status TEXT DEFAULT 'pending',
            message_id TEXT,
            error TEXT
        )
    """)

    # 兼容之前已经建立的数据库
    question_columns = {
        row[1] for row in cursor.execute(
            "PRAGMA table_info(questions)"
        ).fetchall()
    }

    if "reserved" not in question_columns:
        cursor.execute("""
            ALTER TABLE questions
            ADD COLUMN reserved INTEGER DEFAULT 0
        """)

    daily_columns = {
        row[1] for row in cursor.execute(
            "PRAGMA table_info(daily_posts)"
        ).fetchall()
    }

    if "status" not in daily_columns:
        cursor.execute("""
            ALTER TABLE daily_posts
            ADD COLUMN status TEXT DEFAULT 'sent'
        """)

    if "message_id" not in daily_columns:
        cursor.execute("""
            ALTER TABLE daily_posts
            ADD COLUMN message_id TEXT
        """)

    if "error" not in daily_columns:
        cursor.execute("""
            ALTER TABLE daily_posts
            ADD COLUMN error TEXT
        """)

    cursor.execute("""
        CREATE UNIQUE INDEX IF NOT EXISTS
        idx_questions_unique
        ON questions(question)
    """)

    conn.commit()
    conn.close()


def get_post(post_date):
    """查询某一天是否已经有发布记录。"""
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT
            d.post_date,
            d.question_id,
            d.status,
            d.message_id,
            d.error,
            q.question,
            q.category
        FROM daily_posts AS d
        JOIN questions AS q
            ON d.question_id = q.id
        WHERE d.post_date = ?
    """, (post_date,))

    result = cursor.fetchone()
    conn.close()

    return result


def reserve_question(post_date):
    """
    为某一天预留一道题。
    同一天如果已经有记录，就不会再抽另一道题。
    """
    conn = get_connection()

    try:
        conn.execute("BEGIN IMMEDIATE")
        cursor = conn.cursor()

        # 如果这一天已经有记录，直接沿用原本的题目
        cursor.execute("""
            SELECT q.id, q.question, q.category, d.status
            FROM daily_posts AS d
            JOIN questions AS q
                ON d.question_id = q.id
            WHERE d.post_date = ?
        """, (post_date,))

        existing = cursor.fetchone()

        if existing:
            if existing[3] != "sent":
                cursor.execute("""
                    UPDATE daily_posts
                    SET status = 'pending',
                        error = NULL
                    WHERE post_date = ?
                """, (post_date,))

            conn.commit()
            return existing[:3]

        # 从还没有使用、也没有被预留的题目中随机选择
        cursor.execute("""
            SELECT id, question, category
            FROM questions
            WHERE used = 0
              AND reserved = 0
            ORDER BY RANDOM()
            LIMIT 1
        """)

        selected = cursor.fetchone()

        # 如果题库已经用完，检查是否还有未完成的发布
        if selected is None:
            cursor.execute("""
                SELECT COUNT(*)
                FROM daily_posts
                WHERE status != 'sent'
            """)

            pending_count = cursor.fetchone()[0]

            # 还有未完成发布时，不重置题库
            if pending_count > 0:
                conn.commit()
                return None

            # 所有题目都使用过，而且没有待发布任务
            # 可以重新开始下一轮
            cursor.execute("""
                UPDATE questions
                SET used = 0,
                    used_at = NULL,
                    reserved = 0
            """)

            cursor.execute("""
                SELECT id, question, category
                FROM questions
                ORDER BY RANDOM()
                LIMIT 1
            """)

            selected = cursor.fetchone()

        if selected is None:
            conn.commit()
            return None

        question_id = selected[0]

        # 标记为预留，避免其他日期抽到同一道题
        cursor.execute("""
            UPDATE questions
            SET reserved = 1
            WHERE id = ?
        """, (question_id,))

        cursor.execute("""
            INSERT INTO daily_posts (
                post_date,
                question_id,
                status
            )
            VALUES (?, ?, 'pending')
        """, (post_date, question_id))

        conn.commit()
        return selected

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()


def mark_question_sent(post_date, question_id, message_id):
    """Discord 成功发布后，记录消息 ID 和使用状态。"""
    conn = get_connection()

    try:
        cursor = conn.cursor()

        cursor.execute("""
            UPDATE daily_posts
            SET status = 'sent',
                message_id = ?,
                error = NULL
            WHERE post_date = ?
              AND question_id = ?
              AND status != 'sent'
        """, (str(message_id), post_date, question_id))

        if cursor.rowcount == 0:
            raise ValueError("找不到待更新的发布记录。")

        cursor.execute("""
            UPDATE questions
            SET used = 1,
                reserved = 0,
                used_at = ?
            WHERE id = ?
        """, (post_date, question_id))

        conn.commit()

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()


def mark_question_failed(post_date, error_message):
    """发布失败时保留题目，方便下次重试。"""
    conn = get_connection()

    try:
        cursor = conn.cursor()

        cursor.execute("""
            UPDATE daily_posts
            SET status = 'failed',
                error = ?
            WHERE post_date = ?
              AND status != 'sent'
        """, (str(error_message)[:1000], post_date))

        conn.commit()

    finally:
        conn.close()


def get_dates_to_process(target_date):
    """
    找出需要发布的日期。
    如果中间漏发了日期，会从缺失的日期开始补发。
    """
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT MAX(post_date)
        FROM daily_posts
        WHERE status = 'sent'
    """)
    latest_sent = cursor.fetchone()[0]

    cursor.execute("""
        SELECT MIN(post_date)
        FROM daily_posts
        WHERE status != 'sent'
    """)
    earliest_pending = cursor.fetchone()[0]

    conn.close()

    if latest_sent and earliest_pending:
        start_date = min(
            date.fromisoformat(latest_sent) + timedelta(days=1),
            date.fromisoformat(earliest_pending)
        )
    elif earliest_pending:
        start_date = date.fromisoformat(earliest_pending)
    elif latest_sent:
        start_date = date.fromisoformat(latest_sent) + timedelta(days=1)
    else:
        # 第一次运行时，只从今天开始，不追溯到过去
        start_date = date.fromisoformat(target_date)

    end_date = date.fromisoformat(target_date)

    if start_date > end_date:
        return []

    dates = []
    current_date = start_date

    while current_date <= end_date:
        dates.append(current_date.isoformat())
        current_date += timedelta(days=1)

    return dates


def prepare_due_posts(target_date):
    """为所有需要发布的日期准备题目。"""
    dates = get_dates_to_process(target_date)
    posts = []

    for post_date in dates:
        existing = get_post(post_date)

        if existing and existing[2] == "sent":
            continue

        selected = reserve_question(post_date)

        if selected is None:
            print(f"题库暂时没有可用题目：{post_date}")
            break

        question_id, question, category = selected

        posts.append({
            "post_date": post_date,
            "question_id": question_id,
            "question": question,
            "category": category
        })

    return posts