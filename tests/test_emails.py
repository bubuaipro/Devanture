import pytest

from devanture.outreach.emails import est_utilisable


@pytest.mark.parametrize("email", ["contact@salon.invalid", "Info@Coupe.invalid "])
def test_adresses_utilisables(email):
    assert est_utilisable(email)


@pytest.mark.parametrize(
    "email",
    [
        "",
        "pas-une-adresse",
        "logo@2x.png",
        "noreply@salon.invalid",
        "abc@sentry-next.wixpress.com",
        "0123456789abcdef0123456789abcdef@salon.invalid",
    ],
)
def test_adresses_parasites(email):
    assert not est_utilisable(email)
