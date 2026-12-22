from decimal import Decimal

from django.conf import settings

# (price in UGX, days of access)
PLANS = {
    'learner-monthly': (30000, 30), 'learner-annual': (300000, 365),
    'advanced-monthly': (50000, 30), 'advanced-annual': (480000, 365),
}


def resolve_plan(data):
    """Return (package, price, days), or None for an unknown plan. The price never comes from the browser."""
    plan, cycle = data.get('plan'), data.get('billing_cycle')
    if not plan and not cycle:  # clients that predate plans
        return 'annual', Decimal(settings.SUBSCRIPTION_ANNUAL_FEE), 365
    key = f'{plan}-{cycle}'
    if key not in PLANS:
        return None
    price, days = PLANS[key]
    return key, Decimal(price), days
