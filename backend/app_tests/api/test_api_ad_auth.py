from unittest.mock import Mock

import pytest
from django.test import override_settings

from core.apps import startup
from global_settings.models import GlobalSettings
from iam.ad import ActiveDirectoryIdentity
from iam.adapter import AccountAdapter
from iam.backends import ActiveDirectoryBackend
from iam.models import User


@pytest.fixture
def ad_identity():
    return ActiveDirectoryIdentity(
        email="new.user@example.com",
        username="new.user",
        first_name="New",
        last_name="User",
        distinguished_name="CN=New User,OU=Users,DC=example,DC=com",
    )


@pytest.fixture
def ad_client(monkeypatch):
    client = Mock()
    monkeypatch.setattr(
        ActiveDirectoryBackend, "client_class", staticmethod(lambda: client)
    )
    return client


@pytest.fixture(scope="module")
def ad_app_config(django_db_setup, django_db_blocker):
    """Create built-in IAM groups once for this focused test module."""
    with django_db_blocker.unblock():
        startup(sender=None)


@pytest.mark.django_db
@override_settings(AD_ENABLED=False)
def test_ad_backend_is_inert_when_disabled(ad_client):
    user = ActiveDirectoryBackend().authenticate(
        request=None, username="new.user", password="secret"
    )

    assert user is None
    ad_client.authenticate.assert_not_called()


@pytest.mark.django_db
@override_settings(AD_ENABLED=True)
def test_existing_local_admin_can_still_log_in_when_ad_and_forced_sso_are_enabled(
    ad_app_config, ad_client
):
    """AD must never replace or disable a pre-existing local password."""
    password = "existing-local-password"
    user = User.objects.create_user(
        email="existing.admin@example.com",
        password=password,
        is_active=True,
        is_superuser=True,
        keep_local_login=True,
        send_welcome_email=False,
    )
    GlobalSettings.objects.update_or_create(
        name=GlobalSettings.Names.SSO,
        defaults={"value": {"is_enabled": True, "force_sso": True}},
    )

    authenticated = AccountAdapter().authenticate(
        request=None,
        email=user.email,
        password=password,
    )

    assert authenticated == user
    assert authenticated.is_ad_managed is False
    assert authenticated.has_usable_password() is True
    # The local backend succeeds first, so no AD request should be made.
    ad_client.authenticate.assert_not_called()


@pytest.mark.django_db
@override_settings(
    AD_ENABLED=True,
    AD_AUTO_PROVISION=True,
    AD_DEFAULT_GROUP="BI-UG-GAD",
    AD_ALLOW_WHEN_SSO_FORCED=False,
    EMAIL_HOST=None,
    EMAIL_HOST_RESCUE=None,
)
def test_first_ad_login_provisions_user_with_no_local_password(
    ad_app_config, ad_client, ad_identity
):
    ad_client.authenticate.return_value = ad_identity

    user = ActiveDirectoryBackend().authenticate(
        request=None, username="new.user", password="secret"
    )

    assert user is not None
    assert User.objects.filter(email__iexact=ad_identity.email).count() == 1
    assert user.first_name == "New"
    assert user.last_name == "User"
    assert user.is_ad_managed is True
    assert user.has_usable_password() is False
    assert user.user_groups.filter(name="BI-UG-GAD").exists()
    assert getattr(user, "_authenticated_via_ad") is True


@pytest.mark.django_db
@override_settings(
    AD_ENABLED=True,
    AD_AUTO_PROVISION=True,
    AD_DEFAULT_GROUP="BI-UG-GAD",
    AD_ALLOW_WHEN_SSO_FORCED=False,
    EMAIL_HOST=None,
    EMAIL_HOST_RESCUE=None,
)
def test_subsequent_ad_login_reuses_existing_user(
    ad_app_config, ad_client, ad_identity
):
    existing = User.objects.create_user(
        email=ad_identity.email,
        password="local-password",
        send_welcome_email=False,
    )
    ad_client.authenticate.return_value = ad_identity

    authenticated = ActiveDirectoryBackend().authenticate(
        request=None, username="new.user", password="secret"
    )

    assert authenticated == existing
    assert User.objects.filter(email__iexact=ad_identity.email).count() == 1
    assert authenticated.is_ad_managed is False


@pytest.mark.django_db
@override_settings(
    AD_ENABLED=True,
    AD_AUTO_PROVISION=True,
    AD_DEFAULT_GROUP="BI-UG-GAD",
    AD_ALLOW_WHEN_SSO_FORCED=False,
    EMAIL_HOST=None,
    EMAIL_HOST_RESCUE=None,
)
def test_forced_sso_blocks_unknown_ad_user_before_provisioning(
    ad_app_config, ad_client, ad_identity
):
    ad_client.authenticate.return_value = ad_identity
    GlobalSettings.objects.update_or_create(
        name=GlobalSettings.Names.SSO,
        defaults={"value": {"is_enabled": True, "force_sso": True}},
    )

    user = ActiveDirectoryBackend().authenticate(
        request=None, username="new.user", password="secret"
    )

    assert user is None
    assert not User.objects.filter(email__iexact=ad_identity.email).exists()


@pytest.mark.django_db
@override_settings(
    AD_ENABLED=True,
    AD_AUTO_PROVISION=True,
    AD_DEFAULT_GROUP="BI-UG-GAD",
    AD_ALLOW_WHEN_SSO_FORCED=True,
    EMAIL_HOST=None,
    EMAIL_HOST_RESCUE=None,
)
def test_explicit_policy_allows_ad_provisioning_while_sso_is_forced(
    ad_app_config, ad_client, ad_identity
):
    ad_client.authenticate.return_value = ad_identity
    GlobalSettings.objects.update_or_create(
        name=GlobalSettings.Names.SSO,
        defaults={"value": {"is_enabled": True, "force_sso": True}},
    )

    user = ActiveDirectoryBackend().authenticate(
        request=None, username="new.user", password="secret"
    )

    assert user is not None
    assert user.is_ad_managed is True
