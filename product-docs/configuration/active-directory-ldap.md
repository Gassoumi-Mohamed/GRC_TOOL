# Active Directory (LDAP)

CISO Assistant can authenticate users directly against Active Directory and
create their local profile on the first successful AD login.

This is direct LDAP authentication, not SAML/OIDC single sign-on: the user
enters an AD username and password in the CISO Assistant login form. The
password is sent only to Active Directory for verification and is never stored
by CISO Assistant.

## Configuration

Copy `.env.example` to `.env`, replace all secret placeholders, then enable AD:

```dotenv
AD_ENABLED=true
AD_SERVER_URI=ldaps://ad.example.internal:636
AD_DOMAIN=EXAMPLE
AD_BASE_DN=DC=example,DC=internal
AD_USER_SEARCH_BASES=OU=Security,DC=example,DC=internal;OU=Users,DC=example,DC=internal
AD_BIND_USERNAME=EXAMPLE\service-account
AD_BIND_PASSWORD=<secret>
AD_EMAIL_DOMAIN=example.com
AD_DEFAULT_GROUP=BI-UG-GAD
AD_AUTO_PROVISION=true
AD_START_TLS=false
AD_TLS_VALIDATE=true
```

Use LDAPS with certificate validation in production whenever the AD
infrastructure supports it. For port 389 with STARTTLS, use an `ldap://` URL
and set `AD_START_TLS=true`.

`AD_USER_SEARCH_BASES` is a semicolon-separated allowlist. Only accounts found
under one of these organizational units can authenticate.

## First login

After AD validates the credentials, CISO Assistant:

1. reads the account email, first name, and last name from AD;
2. rejects disabled accounts;
3. reuses an existing CISO Assistant account with the same email, or creates a
   new active account when `AD_AUTO_PROVISION=true`;
4. assigns the new account to `AD_DEFAULT_GROUP`;
5. stores an unusable local password, so the AD password is never copied to the
   CISO Assistant database.

The default `BI-UG-GAD` group grants global reader permissions. Choose a more
restricted group if automatic global read access is not appropriate.

## Interaction with forced SSO

By default, `Force SSO Login` still takes precedence. AD authentication is
blocked for a user who is not excluded from forced SSO, and an unknown AD user
is not auto-created. This prevents a direct LDAP login from silently bypassing
the SAML/OIDC policy.

Set `AD_ALLOW_WHEN_SSO_FORCED=true` only if your organization explicitly wants
direct AD authentication to remain an allowed enterprise login method while
SAML/OIDC is forced.

## SMTP

CISO Assistant already sends notifications through Django SMTP. Configure the
following variables in `.env`; do not commit the real password:

```dotenv
EMAIL_HOST=smtp.example.internal
EMAIL_PORT=25
EMAIL_HOST_USER=notifications@example.com
EMAIL_HOST_PASSWORD=<secret>
DEFAULT_FROM_EMAIL=notifications@example.com
EMAIL_USE_TLS=false
EMAIL_USE_SSL=false
```
