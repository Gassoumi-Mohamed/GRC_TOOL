from __future__ import annotations

import structlog
from django.conf import settings
from django.contrib.auth.backends import BaseBackend
from django.db import IntegrityError, transaction

from global_settings.models import GlobalSettings

from .ad import ActiveDirectoryClient, ActiveDirectoryIdentity
from .models import User, UserGroup

logger = structlog.get_logger(__name__)


class ActiveDirectoryBackend(BaseBackend):
    """Django authentication backend with just-in-time AD provisioning."""

    client_class = ActiveDirectoryClient

    @staticmethod
    def _sso_is_forced() -> bool:
        try:
            values = GlobalSettings.objects.get(name=GlobalSettings.Names.SSO).value
        except GlobalSettings.DoesNotExist:
            return False
        return bool(values.get("is_enabled") and values.get("force_sso"))

    @staticmethod
    def _find_existing(identity: ActiveDirectoryIdentity) -> User | None:
        return User.objects.filter(email__iexact=identity.email).first()

    @staticmethod
    def _default_groups() -> list[UserGroup]:
        if not settings.AD_DEFAULT_GROUP:
            return []
        group = UserGroup.objects.filter(name=settings.AD_DEFAULT_GROUP).first()
        if group is None:
            logger.error(
                "Configured AD default group does not exist",
                group=settings.AD_DEFAULT_GROUP,
            )
            return []
        return [group]

    def _provision(self, identity: ActiveDirectoryIdentity) -> User | None:
        existing = self._find_existing(identity)
        if existing is not None:
            return existing
        if not settings.AD_AUTO_PROVISION:
            logger.warning(
                "Authenticated AD user is not provisioned because auto-provisioning is disabled",
                email=identity.email,
            )
            return None

        try:
            with transaction.atomic():
                user = User.objects.create_user(
                    email=identity.email,
                    password=None,
                    first_name=identity.first_name,
                    last_name=identity.last_name,
                    is_active=True,
                    is_ad_managed=True,
                    user_groups=self._default_groups(),
                    # A newly authenticated AD user does not need a password
                    # setup link, and SMTP availability must not decide whether
                    # just-in-time provisioning succeeds.
                    send_welcome_email=False,
                )
        except IntegrityError:
            user = self._find_existing(identity)
            if user is None:
                raise

        logger.info(
            "User automatically provisioned from Active Directory",
            user_id=str(user.id),
            email=user.email,
        )
        return user

    def authenticate(self, request, username=None, password=None, **kwargs):
        if not settings.AD_ENABLED or not username or not password:
            return None

        identity = self.client_class().authenticate(str(username), str(password))
        if identity is None:
            return None

        existing = self._find_existing(identity)
        if self._sso_is_forced() and not settings.AD_ALLOW_WHEN_SSO_FORCED:
            if existing is None or not existing.keep_local_login:
                logger.warning(
                    "AD authentication blocked by the forced SSO policy",
                    email=identity.email,
                )
                return None

        user = existing or self._provision(identity)
        if user is None or not user.is_active:
            return None

        # Request-scoped marker used by AccountAdapter. It is deliberately not
        # stored in the database and carries no credential data.
        user._authenticated_via_ad = True
        return user

    def get_user(self, user_id):
        return User.objects.filter(pk=user_id).first()
