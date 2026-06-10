QUESTION (from {user_name}, {user_role}): "{question}"
RETRIEVED COMPANY MEMORY:
{retrieved_records_json}

Compose:
- answer: direct answer in 2-4 sentences, mentioning people, tasks, timing.
- reasoning: 1-2 sentences on how the memory supports the answer.
- suggested_actions: 0-2 items with keys kind, target_user (name), label.
Return JSON only: {answer, reasoning, suggested_actions}.
