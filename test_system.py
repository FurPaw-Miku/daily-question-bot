
import sqlite3
import tempfile
from pathlib import Path

import question_manager as qm


def run_test():
    # 使用临时数据库，不碰正式题库
    with tempfile.TemporaryDirectory() as temp_dir:
        qm.DB_PATH = Path(temp_dir) / "test_questions.db"

        qm.init_db()

        # 放入三道测试题
        conn = sqlite3.connect(qm.DB_PATH)

        test_questions = [
            ("测试题目 A：如果可以改变世界，你会改变什么？", "测试"),
            ("测试题目 B：你最想体验哪一种生活？", "测试"),
            ("测试题目 C：如果时间可以暂停，你会做什么？", "测试"),
        ]

        conn.executemany("""
            INSERT INTO questions (question, category)
            VALUES (?, ?)
        """, test_questions)

        conn.commit()
        conn.close()

        print("\n===== 测试 1：第一次发布 =====")

        first = qm.prepare_due_posts("2099-01-01")

        assert len(first) == 1
        print("成功预留：", first[0]["question"])

        qm.mark_question_sent(
            "2099-01-01",
            first[0]["question_id"],
            "TEST_MESSAGE_001"
        )

        print("第一天发布记录已保存。")

        print("\n===== 测试 2：同一天重复运行 =====")

        second_attempt = qm.prepare_due_posts("2099-01-01")

        assert len(second_attempt) == 0
        print("通过：同一天不会重复发布。")

        print("\n===== 测试 3：模拟漏发一天 =====")

        backfill = qm.prepare_due_posts("2099-01-03")

        assert len(backfill) == 2

        print("成功补发日期：")

        for post in backfill:
            print(
                post["post_date"],
                "→",
                post["question"]
            )

        assert backfill[0]["post_date"] == "2099-01-02"
        assert backfill[1]["post_date"] == "2099-01-03"

        print("通过：系统成功找出漏掉的两天。")

        print("\n===== 测试 4：检查题目是否重复 =====")

        question_ids = [
            first[0]["question_id"],
            backfill[0]["question_id"],
            backfill[1]["question_id"]
        ]

        assert len(set(question_ids)) == 3

        print("通过：三天使用了三道不同的题目。")

        print("\n===== 测试 5：重复预留同一天 =====")

        original = backfill[1]["question_id"]

        repeated = qm.reserve_question("2099-01-03")

        assert repeated[0] == original

        print("通过：同一天仍然使用原本预留的题目。")

        print("\n================================")
        print("所有测试通过！🎉")
        print("正式数据库没有受到影响。")
        print("================================")


if __name__ == "__main__":
    run_test()
