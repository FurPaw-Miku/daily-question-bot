import json
import os
import sys
from datetime import datetime, time, timedelta
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

from question_manager import (
    init_db,
    prepare_due_posts,
    mark_question_sent,
    mark_question_failed
)


TIMEZONE = ZoneInfo("Asia/Kuala_Lumpur")
PUBLISH_TIME = time(20, 0)


def get_target_date():
    """决定今天是否已经到发布时段。"""
    now = datetime.now(TIMEZONE)

    if now.time() >= PUBLISH_TIME:
        return now.date().isoformat()

    # 20:00 前运行，只处理昨天或更早的漏发日期
    return (now.date() - timedelta(days=1)).isoformat()


def add_wait_parameter(webhook_url):
    """让 Discord 返回发布成功后的消息资料。"""
    parts = urlsplit(webhook_url)

    query = dict(parse_qsl(parts.query))
    query["wait"] = "true"

    return urlunsplit((
        parts.scheme,
        parts.netloc,
        parts.path,
        urlencode(query),
        parts.fragment
    ))


def send_to_discord(embed):
    """通过 Webhook 发布 Discord Embed，并取得消息 ID。"""
    webhook_url = os.getenv("DISCORD_WEBHOOK_URL")

    if not webhook_url:
        raise RuntimeError(
            "找不到 DISCORD_WEBHOOK_URL，请检查 GitHub Secret。"
        )

    url = add_wait_parameter(webhook_url)

    payload = {
        "embeds": [embed]
    }

    data = json.dumps(payload, ensure_ascii=False).encode("utf-8")

    request = Request(
        url,
        data=data,
        headers={
            "Content-Type": "application/json",
            "User-Agent": "DailyQuestionBot/1.0"
        },
        method="POST"
    )

    with urlopen(request, timeout=30) as response:
        result = json.loads(response.read().decode("utf-8"))

    return result["id"]


def create_message(post):
    """制作粉色风格的每日一问 Embed。"""

    post_date = datetime.strptime(
        post["post_date"], "%Y-%m-%d"
    )

    formatted_date = post_date.strftime("%Y年%m月%d日")

    today = datetime.now(TIMEZONE).date()
    is_backfill = post_date.date() < today

    if is_backfill:
        title = "🌸 每日一问｜补发"
    else:
        title = "🌸 每日一问"

    embed = {
        "title": title,
        "description": f"## {post['question']}",
        "color": 0xFFBFD0,
        "fields": [
            {
                "name": "📅 日期",
                "value": formatted_date,
                "inline": True
            },
            {
                "name": "🌷 分类",
                "value": post["category"],
                "inline": True
            }
        ],
        "footer": {
            "text": "♡ 狐狐陪你度过每一天"
        }
    }

    return embed


def main():
    print("🌸 每日一问启动中……")

    init_db()

    target_date = get_target_date()
    print(f"本次处理截止日期：{target_date}")

    posts = prepare_due_posts(target_date)

    if not posts:
        print("目前没有需要发布的题目。")
        return

    print(f"本次准备发布 {len(posts)} 道题目。")

    failed_count = 0

    for post in posts:
        post_date = post["post_date"]

        print(f"\n正在发布：{post_date}")
        print(f"题目：{post['question']}")

        try:
            message = create_message(post)
            message_id = send_to_discord(message)

            mark_question_sent(
                post_date,
                post["question_id"],
                message_id
            )

            print(f"发布成功！Discord Message ID：{message_id}")

        except (HTTPError, URLError, TimeoutError, OSError) as error:
            failed_count += 1
            mark_question_failed(post_date, error)
            print(f"发布失败：{error}")

        except Exception as error:
            failed_count += 1
            mark_question_failed(post_date, error)
            print(f"发生错误：{error}")

    print("\n本次运行结束。")
    print(f"成功处理：{len(posts) - failed_count}")
    print(f"失败数量：{failed_count}")


if __name__ == "__main__":
    main()