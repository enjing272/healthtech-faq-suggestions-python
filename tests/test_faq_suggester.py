from src.faq_suggester import Suggestion, prioritize_safety


def test_urgent_operational_notification_is_first():
    routine = Suggestion("Where is my visit link?", "Check your email.", "appointments", "routine")
    urgent = Suggestion("What if I have chest pain?", "Call local emergency services.", "safety", "urgent")
    result = prioritize_safety([routine, urgent], 2)
    assert result[0] == urgent
    assert [item.category for item in result] == ["safety", "appointments"]
