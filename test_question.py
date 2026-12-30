
from question_manager import get_random_question, mark_question_used

# Get a random question
question = get_random_question()

question_id, question_text, category = question

print("\n🌸 今日抽到的问题：")
print(question_text)
print(f"\n分类：{category}")

# Mark question as used
mark_question_used(question_id)

print("\n✅ 这道题已经标记为使用过！")
