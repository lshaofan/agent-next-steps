"""Keep the hook, tool description and card acknowledgement in sync."""

END_AFTER_CARDS = (
    "In cards mode, end the turn immediately with no further text or tool calls. "
    "Leave the final message empty."
)
REPLY_ORDER = (
    "First deliver the complete answer in a visible commentary message, including all results, "
    "links and caveats. Then call suggest_next_steps once as the last tool of the turn. "
    f"{END_AFTER_CARDS} "
    "Only in text mode or when the tool is unavailable, append just the numbered suggestions "
    "without repeating the answer."
)
