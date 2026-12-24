import json
import os
from pathlib import Path

from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand

from events.models import Sheikh

SEED = Path(__file__).resolve().parents[2] / 'seed'


class Command(BaseCommand):
    help = 'Add the team listed on the website. Existing names are left unchanged.'

    def handle(self, *args, **options):
        for row in json.loads((SEED / 'team.json').read_text(encoding='utf-8')):
            row.pop('id')
            portrait = row.pop('portrait')
            if Sheikh.objects.filter(name=row['name'], group=row['group']).exists():
                continue
            person = Sheikh.objects.create(**row)
            if portrait:
                name = os.path.basename(portrait)
                person.portrait.save(name, ContentFile((SEED / name).read_bytes()))
            self.stdout.write(f'Added {person.name}')
