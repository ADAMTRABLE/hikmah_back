from rest_framework.throttling import AnonRateThrottle


class LoginThrottle(AnonRateThrottle):
    scope, rate = 'login', '20/min'


class SignupThrottle(AnonRateThrottle):
    scope, rate = 'signup', '20/hour'


class ContactThrottle(AnonRateThrottle):
    scope, rate = 'contact', '10/hour'
