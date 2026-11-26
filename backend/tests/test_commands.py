from app.conversation.commands import Command, parse_command


def test_commands() -> None:
    assert parse_command("/mydata") == Command.MYDATA
    assert parse_command(" /DELETE ") == Command.DELETE
    assert parse_command("NEW") == Command.NEW


def test_normal_text_is_not_a_command() -> None:
    assert parse_command("new job offer for you!") is None
    assert parse_command("please /delete my account at the bank") is None


def test_greetings() -> None:
    from app.conversation.commands import is_greeting

    for text in ("hi", "Hello!", "thank you 🙏", "/start", "/start abc", "Good morning."):
        assert is_greeting(text), text
    for text in ("hi, is this message real? share code", "thanks for the OTP 123456"):
        assert not is_greeting(text), text
