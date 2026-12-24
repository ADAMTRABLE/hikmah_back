import json
from pathlib import Path

from django.core.management.base import BaseCommand

from library.models import LibraryResource

SEED = Path(__file__).resolve().parents[2] / 'seed' / 'articles.json'


class Command(BaseCommand):
    help = 'Add the Hikmah Inkwell articles listed on the website.'

    def handle(self, *args, **options):
        for row in json.loads(SEED.read_text(encoding='utf-8')):
            _, created = LibraryResource.objects.get_or_create(title=row['title'], resource_type='article', defaults={
                'author_name': row['author'], 'category': row['category'], 'body': row['body'],
                'description': row['body'][:200]})
            if created:
                self.stdout.write('Added ' + row['title'])
