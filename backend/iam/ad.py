from __future__ import annotations

import ssl
from dataclasses import dataclass
from urllib.parse import urlparse

import structlog
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.core.validators import validate_email
from ldap3 import (
    AUTO_BIND_NO_TLS,
    AUTO_BIND_TLS_BEFORE_BIND,
    Connection,
    NTLM,
    SIMPLE,
    SUBTREE,
    Server,
    Tls,
)
from ldap3.core.exceptions import LDAPException
from ldap3.utils.conv import escape_filter_chars

logger = structlog.get_logger(__name__)


@dataclass(frozen=True)
class ActiveDirectoryIdentity:
    email: str
    username: str
    first_name: str = ""
    last_name: str = ""
    distinguished_name: str = ""


class ActiveDirectoryClient:
    """Authenticate a user against AD without ever persisting the password."""

    attributes = [
        "distinguishedName",
        "givenName",
        "sn",
        "mail",
        "sAMAccountName",
        "userPrincipalName",
        "userAccountControl",
    ]

    def _server(self) -> Server:
        parsed = urlparse(settings.AD_SERVER_URI)
        if parsed.scheme not in {"ldap", "ldaps"} or not parsed.hostname:
            raise ImproperlyConfigured(
                "AD_SERVER_URI must be an ldap:// or ldaps:// URL."
            )

        use_ssl = parsed.scheme == "ldaps"
        port = parsed.port or (636 if use_ssl else 389)
        tls = Tls(
            validate=ssl.CERT_REQUIRED if settings.AD_TLS_VALIDATE else ssl.CERT_NONE
        )
        return Server(
            parsed.hostname,
            port=port,
            use_ssl=use_ssl,
            tls=tls,
            connect_timeout=settings.AD_CONNECT_TIMEOUT,
        )

    @staticmethod
    def _authentication_type(username: str):
        return NTLM if "\\" in username else SIMPLE

    @staticmethod
    def _attribute(attributes: dict, name: str, default=""):
        value = attributes.get(name, default)
        if isinstance(value, (list, tuple)):
            return value[0] if value else default
        return value

    def _search_bases(self) -> list[str]:
        bases = settings.AD_USER_SEARCH_BASES or [settings.AD_BASE_DN]
        return [base for base in bases if base]

    def _service_connection(self, server: Server) -> Connection:
        if not settings.AD_BIND_USERNAME or not settings.AD_BIND_PASSWORD:
            raise ImproperlyConfigured(
                "AD_BIND_USERNAME and AD_BIND_PASSWORD are required when AD is enabled."
            )
        auto_bind = (
            AUTO_BIND_TLS_BEFORE_BIND if settings.AD_START_TLS else AUTO_BIND_NO_TLS
        )
        return Connection(
            server,
            user=settings.AD_BIND_USERNAME,
            password=settings.AD_BIND_PASSWORD,
            authentication=self._authentication_type(settings.AD_BIND_USERNAME),
            auto_bind=auto_bind,
            receive_timeout=settings.AD_RECEIVE_TIMEOUT,
            raise_exceptions=True,
        )

    def _find_user(self, connection: Connection, identifier: str):
        identifier = identifier.strip()
        short_name = identifier.split("\\")[-1].split("@")[0]
        escaped_identifier = escape_filter_chars(identifier)
        escaped_short_name = escape_filter_chars(short_name)
        search_filter = (
            "(&(objectClass=user)(objectCategory=person)"
            f"(|(sAMAccountName={escaped_short_name})"
            f"(userPrincipalName={escaped_identifier})(mail={escaped_identifier})))"
        )

        entries_by_dn = {}
        for search_base in self._search_bases():
            connection.search(
                search_base=search_base,
                search_filter=search_filter,
                search_scope=SUBTREE,
                attributes=self.attributes,
                size_limit=2,
            )
            for entry in connection.entries:
                entries_by_dn[str(entry.entry_dn).lower()] = entry

        if len(entries_by_dn) != 1:
            logger.warning(
                "Active Directory user lookup did not return exactly one account",
                identifier=identifier,
                result_count=len(entries_by_dn),
            )
            return None
        return next(iter(entries_by_dn.values()))

    @staticmethod
    def _is_disabled(attributes: dict) -> bool:
        raw_value = ActiveDirectoryClient._attribute(
            attributes, "userAccountControl", 0
        )
        try:
            return bool(int(raw_value) & 2)
        except TypeError, ValueError:
            return False

    def authenticate(
        self, identifier: str, password: str
    ) -> ActiveDirectoryIdentity | None:
        if not identifier or not password:
            return None

        service_connection = None
        user_connection = None
        try:
            server = self._server()
            service_connection = self._service_connection(server)
            entry = self._find_user(service_connection, identifier)
            if entry is None:
                return None

            attributes = entry.entry_attributes_as_dict
            if self._is_disabled(attributes):
                logger.warning(
                    "Active Directory authentication refused for disabled account"
                )
                return None

            username = str(self._attribute(attributes, "sAMAccountName")).strip()
            if not username:
                return None
            bind_username = (
                f"{settings.AD_DOMAIN}\\{username}"
                if settings.AD_DOMAIN
                else str(entry.entry_dn)
            )
            auto_bind = (
                AUTO_BIND_TLS_BEFORE_BIND if settings.AD_START_TLS else AUTO_BIND_NO_TLS
            )
            user_connection = Connection(
                server,
                user=bind_username,
                password=password,
                authentication=self._authentication_type(bind_username),
                auto_bind=auto_bind,
                receive_timeout=settings.AD_RECEIVE_TIMEOUT,
                raise_exceptions=True,
            )

            email = str(self._attribute(attributes, "mail")).strip()
            if not email and settings.AD_EMAIL_DOMAIN:
                email = f"{username}@{settings.AD_EMAIL_DOMAIN}"
            validate_email(email)

            return ActiveDirectoryIdentity(
                email=email,
                username=username,
                first_name=str(self._attribute(attributes, "givenName")).strip(),
                last_name=str(self._attribute(attributes, "sn")).strip(),
                distinguished_name=str(entry.entry_dn),
            )
        except (LDAPException, ImproperlyConfigured, ValueError) as error:
            logger.warning(
                "Active Directory authentication failed",
                identifier=identifier,
                error_type=type(error).__name__,
            )
            return None
        finally:
            if user_connection is not None:
                user_connection.unbind()
            if service_connection is not None:
                service_connection.unbind()
