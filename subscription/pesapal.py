import requests
from django.conf import settings
from django.core.cache import cache

TOKEN_CACHE_KEY = 'pesapal_access_token'
TOKEN_CACHE_TIMEOUT = 250  # Pesapal tokens are valid ~5 minutes; refresh a bit early


class PesapalError(Exception):
    """Raised whenever Pesapal returns an error or an unexpected response shape."""


class PesapalClient:
    def __init__(self):
        self.base_url = settings.PESAPAL_BASE_URL.rstrip('/')
        self.consumer_key = settings.PESAPAL_CONSUMER_KEY
        self.consumer_secret = settings.PESAPAL_CONSUMER_SECRET

    # ── Auth ─────────────────────────────────────────────────
    def _get_token(self):
        token = cache.get(TOKEN_CACHE_KEY)
        if token:
            return token

        response = requests.post(
            f'{self.base_url}/api/Auth/RequestToken',
            json={
                'consumer_key': self.consumer_key,
                'consumer_secret': self.consumer_secret,
            },
            headers={'Content-Type': 'application/json', 'Accept': 'application/json'},
            timeout=15,
        )
        data = response.json()
        token = data.get('token')
        if not token:
            raise PesapalError(f"Failed to get Pesapal token: {data}")

        cache.set(TOKEN_CACHE_KEY, token, timeout=TOKEN_CACHE_TIMEOUT)
        return token

    def _headers(self):
        return {
            'Authorization': f'Bearer {self._get_token()}',
            'Content-Type': 'application/json',
            'Accept': 'application/json',
        }

    # ── IPN (one-time setup, run via management command) ───────
    def register_ipn(self, url, notification_type='GET'):
        response = requests.post(
            f'{self.base_url}/api/URLSetup/RegisterIPN',
            json={'url': url, 'ipn_notification_type': notification_type},
            headers=self._headers(),
            timeout=15,
        )
        data = response.json()
        if not data.get('ipn_id'):
            raise PesapalError(f"Failed to register IPN: {data}")
        return data

    # ── Orders ───────────────────────────────────────────────
    def submit_order(self, *, merchant_reference, amount, currency, description,
                      callback_url, ipn_id, email, phone_number='', first_name='', last_name=''):
        payload = {
            'id': merchant_reference,
            'currency': currency,
            'amount': float(amount),
            'description': description,
            'callback_url': callback_url,
            'notification_id': ipn_id,
            'billing_address': {
                'email_address': email,
                'phone_number': phone_number,
                'country_code': 'UG',
                'first_name': first_name,
                'last_name': last_name,
            },
        }
        response = requests.post(
            f'{self.base_url}/api/Transactions/SubmitOrderRequest',
            json=payload,
            headers=self._headers(),
            timeout=20,
        )
        data = response.json()
        if data.get('error'):
            raise PesapalError(f"Failed to submit order: {data['error']}")
        return data

    def get_transaction_status(self, order_tracking_id):
        response = requests.get(
            f'{self.base_url}/api/Transactions/GetTransactionStatus',
            params={'orderTrackingId': order_tracking_id},
            headers=self._headers(),
            timeout=15,
        )
        return response.json()


pesapal_client = PesapalClient()
