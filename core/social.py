import jwt
from django.conf import settings
from google.auth.transport import requests as google_requests
from google.oauth2 import id_token

MICROSOFT_KEYS = jwt.PyJWKClient('https://login.microsoftonline.com/common/discovery/v2.0/keys')


def verify(provider, token):
    """Return the token's claims, or raise if it was not issued for this website."""
    if provider == 'google' and settings.GOOGLE_CLIENT_ID:
        return id_token.verify_oauth2_token(token, google_requests.Request(), settings.GOOGLE_CLIENT_ID)
    if provider == 'microsoft' and settings.MICROSOFT_CLIENT_ID:
        key = MICROSOFT_KEYS.get_signing_key_from_jwt(token).key
        claims = jwt.decode(token, key, algorithms=['RS256'], audience=settings.MICROSOFT_CLIENT_ID,
                            options={'require': ['exp', 'iss', 'sub', 'tid']})
        if claims['iss'] != f"https://login.microsoftonline.com/{claims['tid']}/v2.0":
            raise ValueError('Wrong issuer')
        return claims
    raise ValueError('This sign-in method is not configured')
