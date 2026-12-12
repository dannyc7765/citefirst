import pytest

from policy_qa.limits import DAY, HOUR, LimitReachedError, QuestionLimiter, Scope, visitor_key


class Clock:
    now = 1000.0

    def __call__(self) -> float:
        return self.now


def refused(limiter: QuestionLimiter, visitor: str) -> LimitReachedError:
    with pytest.raises(LimitReachedError) as caught:
        limiter.take(visitor)
    return caught.value


def test_defaults_are_the_approved_limits() -> None:
    limiter = QuestionLimiter(clock=Clock())
    for _ in range(10):
        limiter.take("a")
    assert refused(limiter, "a").scope is Scope.VISITOR
    for number in range(190):
        limiter.take(f"v{number}")
    assert refused(limiter, "new").scope is Scope.EVERYONE


def test_hourly_limit_is_per_visitor_and_rolls() -> None:
    clock = Clock()
    limiter = QuestionLimiter(per_hour=2, clock=clock)
    limiter.take("a")
    clock.now += 600
    limiter.take("a")
    assert refused(limiter, "a").retry_after == HOUR - 600
    limiter.take("b")
    clock.now += HOUR - 600
    limiter.take("a")
    refused(limiter, "a")


def test_daily_limit_rolls_and_refused_questions_are_not_counted() -> None:
    clock = Clock()
    limiter = QuestionLimiter(per_hour=1, per_day=2, clock=clock)
    limiter.take("a")
    for _ in range(5):
        assert refused(limiter, "a").scope is Scope.VISITOR
    limiter.take("b")
    assert refused(limiter, "c").retry_after == DAY
    clock.now += DAY
    limiter.take("c")


def test_addresses_are_forgotten_after_an_hour() -> None:
    clock = Clock()
    limiter = QuestionLimiter(clock=clock)
    limiter.take("a")
    clock.now += HOUR
    limiter.take("b")
    assert set(limiter._visitors) == {"b"}


@pytest.mark.parametrize(
    ("address", "key"),
    [
        ("203.0.113.7", "203.0.113.7"),
        (" 203.0.113.7 ", "203.0.113.7"),
        ("::ffff:203.0.113.7", "203.0.113.7"),
        ("2001:db8:1:2:aaaa::1", "2001:db8:1:2::/64"),
        ("2001:db8:1:2:bbbb::9", "2001:db8:1:2::/64"),
        ("::1", "::/64"),
        ("", "unknown"),
        ("1.2.3.4, 5.6.7.8", "unknown"),
    ],
)
def test_visitor_key(address: str, key: str) -> None:
    assert visitor_key(address) == key
