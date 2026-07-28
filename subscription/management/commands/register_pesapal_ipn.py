from django.core.management.base import BaseCommand, CommandError

from subscription.pesapal import pesapal_client, PesapalError


class Command(BaseCommand):
    help = (
        'Registers an IPN URL with Pesapal (one-time setup). '
        'Run this once your backend is publicly reachable (e.g. via ngrok for '
        'local testing, or your real domain in production), then copy the '
        'printed ipn_id into your .env as PESAPAL_IPN_ID.'
    )

    def add_arguments(self, parser):
        parser.add_argument(
            'url', type=str,
            help='Publicly reachable IPN URL, e.g. https://your-ngrok-id.ngrok-free.app/api/v1/subscription/ipn/'
        )

    def handle(self, *args, **options):
        url = options['url']
        try:
            data = pesapal_client.register_ipn(url)
        except PesapalError as exc:
            raise CommandError(str(exc))

        self.stdout.write(self.style.SUCCESS('IPN registered successfully.'))
        self.stdout.write(f"ipn_id: {data['ipn_id']}")
        self.stdout.write(self.style.WARNING(
            f"Add this to your .env file as PESAPAL_IPN_ID={data['ipn_id']}"
        ))
